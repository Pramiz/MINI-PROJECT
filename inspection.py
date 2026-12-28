"""Historical xBD evaluation. No invented roads, capacity estimates or response times."""
import csv,math,io
from functools import lru_cache
from pathlib import Path
import numpy as np
from sklearn.metrics import average_precision_score

events={'midwest-flooding':'Midwest flooding','mexico-earthquake':'Mexico earthquake'}
methods={'hybrid':'Hybrid rank','dino':'DINOv2 change','ssim':'SSIM change','forest':'Feature forest','neural':'Siamese attention + loss','paired':'Paired RGB forest','stub':'Original heuristic'}
@lru_cache
def dataset():
    data={ev:[] for ev in events}
    with open('results/rankings.csv',newline='') as file:
        for r in csv.DictReader(file):
            row={k:r[k] for k in ['uid','tile','label']}
            row.update({k:float(r[k]) for k in [*methods,'lat','lon','x','y','uncertainty']})
            row['severe']=int(r['severe'])
            data[r['event']].append(row)
    return data

def itinerary(rows):
    # Great-circle order only. Start at the highest priority point.
    lat,lon=np.radians([[r['lat'],r['lon']] for r in rows]).T
    def distances(i):
        h=np.sin((lat-lat[i])/2)**2+np.cos(lat)*np.cos(lat[i])*np.sin((lon-lon[i])/2)**2
        return 12742*np.arcsin(np.sqrt(np.clip(h,0,1)))
    ids=[0];seen=np.zeros(len(rows),bool);seen[0]=True
    before=after=0.
    for j in range(1,len(rows)):
        before+=distances(j-1)[j]
        ds=distances(ids[-1]);ds[seen]=np.inf
        i=int(ds.argmin());after+=ds[i];ids.append(i);seen[i]=True
    if after>before:ids=list(range(len(rows)));after=before
    return {int(r):j+1 for j,r in enumerate(ids)},round(float(before),3),round(float(after),3)

@lru_cache(maxsize=32)
def plan(ev,method='hybrid',budget=10):
    if ev not in events or method not in methods or budget not in [5,10,20]:raise ValueError('Invalid analysis selection')
    rows=dataset()[ev]
    n=len(rows);k=math.ceil(n*budget/100)
    total=sum(r['severe'] for r in rows)
    scores=[]
    for name,title in methods.items():
        ranked=sorted(rows,key=lambda r:(-r[name],r['uid']))
        if name==method:chosen=ranked[:k]
        found=sum(r['severe'] for r in ranked[:k])
        scores.append(dict(id=name,title=title,hits=found,precision=found/k,recall=found/total,
                           curve=[sum(r['severe'] for r in ranked[:math.ceil(n*p/100)])/total for p in (5,10,20)],
                           ap=float(average_precision_score([r['severe'] for r in rows],[r[name] for r in rows]))))
    order,prior,kilometers=itinerary(chosen)
    picks=[dict(r,rank=j+1,visit=order[j],score=r[method]) for j,r in enumerate(chosen)]
    tiles=[]
    for tile in sorted(set(r['tile'] for r in rows)):
        group=[r for r in rows if r['tile']==tile];selected=[r for r in picks if r['tile']==tile]
        tiles.append(dict(id=tile,n=len(group),k=len(selected),hits=sum(r['severe'] for r in selected),total=sum(r['severe'] for r in group)))
    return dict(ev=ev,title=events[ev],method=method,methodTitle=methods[method],budget=budget,n=n,k=k,total=total,
                hits=sum(r['severe'] for r in picks),scores=scores,tiles=tiles,picks=picks,prior=prior,km=kilometers)

def export(d):
    out=io.StringIO()
    cols=['rank','visit','tile','uid','lat','lon','score','label','severe','uncertainty',*methods]
    w=csv.DictWriter(out,fieldnames=cols,extrasaction='ignore')
    w.writeheader();w.writerows(d['picks'])
    return out.getvalue()
