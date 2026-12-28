"""Recompute out-of-event rankings on the original xBD pairs. No artificial inputs."""
from engine import *
from app.services.georef import _parse_wkt_polygon
from sklearn.ensemble import RandomForestClassifier
from scipy.ndimage import gaussian_filter
import pandas as pd
import timm
from safetensors.torch import load_file

def dissimilarity(a,b):
    x,y=[np.asarray(im.convert('L').resize((256,256)),float)/255 for im in [a,b]]
    gauss=lambda z:gaussian_filter(z,sigma=1.5,truncate=3.33)
    u,v=gauss(x),gauss(y)
    s=((2*u*v+.01**2)*(2*(gauss(x*y)-u*v)+.03**2))/((u*u+v*v+.01**2)*(gauss(x*x)+gauss(y*y)-u*u-v*v+.03**2))
    return np.clip((1-s)/2,0,1)

@torch.no_grad()
def features(m,a,b):
    z=m.forward_features(torch.stack(pair(a,b,518).chunk(2)))[:,m.num_prefix_tokens:]
    cos=F.cosine_similarity(z[0],z[1],dim=-1)
    return F.interpolate(((1-cos)/2).reshape(1,1,37,37),size=(256,256),mode='bilinear',align_corners=False)[0,0].numpy()

def extract():
    m=timm.create_model('vit_small_patch14_dinov2.lvd142m',pretrained=False)
    m.load_state_dict(load_file('models/dino.safetensors'))
    m.eval()
    rows=[]
    for tile in IDS:
        print(tile,flush=True)
        a,b=images(tile)
        ds=features(m,a,b)
        ss=dissimilarity(a,b)
        p,_,_=infer(a,b,event(tile)+'_balanced')
        neural={r['uid']:r for r in buildings(tile,p)}
        geo=json.loads((DATA/'labels'/f'{tile}_pre_disaster.json').read_text())['features']['lng_lat']
        centers={}
        for f in geo:
            pts=_parse_wkt_polygon(f['wkt'])
            centers[f['properties']['uid']]=pts[:-1].mean(0)
        for uid,(y,x) in footprints(tile,p):
            lon,lat=centers[uid]
            r=neural[uid]
            rows.append(dict(tile=tile,uid=uid,lat=lat,lon=lon,x=r['x'],y=r['y'],zone=r['zone'],
                             dino=ds[y,x].mean(),ssim=ss[y,x].mean(),neural=r['severe'],uncertainty=r['uncertainty']))
    return pd.DataFrame(rows)

def fit(df):
    scored=[]
    for ev in sorted(df.event.unique()):
        train=df[df.event!=ev];test=df[df.event==ev].copy()
        assert not set(train.uid)&set(test.uid)
        cols=['dino','ssim']+[c for c in df if c.startswith(('pre_','post_','diff_')) and c[-1].isdigit()]
        rf=RandomForestClassifier(n_estimators=200,class_weight='balanced',min_samples_leaf=3,random_state=42)
        rf.fit(train[cols],train.severe)
        test['forest']=rf.predict_proba(test[cols])[:,1]
        test['hybrid']=test[['dino','ssim','forest','neural']].rank(pct=True,method='average').mean(axis=1)
        scored.append(test)
    return pd.concat(scored,ignore_index=True)

if __name__=='__main__':
    raw=extract()
    raw.to_csv('results/features.csv',index=False)
    base=pd.concat([pd.read_csv(p) for p in sorted(Path('research').glob('*-scores.csv'))])
    df=raw.merge(base,on=['uid','tile'],validate='1:1')
    assert len(df)==len(base)==1850
    fit(df).to_csv('results/rankings.csv',index=False)
