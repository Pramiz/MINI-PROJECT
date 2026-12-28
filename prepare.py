"""Stage extracted xBD imagery and damage masks without modifying the source."""
from pathlib import Path
from PIL import Image
import argparse,hashlib,json,shutil

def prepare(source,out):
    if out.exists():raise ValueError('Choose a new output folder')
    rows=[];seen=set();events=set();paths={}
    for f in sorted(source.rglob('*_post_disaster_target.png')):
        tile=f.name.removesuffix('_post_disaster_target.png')
        root=f.parent.parent
        if not (root/'images').is_dir():continue
        if tile in paths:raise ValueError('Duplicate tile '+tile)
        paths[tile]=[root/'images'/f'{tile}_{phase}_disaster.png' for phase in ('pre','post')]+[f]
    for tile,files in paths.items():
        if any(not f.is_file() for f in files):raise ValueError('Missing pair '+tile)
        with Image.open(files[2]) as m:
            if m.mode not in ['L','P'] or m.getextrema()[1]>4:raise ValueError('Need indexed masks 0..4 for '+tile)
            size=m.size
        for f in files[:2]:
            with Image.open(f) as im:
                if im.size!=size:raise ValueError('Shape mismatch '+tile)
                im.verify()
        digest=hashlib.sha256(files[0].read_bytes()).hexdigest()
        if digest in seen:raise ValueError('Repeated pre-event image '+tile)
        seen.add(digest)
        rows.append(tile);events.add(tile.rsplit('_',1)[0])
    if len(events)<2 or any(sum(t.rsplit('_',1)[0]!=event for t in rows)<2 for event in events):
        raise ValueError('Need at least two events and two development images per fold')
    for d in ['images','targets']:(out/d).mkdir(parents=True)
    for tile in rows:
        for j,f in enumerate(paths[tile]):shutil.copyfile(f,out/('images' if j<2 else 'targets')/f.name)
    (out/'manifest.json').write_text(json.dumps({'pairs':rows},indent=2))
    print(len(rows),'tiles;',len(events),'events')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path);parser.add_argument('out',type=Path)
    a=parser.parse_args();prepare(a.source,a.out)
