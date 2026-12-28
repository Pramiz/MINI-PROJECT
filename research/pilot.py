"""Run from DisasterIQ root. One held-out event per fold, known pre-event footprints."""
import json, sys, tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score
sys.path.insert(0,str(Path('backend').resolve()))
from app.services.inference import _diff_mask

out=Path(__file__).parent
data=Path(sys.argv[1] if len(sys.argv)>1 else 'data/demo')

def features(tile):
    def file(kind,phase,ext):
        return data/kind/f'{tile}_{phase}_disaster.{ext}'
    def polygons(phase):
        return json.loads(file('labels',phase,'json').read_text())['features']['xy']
    a,b=[file('images',phase,'png') for phase in ['pre','post']]
    pre,post=[np.asarray(Image.open(p).convert('RGB'),float) for p in (a,b)]
    assert pre.shape==post.shape
    with tempfile.TemporaryDirectory() as tmp:
        mask=np.asarray(Image.open(_diff_mask(a,b,Path(tmp)/'diff.png')))
    truth={p['properties']['uid']:p['properties']['subtype'] for p in polygons('post')}
    for p in polygons('pre'):
        uid=p['properties']['uid']
        label=truth[uid]
        if label=='un-classified': continue
        assert label in ['major-damage','destroyed','minor-damage','no-damage']
        w=p['wkt']
        assert w.startswith('POLYGON ((') and w.endswith('))')
        rings=w[10:-2].replace('), (', '),(').split('),(')
        xy=[np.array([list(map(float,s.split())) for s in ring.split(',')]) for ring in rings]
        x,y=np.maximum(0,np.floor(xy[0].min(0)).astype(int))
        X,Y=np.minimum(pre.shape[1::-1],np.ceil(xy[0].max(0)).astype(int)+1)
        bitmap=Image.new('1',(X-x,Y-y))
        for i,r in enumerate(xy):
            ImageDraw.Draw(bitmap).polygon([tuple(pt) for pt in r-[x,y]],fill=int(i==0))
        inside=np.asarray(bitmap)
        assert inside.any()
        u,v,m=[arr[y:Y,x:X][inside] for arr in (pre,post,mask)]
        d=np.abs(u-v)
        row=dict(tile=tile,event=tile.rsplit('_',1)[0],uid=uid,label=label,
                 severe=int(label in ['major-damage','destroyed']),stub=m.mean(),change=d.mean())
        for name,arr in [('post',v),('pre',u),('diff',d)]:
            for j,value in enumerate(np.r_[arr.mean(0),arr.std(0)]):
                row[f'{name}_{j}']=value
        yield row

def evaluate(df):
    results=[]
    for event in sorted(df.event.unique()):
        train=df[df.event!=event]
        test=df[df.event==event].copy()
        assert set(train.uid).isdisjoint(test.uid)
        assert train.severe.nunique()==2 and test.severe.sum()>0
        for method,prefix in [('post_only',('post_',)),('paired',('pre_','post_','diff_'))]:
            cols=[c for c in df if c.startswith(prefix) and c[-1].isdigit()]
            model=RandomForestClassifier(n_estimators=200,min_samples_leaf=3,class_weight='balanced',random_state=42)
            model.fit(train[cols],train.severe)
            test[method]=model.predict_proba(test[cols])[:,1]
        test.to_csv(out/f'{event}-scores.csv',index=False)
        for method in ['stub','change','post_only','paired']:
            ranked=test.sort_values([method,'uid'],ascending=[False,True])
            k=int(np.ceil(len(test)*.1))
            hits=int(ranked.head(k).severe.sum())
            n=int(test.severe.sum())
            results.append(dict(event=event,method=method,total=len(test),severe=n,budget=k,hits=hits,
                recall=hits/n,precision=hits/k,AP=average_precision_score(test.severe,test[method]),prevalence=n/len(test)))
    return pd.DataFrame(results)

if __name__=='__main__':
    tiles=json.loads((data/'manifest.json').read_text())['pairs']
    df=pd.DataFrame(row for tile in tiles for row in features(tile))
    assert not df.uid.duplicated().any()
    scores=evaluate(df)
    scores.to_csv(out/'metrics.csv',index=False)
    print(scores.to_string(index=False))
