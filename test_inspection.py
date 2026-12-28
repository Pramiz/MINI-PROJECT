from inspection import *
from server import api
from fastapi.testclient import TestClient
from hybrid import fit
import pandas as pd
client=TestClient(api)

def test_ground_truth():
    import json
    for ev,rows in dataset().items():
        assert len(rows)==(171 if ev=='midwest-flooding' else 1679)
        truth={}
        for f in Path('data/demo/labels').glob(ev+'*post_disaster.json'):
            for item in json.loads(f.read_text())['features']['xy']:
                p=item['properties'];truth[p['uid']]=p['subtype']
        assert {r['uid']:r['label'] for r in rows}=={uid:v for uid,v in truth.items() if v!='un-classified'}
        for r in rows:
            assert r['severe']==int(r['label'] in ['destroyed','major-damage'])
            assert 0<=r['x']<=1 and 0<=r['y']<=1

def test_no_target_label_leakage():
    df=pd.read_csv('results/rankings.csv')
    mask=df.event=='midwest-flooding'
    expected=df[mask].set_index('uid').hybrid.sort_index()
    df.loc[mask,'severe']=1-df.loc[mask,'severe']
    out=fit(df)
    actual=out[out.event=='midwest-flooding'].set_index('uid').hybrid.sort_index()
    assert np.allclose(actual,expected)

def test_budget():
    for ev in events:
        for m in methods:
            for b in [5,10,20]:
                d=plan(ev,m,b)
                assert len(d['picks'])==d['k']==math.ceil(d['n']*b/100)
                assert sum(t['hits'] for t in d['tiles'])==d['hits']
                assert sorted(p['visit'] for p in d['picks'])==list(range(1,d['k']+1))
                assert d['km']<=d['prior']
                assert all(r['score']>=s['score'] for r,s in zip(d['picks'],d['picks'][1:]))
    assert plan('midwest-flooding','dino')['hits']==14
    assert plan('mexico-earthquake')['hits']==1

def test_evidence():
    prefix='/api/inspection/midwest-flooding/hybrid/10/'
    assert client.get(prefix+'summary').json()['hits']==4
    assert len(client.get(prefix+'csv').text.splitlines())==19
    assert client.get(prefix+'pdf').content.startswith(b'%PDF')
    assert client.get('/api/evidence.pdf').content.startswith(b'%PDF')
    assert client.get('/api/inspection/fake/dino/10/summary').status_code==404
    assert client.get('/api/pair/invalid/post').status_code==404
