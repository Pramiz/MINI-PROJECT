from pathlib import Path
import sys,datetime,subprocess
out=Path('runs')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
out.mkdir(parents=True)
for modes,epochs in [(['post','siamese','attention','balanced'],36),(['transfer'],18)]:
    subprocess.run([sys.executable,'-u','train.py','--modes',*modes,'--epochs',str(epochs),'--out',str(out)],check=True)
print('Saved independently at',out)
