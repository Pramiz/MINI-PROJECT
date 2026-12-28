from engine import *
from fastapi import FastAPI,UploadFile,HTTPException,Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from PIL import ImageOps
import csv,hashlib,datetime,os
from starlette.middleware.trustedhost import TrustedHostMiddleware
api=FastAPI(title='REVAMP • research workstation')
api.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver'])
ledger=Path('results/audit.jsonl')
mutex=threading.Lock()
def digest(d):
    return hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def history():
    chain=[];prev='0'*64
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            d=json.loads(line);h=d.pop('hash')
            if h!=digest(d) or d['previous']!=prev:raise ValueError('invalid chain')
            prev=h;chain.append(dict(**d,hash=h))
    return chain
def record(result):
    result['empty']=sum(result['pixels'][1:])==0
    with mutex:
        try:chain=history()
        except ValueError:raise HTTPException(409,'Local audit chain is damaged. Preserve it and check its contents.')
        d=dict(previous=chain[-1]['hash'] if chain else '0'*64,time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
               model=result['model'],source=result['source'],output=digest(result))
        d['hash']=digest(d)
        with ledger.open('a') as f:f.write(json.dumps(d)+'\n')
    result['receipt']=d
    return result
@api.get('/api/audit')
def audit():
    with mutex:
        try:return dict(valid=True,chain=history())
        except ValueError:return dict(valid=False,chain=[])
@api.get('/api/study')
def study():
    def rows(n):return list(csv.DictReader(Path('results',n+'.csv').read_text().splitlines()))
    return dict(ids=IDS,runs=[json.loads(p.read_text()) for p in sorted(Path('models').glob('*.json'))],
                buildings=rows('buildings'),zones=rows('zones'))
def key(ev,mode):
    if ev not in set(map(event,IDS)) or mode not in ['balanced','attention','siamese','post','transfer']:raise HTTPException(400,'Unknown event or model')
    return ev+'_'+mode
@api.post('/api/demo/{tile}')
def demo(tile:str,mode:str='balanced'):
    if tile not in IDS:raise HTTPException(404,'Unknown image pair')
    return record(analyze(*images(tile),key(event(tile),mode),tile))
def read(file):
    try:
        raw=file.file.read(12582913)
        if len(raw)>12582912:raise ValueError()
        im=Image.open(io.BytesIO(raw),formats=['PNG','JPEG','WEBP'])
        if im.width*im.height>12000000 or min(im.size)<64:raise ValueError()
        return ImageOps.exif_transpose(im).convert('RGB')
    except (OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,'Use a valid PNG, JPEG or WebP, 64 px minimum, up to 12 MB and 12 MP.')
@api.post('/api/upload')
def upload(before:UploadFile,after:UploadFile,mode:str=Form('balanced'),fold:str=Form('midwest-flooding')):
    a,b=read(before),read(after)
    if a.size!=b.size or a.width!=a.height:raise HTTPException(422,'Use matching square images covering the same ground.')
    if a.tobytes()==b.tobytes():raise HTTPException(422,'Identical images. Select two different dates.')
    return record(analyze(a,b,key(fold,mode)))
@api.get('/export/{name}')
def download(name:str):
    if name not in ['buildings.csv','zones.csv','segmentation.csv','audit.jsonl']:raise HTTPException(404)
    path=Path('results')/name
    if not path.exists():raise HTTPException(404)
    return FileResponse(path,filename=name)
@api.get('/api/satellite')
def satellite(lat:float,lon:float,day:datetime.date):
    from urllib.parse import urlencode
    from urllib.request import urlopen
    from fastapi.responses import Response
    if not (-88<=lat<=88 and -178<=lon<=178):raise HTTPException(422,'Outside bounds')
    bbox=','.join(f'{v:.8f}'.rstrip('0').rstrip('.') for v in [lon-2,lat-2,lon+2,lat+2])
    params=dict(SERVICE='WMS',REQUEST='GetMap',VERSION='1.1.1',SRS='EPSG:4326',FORMAT='image/png',WIDTH=800,HEIGHT=800,LAYERS='MODIS_Terra_CorrectedReflectance_TrueColor',STYLES='',TIME=day.isoformat(),BBOX=bbox)
    url='https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?'+urlencode(params)
    try:
        with urlopen(url,timeout=18) as response:
            raw=response.read(6000000)
        im=Image.open(io.BytesIO(raw),formats=['PNG'])
        if im.size!=(800,800):raise ValueError()
        im.verify()
    except (OSError,ValueError,SyntaxError):raise HTTPException(502,'Scene unavailable')
    return Response(raw,media_type='image/png')

from inspection import plan,events,methods,export
from report import pdf
from fastapi.responses import Response

@api.get('/api/inspection/{ev}/{method}/{budget}/{kind}')
def inspection(ev:str,method:str,budget:int,kind:str):
    if ev not in events or method not in methods or budget not in (5,10,20):
        raise HTTPException(404,'Unknown evaluation')
    d=plan(ev,method,budget)
    if kind=='summary':return d
    if kind=='pdf':content,mime,suffix=pdf([d]),'application/pdf','pdf'
    elif kind=='csv':content,mime,suffix=export(d),'text/csv','csv'
    else:raise HTTPException(404)
    return Response(content,media_type=mime,headers={'Content-Disposition':f'attachment; filename="REVAMP-{ev}-{method}-{budget}.{suffix}"'})

@api.get('/api/pair/{tile}/{phase}')
def pair_image(tile:str,phase:str):
    if tile not in IDS or phase not in ('pre','post'):raise HTTPException(404)
    return FileResponse(DATA/'images'/f'{tile}_{phase}_disaster.png')

@api.get('/api/evidence.pdf')
def evidence():
    return Response(pdf([plan(e) for e in events]),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="REVAMP_Evidence.pdf"'})

api.mount('/',StaticFiles(directory='web',html=True))
if __name__=='__main__':
    import uvicorn,webbrowser
    threading.Timer(3,lambda:webbrowser.open('http://127.0.0.1:8765')).start()
    uvicorn.run(api,host='127.0.0.1',port=8765)
