"""Small encoder-decoder for CPU experiments. Optional pretrained ResNet34 encoder."""
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np
from PIL import Image
torch.set_num_threads(3)
def block(a,b):
    return nn.Sequential(nn.Conv2d(a,b,3,padding=1),nn.GroupNorm(4,b),nn.SiLU(),
                         nn.Conv2d(b,b,3,padding=1),nn.GroupNorm(4,b),nn.SiLU())

class Net(nn.Module):
    def __init__(self,mode='balanced',resnet=False,pretrained=False):
        super().__init__()
        self.single=mode=='post'
        self.att=mode in ('attention','balanced','transfer')
        self.resnet=resnet
        widths=[8,16,32]
        if resnet:
            from torchvision.models import resnet34,ResNet34_Weights
            m=resnet34(weights=ResNet34_Weights.DEFAULT if pretrained else None)
            self.encoder=nn.ModuleList([nn.Sequential(m.conv1,m.bn1,m.relu),nn.Sequential(m.maxpool,m.layer1),m.layer2,m.layer3,m.layer4])
            widths=[64,64,128,256,512]
        else:
            self.encoder=nn.ModuleList([block(3,8),nn.Sequential(nn.MaxPool2d(2),block(8,16)),nn.Sequential(nn.MaxPool2d(2),block(16,32))])
        self.mix=nn.ModuleList(nn.Conv2d(w*(1 if self.single else 2),w,1) for w in widths)
        self.dec=nn.ModuleList(block(a+b,a) for a,b in zip(widths,widths[1:]))
        if self.att:self.gate=nn.ModuleList(nn.Conv2d(a+b,1,1) for a,b in zip(widths,widths[1:]))
        self.drop=nn.Dropout2d(.12)
        self.head=nn.Conv2d(widths[0],5,1)
    def forward(self,x,explain=False):
        a,b=x.chunk(2,dim=1)
        z=b if self.single else torch.cat([a,b])
        skips=[]
        for layer,mix in zip(self.encoder,self.mix):
            z=layer(z)
            if not self.single:a,b=z.chunk(2)
            skips.append(mix(z if self.single else torch.cat([b,(a-b).abs()],1)))
        d=self.drop(skips.pop())
        for i in reversed(range(len(skips))):
            s=skips[i]
            d=F.interpolate(d,s.shape[2:],mode='bilinear',align_corners=False)
            if self.att:s=s*self.gate[i](torch.cat([s,d],1)).sigmoid()
            d=self.dec[i](torch.cat([s,d],1))
        logits=self.head(self.drop(d))
        if self.resnet:logits=F.interpolate(logits,x.shape[2:],mode='bilinear',align_corners=False)
        return (logits,d) if explain else logits

def pair(a,b,n=256):
    imgs=[np.array(im.convert('RGB').resize((n,n)),np.float32)/255 for im in [a,b]]
    return torch.from_numpy(((np.concatenate(imgs,axis=2)-np.array([.485,.456,.406]*2))/np.array([.229,.224,.225]*2)).astype('float32')).permute(2,0,1)

def predict(m,x,t,passes=8):
    m.eval()
    with torch.no_grad():
        m.drop.train()
        samples=torch.stack([(m(x)/t).softmax(1) for _ in range(passes)])
        m.eval()
        p=samples.mean(0)
        entropy=-(p*p.clamp(min=1e-8).log()).sum(1)/np.log(5)
    return p,entropy

def cam(m,x):
    m.eval()
    logits,f=m(x,True)
    g=torch.autograd.grad(logits[:,3:].mean(),f)[0].mean((2,3),keepdim=True)
    heat=(f*g).sum(1,keepdim=True).relu()
    heat=F.interpolate(heat,x.shape[2:],mode='bilinear',align_corners=False)
    return (heat/(heat.amax()+1e-12)).detach()[0,0].numpy()
