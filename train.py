from network import *
from pathlib import Path
import json,argparse,random,time,csv
from sklearn.metrics import confusion_matrix,average_precision_score,precision_recall_curve

def stats(c):
    tp=c.diagonal()
    s=c.sum(1)+c.sum(0)
    div=lambda a,b:a/np.maximum(b,1)
    return dict(f1=div(2*tp,s).tolist(),iou=div(tp,s-tp).tolist(),precision=div(tp,c.sum(0)).tolist(),recall=div(tp,c.sum(1)).tolist(),macro=float(div(2*tp,s)[1:].mean()),matrix=c.tolist())
def matrix(y,p):
    return confusion_matrix(y.flatten().cpu(),p.argmax(1).flatten().cpu(),labels=range(5))
def loss(z,y,w):
    if w is None:return F.cross_entropy(z,y)
    p=z.softmax(1)
    ce=F.cross_entropy(z,y,reduction='none')
    focal=(w[y]*(1-ce.neg().exp())**2*ce).mean()
    target=F.one_hot(y,5).permute(0,3,1,2)
    axes=(0,2,3)
    dice=(2*(p*target).sum(axes)+1)/((p+target).sum(axes)+1)
    return .5*(focal+1-dice.mean())
def run(args):
    data=Path(args.data)
    ids=json.loads((data/'manifest.json').read_text())['pairs']
    assert len(set(ids))==len(ids)
    dev='cuda' if torch.cuda.is_available() else 'cpu'
    event=lambda s:s.rsplit('_',1)[0]
    out=Path(args.out)
    out.mkdir(exist_ok=True,parents=True)
    def item(i):
        a,b=[Image.open(data/'images'/f'{i}_{s}_disaster.png') for s in ['pre','post']]
        y=np.array(Image.open(data/'targets'/f'{i}_post_disaster_target.png').resize((256,256),Image.Resampling.NEAREST),dtype='int64')
        assert y.ndim==2 and y.max()<5 and a.size==b.size
        return pair(a,b),torch.from_numpy(y)
    cache={i:item(i) for i in ids} if len(ids)<=100 else {}
    def batch(rows):
        return [torch.stack(xs).to(dev) for xs in zip(*(cache[i] if i in cache else item(i) for i in rows))]
    for held in sorted(set(map(event,ids))):
        test=[i for i in ids if event(i)==held]
        rest=sorted(set(ids)-set(test))
        val=rest[1::5] or rest[:1]
        train=sorted(set(rest)-set(val))
        assert train and val and test
        counts=sum(torch.bincount(batch([i])[1].flatten(),minlength=5) for i in train)
        for mode in args.modes:
            torch.manual_seed(42);random.seed(42)
            resnet=args.resnet or mode=='transfer'
            net=Net(mode,resnet,resnet).to(dev)
            if mode=='transfer':net.encoder.requires_grad_(False)
            opt=torch.optim.AdamW(net.parameters(),lr=.0003 if resnet else .003)
            w=None
            if mode in ('balanced','transfer'):
                w=(counts.sum()/counts.clamp(min=1)).sqrt().clamp(max=25)
            best=-1;history=[]
            for epoch in range(args.epochs):
                net.train()
                if mode=='transfer':net.encoder.eval()
                losses=[]
                order=random.sample(train,len(train))
                for start in range(0,len(order),4):
                    x,y=batch(order[start:start+4])
                    crops=[]
                    for a,b in zip(x,y):
                        pos=torch.nonzero(b>=2) if w is not None else []
                        if len(pos) and random.random()<.7:
                            r,c=random.choice(pos).tolist()
                            r,c=[max(0,min(v-48,160)) for v in (r,c)]
                        else:r,c=random.randint(0,160),random.randint(0,160)
                        z=torch.cat([a,b[None]])[:,r:r+96,c:c+96]
                        if random.random()<.5:z=z.flip(2)
                        crops.append(z.rot90(random.randrange(4),(1,2)))
                    z=torch.stack(crops)
                    l=loss(net(z[:,:6]),z[:,6].long(),w)
                    opt.zero_grad();l.backward();opt.step()
                    losses.append(l.item())
                net.eval()
                with torch.no_grad():
                    cm=np.zeros((5,5),int);vl=[]
                    for i in val:
                        x,y=batch([i]);z=net(x)
                        cm+=matrix(y,z);vl.append(loss(z,y,w).item())
                    score=stats(cm)['macro']
                    history.append([epoch+1,float(np.mean(losses)),float(np.mean(vl)),score])
                    if (score,-np.mean(vl))>(best,-bestloss if best>=0 else -1e8):
                        best,bestloss,ep=score,np.mean(vl),epoch+1
                        state={k:v.detach().cpu().clone() for k,v in net.state_dict().items()}
            net.load_state_dict(state)
            with torch.no_grad():
                temps=[.5,.75,1.,1.5,2.,3.,5.]
                losses=np.zeros(len(temps))
                for i in val:
                    x,y=batch([i]);z=net(x)
                    losses+=[F.cross_entropy(z/t,y).item() for t in temps]
                t=temps[int(losses.argmin())]
                key=held+'_'+mode
                torch.save(dict(state=state,t=t,mode=mode,resnet=resnet),out/(key+'.pt'))
                cm=np.zeros((5,5),int);scores=[];targets=[];cal=np.zeros((10,3))
                start=time.perf_counter()
                for i in test:
                    x,y=batch([i]);p,h=predict(net,x,t,4)
                    cm+=matrix(y,p)
                    scores.extend(p[:,3:].sum(1).flatten().cpu().numpy())
                    targets.extend((y>=3).flatten().cpu().numpy())
                    conf,pred=p.max(1)
                    for j in range(10):
                        b=(conf*10).long().clamp(max=9)==j
                        cal[j]+=[b.sum().item(),conf[b].sum().item(),(pred[b]==y[b]).sum().item()]
                elapsed=(time.perf_counter()-start)/len(test)
                prec,rec,_=precision_recall_curve(targets,scores)
                idx=np.linspace(0,len(rec)-1,100).astype(int)
                d=dict(**stats(cm),event=held,mode=mode,temperature=t,epoch=ep,history=history,train=train,validation=val,test=test,train_pixels=counts.tolist(),seconds=elapsed,
                       ece=float(abs(cal[:,1]-cal[:,2]).sum()/cm.sum()),ap=float(average_precision_score(targets,scores)) if any(targets) else None,pr=np.stack([rec[idx],prec[idx]],1).tolist(),seed=42,device=dev)
                (out/(key+'.json')).write_text(json.dumps(d,indent=1))
                print(key,ep,d['macro'],d['ap'],flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--data',default='data/demo');a.add_argument('--epochs',type=int,default=36)
    a.add_argument('--out',default='models');a.add_argument('--resnet',action='store_true')
    a.add_argument('--modes',nargs='+',default=['balanced','post','siamese','attention'],choices=['post','siamese','attention','balanced','transfer'])
    run(a.parse_args())
