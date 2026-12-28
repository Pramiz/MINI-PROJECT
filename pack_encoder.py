"""Share identical frozen tensors across the two transfer checkpoints."""
from pathlib import Path
import torch
def pack():
    paths=sorted(Path('models').glob('*_transfer.pt'))
    copies=[torch.load(p,weights_only=True,map_location='cpu') for p in paths]
    shared={k:v for k,v in copies[0]['state'].items() if k.startswith('encoder.')}
    if not shared:return
    if not all(torch.equal(c['state'][k],v) for c in copies for k,v in shared.items()):raise ValueError('Encoders differ')
    torch.save(shared,'models/encoder.pt')
    for p,c in zip(paths,copies):
        c['state']={k:v for k,v in c['state'].items() if k not in shared}
        c['shared']=True
        torch.save(c,p.with_suffix('.tmp'))
        p.with_suffix('.tmp').replace(p)
if __name__=='__main__':pack()
