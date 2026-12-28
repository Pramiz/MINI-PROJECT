from network import *
from pathlib import Path
from PIL import ImageDraw
import json,sys,base64,io,threading
from scipy import ndimage
from functools import lru_cache
sys.path.insert(0,str(Path('backend').resolve()))
from app.services.georef import fit_geo_transform
from app.services.inference import _estimate_translation

DATA=Path('data/demo')
IDS=json.loads((DATA/'manifest.json').read_text())['pairs']
classes=['Background','Intact','Minor','Major','Destroyed']
lock=threading.Lock()
def event(tile):
    return tile.rsplit('_',1)[0]
def images(tile):
    return [Image.open(DATA/'images'/f'{tile}_{phase}_disaster.png').convert('RGB') for phase in ('pre','post')]
def encode(arr):
    buf=io.BytesIO()
    im=arr if isinstance(arr,Image.Image) else Image.fromarray(arr.astype('uint8'))
    im.save(buf,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
@lru_cache(maxsize=8)
def model(key):
    ck=torch.load(Path('models')/(key+'.pt'),weights_only=True,map_location='cpu')
    if ck.get("shared"):ck["state"].update(torch.load("models/encoder.pt",map_location="cpu",weights_only=True))
    net=Net(ck['mode'],ck['resnet'])
    net.load_state_dict(ck['state'])
    return net.eval(),ck['t']
def infer(a,b,key):
    with lock:
        m,t=model(key)
        x=pair(a,b)[None]
        torch.manual_seed(42)
        p,h=predict(m,x,t)
        return p[0].numpy(),h[0].numpy(),cam(m,x)
def footprints(tile,p):
    if tile:
        features=json.loads((DATA/'labels'/f'{tile}_pre_disaster.json').read_text())['features']['xy']
        for f in features:
            xy=[np.array([list(map(float,s.split())) for s in r.split(',')])/4 for r in f['wkt'][10:-2].replace('), (','),(').split('),(')]
            im=Image.new('1',(256,256))
            for i,ring in enumerate(xy):
                ImageDraw.Draw(im).polygon([tuple(x) for x in ring],fill=int(i==0))
            yield f['properties']['uid'],np.where(np.asarray(im))
    else:
        lab,n=ndimage.label(p.argmax(0)>0)
        for i,sl in enumerate(ndimage.find_objects(lab),1):
            y,x=np.where(lab[sl]==i)
            if len(y)>=8:yield str(i),(y+sl[0].start,x+sl[1].start)
def buildings(tile,p):
    records=[]
    for uid,(y,x) in footprints(tile,p):
        if len(y)==0:continue
        q=p[:,y,x].mean(1)
        fg=q[1:]/max(q[1:].sum(),1e-10)
        unc=float(-(fg*np.log(np.maximum(fg,1e-10))).sum()/np.log(4))
        sx,sy=float(x.mean()/256),float(y.mean()/256)
        records.append(dict(uid=uid,x=sx,y=sy,zone=min(3,int(sy*4))*4+min(3,int(sx*4)),
                            probability=fg.tolist(),severe=float(fg[2:].sum()),score=float(fg@[0,.4,.7,1]),
                            uncertainty=unc,background=float(q[0]),label=classes[1+int(fg.argmax())],
                            review=bool(unc>.65 or q[0]>.5)))
    return sorted(records,key=lambda r:-r['severe'])
def zones(rows,tile):
    geo=fit_geo_transform(tile) if tile else None
    result=[]
    for i in range(16):
        rs=[r for r in rows if r['zone']==i]
        burden=sum(r['severe'] for r in rs)
        pos=geo.pixel_to_latlng((i%4+.5)*256,(i//4+.5)*256) if geo else None
        result.append(dict(id=i,count=len(rs),burden=burden,intensity=sum(r['score'] for r in rs)/max(len(rs),1),
                           review=sum(r['review'] for r in rs),pos=pos))
    return result
def analyze(a,b,key,tile=None):
    shift=(0,0)
    if not tile:
        shift=tuple(map(int,_estimate_translation(*[np.asarray(im.convert('L'),float) for im in (a,b)])))
        if any(shift):b=Image.fromarray(ndimage.shift(np.asarray(b),(*shift,0),order=0,mode='nearest'))
    p,h,g=infer(a,b,key)
    rows=buildings(tile,p)
    mask=p.argmax(0)
    palette=np.array([[0,0,0,0],[29,201,155,160],[255,208,72,185],[255,123,54,210],[235,51,87,225]])
    heat=lambda v:encode(np.stack([255*v,202*(1-v),255*(1-v),185*v],-1))
    return dict(before=encode(a.resize((800,800))),after=encode(b.resize((800,800))),
                mask=encode(palette[mask]),entropy=heat(h),cam=heat(g),
                rows=rows,zones=zones(rows,tile),shift=shift,model=key,source=tile or 'Upload',
                pixels=np.bincount(mask.flatten(),minlength=5).tolist())
