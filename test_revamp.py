import sys
from pathlib import Path
import pytest
import server
from server import *
from fastapi.testclient import TestClient

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'ledger',tmp_path/'audit.jsonl')
    return TestClient(api)

def test_manifests():
    runs=list(Path('models').glob('*.json'))
    assert len(runs)==10
    for f in runs:
        d=json.loads(f.read_text())
        assert set(d['train']+d['test']+d['validation'])==set(IDS)
        assert not set(d['train']) & set(d['validation'])
        assert all(event(i)!=d['event'] for i in d['train']+d['validation'])
        assert sum(map(sum,d['matrix']))==5*256**2
        assert f.with_suffix('.pt').exists()

def test_demo_and_receipt(client):
    v=client.post('/api/demo/'+IDS[-1]+'?mode=balanced').json()
    assert len(v['rows'])==70 and len(v['zones'])==16
    assert sum(v['pixels'])==65536
    assert sum(z['count'] for z in v['zones'])==70
    assert all(abs(sum(r['probability'])-1)<.001 for r in v['rows'])
    receipt=v.pop('receipt')
    assert digest(v)==receipt['output']
    assert client.get('/api/audit').json()['valid']
    server.ledger.write_text(server.ledger.read_text().replace('balanced','test'))
    assert not client.get('/api/audit').json()['valid']

def test_invalid(client):
    assert client.post('/api/demo/invalid').status_code==404
    assert client.post('/api/demo/'+IDS[0]+'?mode=fake').status_code==400
    assert client.get('/export/server.py').status_code==404
    assert client.post('/api/upload',files={'before':('x.png',b'garbage'),'after':('x.png',b'bad')}).status_code==422

def test_upload(client):
    a,b=images(IDS[-1])
    def file(im):
        v=io.BytesIO();im.resize((128,128)).save(v,'PNG');return ('tile.png',v.getvalue())
    assert client.post('/api/upload',files={'before':file(a),'after':file(a)}).status_code==422
    r=client.post('/api/upload',files={'before':file(a),'after':file(b)})
    assert r.status_code==200 and r.json()['source']=='Upload'

def test_study(client):
    v=client.get('/api/study').json()
    assert len(v['runs'])==10 and len(v['buildings'])==84 and len(v['zones'])==90
    assert client.get('/export/segmentation.csv').status_code==200

def test_transfer_weights():
    for ev in set(map(event,IDS)):
        net,t=model(ev+'_transfer')
        assert t>0 and net.resnet
        with torch.no_grad():
            assert net(torch.zeros(1,6,64,64)).shape==(1,5,64,64)
