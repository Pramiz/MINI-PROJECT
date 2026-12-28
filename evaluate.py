"""Independent evaluation. No post-event annotations are passed to inference."""
from engine import *
import pandas as pd
from sklearn.metrics import average_precision_score
def run():
    metrics=[];budgets=[];zonescores=[]
    for path in sorted(Path('models').glob('*.json')):
        d=json.loads(path.read_text())
        assert not set(d['test']) & set(d['train']+d['validation'])
        assert all(event(i)!=d['event'] for i in d['train']+d['validation'])
        for i,name in enumerate(classes):
            metrics.append(dict(event=d['event'],method=d['mode'],category=name,precision=d['precision'][i],recall=d['recall'][i],
                                dice_f1=d['f1'][i],iou=d['iou'][i],support=sum(d['matrix'][i]),macro=d['macro'],ece=d['ece'],ap=d['ap'],seconds=d['seconds']))
        ev=d['event']
        base=pd.read_csv('research/'+ev+'-scores.csv')
        if d['mode']=='balanced':
            for method in ['stub','change','post_only','paired']:
                rank(base,method,method,ev,budgets)
        records=[]
        for tile in d['test']:
            p,_,_=infer(*images(tile),path.stem)
            records.extend([dict(tile=tile,**r) for r in buildings(tile,p)])
        r=pd.DataFrame(records).rename(columns={'severe':'risk'})
        df=base[['uid','tile','severe']].merge(r,on=['uid','tile'],validate='1:1')
        assert len(df)==len(base)
        rank(df,'risk',d['mode'],ev,budgets)
        df['cautious']=df.risk*(1-df.uncertainty)
        rank(df,'cautious',d['mode']+'_discount',ev,budgets)
        z=df.groupby(['tile','zone']).agg(severe=('severe','sum'),intensity=('score','mean'),burden=('risk','sum'),verification=('uncertainty','sum')).reset_index()
        z['uid']=z.tile+'_'+z.zone.astype(str)
        for col in ['intensity','burden','verification']:
            rank(z,col,d['mode']+'_'+col,ev,zonescores,True)
    for name,rows in [('segmentation',metrics),('buildings',budgets),('zones',zonescores)]:
        pd.DataFrame(rows).to_csv('results/'+name+'.csv',index=False)
def rank(df,col,method,ev,out,zone=False):
    ranked=df.sort_values([col,'uid'],ascending=[False,True])
    total=int(df.severe.sum())
    for pct in [5,10,20]:
        k=int(np.ceil(len(df)*pct/100))
        hits=int(ranked.severe.iloc[:k].sum())
        out.append(dict(event=ev,method=method,budget=pct,inspected=k,found=hits,total=total,recall=hits/total if total else None,
                        precision=None if zone else hits/k,ap=None if zone or not total else average_precision_score(df.severe,df[col])))
if __name__=='__main__':run()
