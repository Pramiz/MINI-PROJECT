"""Generate a PDF from the same evaluated records as the dashboard."""
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader,simpleSplit
from reportlab.lib.colors import HexColor
from PIL import Image,ImageDraw
from inspection import *

def pdf(items):
    buf=io.BytesIO()
    c=Canvas(buf,pagesize=(595,842))
    c.setTitle('REVAMP | xBD inspection evidence')
    dark='#102c29';teal='#087f73';slate='#45615e';pale='#e7f1ee';orange='#a84923'
    def box(x,y,w,h,color):
        c.setFillColor(HexColor(color));c.rect(x,842-y-h,w,h,fill=1,stroke=0)
    def txt(x,y,s,size=10,color=dark,b=False):
        c.setFillColor(HexColor(color));c.setFont('Helvetica-Bold' if b else 'Helvetica',size);c.drawString(x,842-y,str(s))
    def lines(y,s,width=512):
        for line in simpleSplit(s,'Helvetica',10,width):
            txt(40,y,line,10,slate);y+=14
        return y
    def page(title,sub):
        box(0,0,595,102,dark)
        txt(40,28,'REVAMP     /     DISASTERIQ                                       xBD     /     HISTORICAL VALIDATION',9,'#bdf496',True)
        txt(40,62,title,23,'#ffffff',True);txt(40,84,sub,10,'#d0e4df')
        box(40,799,515,1,pale)
        txt(40,818,'xBD  /  Gupta et al.   •   CC BY-NC-SA 4.0   /   Research only. Do not use for dispatch.',9,slate)
        txt(538,818,str(c.getPageNumber()),9,teal,True)
    def section(y,s):txt(40,y,s,14,dark,True)
    def row(y,values,widths,head=False):
        x=40
        if head:box(40,y-14,515,20,pale)
        for v,w in zip(values,widths):
            txt(x+5,y,v,9,teal if head else dark,head);x+=w
    for d in items:
        sub=f"{d['methodTitle']}   /   First {d['budget']}% of classified buildings   /   {d['n']:,} eligible footprints"
        page(d['title'],sub)
        n=d['total'];h=d['hits'];k=d['k']
        for j,(name,value) in enumerate([('SELECTED',f'{k:,}'),('SEVERE FOUND',f'{h} of {n}'),('MISSED',str(n-h)),('RECALL',f'{h/n:.1%}')]):
            x=40+j*131;box(x,122,122,61,pale);txt(x+9,142,name,8,slate,True);txt(x+9,169,value,19,teal if j!=2 else orange,True)
        section(213,'Severe buildings captured at the selected budget')
        for i,s in enumerate(d['scores']):
            y=240+24*i;col=teal if s['id']==d['method'] else '#89aaa2'
            txt(40,y,s['title'],9,dark,s['id']==d['method']);box(185,y-9,265,10,pale)
            if s['hits']:box(185,y-9,265*s['recall'],10,col)
            txt(461,y,f"{s['hits']} / {n}   ({s['recall']:.1%})",9)
        section(425,'Recall by inspection budget')
        widths=[157,68,68,68,76,78]
        row(451,['Method','5%','10%','20%','Precision*','AP'],widths,True)
        for i,s in enumerate(d['scores']):
            row(474+20*i,[s['title'],*[f'{v:.1%}' for v in s['curve']],f"{s['precision']:.1%}",f"{s['ap']:.4f}"],widths)
        lines(619,'* Precision uses the selected budget. AP is average precision across the entire event ranking. Each budget rounds up. Severe means major damage or destroyed in the recorded post-event annotations.')
        section(675,'Interpretation')
        base=next(s['hits'] for s in d['scores'] if s['id']=='stub')
        lines(698,f"The selected ranking found {h} severe buildings in {k} selections. The original image-change heuristic found {base} at the same budget. {k-h} selections were intact or minor. These are retrospective matches to annotations, not completed field inspections.")
        lines(754,'Only five tiles represent each event. All severe earthquake examples occur in one tile. The results cannot establish reliability in another disaster.')
        c.showPage()
        page('Image-level evidence',d['title']+'   /   '+d['methodTitle']+'   /   Ranked selections outlined on post-event imagery')
        txt(40,126,'BEFORE                   AFTER                         TILE ALLOCATION',9,teal,True)
        for i,t in enumerate(d['tiles']):
            y=137+i*105
            for j,phase in enumerate(['pre','post']):
                im=Image.open('data/demo/images/'+t['id']+'_'+phase+'_disaster.png').convert('RGB').resize((420,420))
                if j:
                    draw=ImageDraw.Draw(im)
                    for r in d['picks']:
                        if r['tile']==t['id']:
                            x0,y0=420*r['x'],420*r['y']
                            draw.ellipse((x0-7,y0-7,x0+7,y0+7),outline='#ff9933' if r['severe'] else '#bbff66',width=4)
                c.drawImage(ImageReader(im),40+101*j,842-y-94,94,94)
            txt(255,y+20,t['id'],12,dark,True)
            txt(255,y+42,f"Selected {t['k']} of {t['n']} classified footprints",10,slate)
            txt(255,y+63,f"Recorded severe cases found   {t['hits']} / {t['total']}",10,teal,True)
            box(255,y+77,260,6,pale)
            if t['k']:box(255,y+77,260*t['k']/t['n'],6,teal)
        lines(681,'Orange rings mark selected severe cases. Lime rings mark other selections. Bars show the fraction of each tile selected. Coordinates come from real pre-event building polygons.')
        section(731,'Geographic ordering')
        lines(753,f"Straight-line sum in priority order: {d['prior']:.2f} km. Proximity order: {d['km']:.2f} km. Both start at the top-ranked building. These distances ignore roads, barriers and return trips. See CSV for every building ID.")
        c.showPage()
    page('Methods and limits','Data lineage   /   Independent event folds   /   Reproducible scoring')
    for y,title,body in [
        (141,'01   Source data','Ten paired xBD satellite tiles from DarkNem4377/DisasterIQ, data/demo. Pre-event footprint UIDs are joined to post-event labels. Of 1,860 footprints, 10 unclassified buildings are excluded. Of 1,850 scored buildings, 24 are major or destroyed. No synthetic buildings or damage labels are used.'),
        (246,'02   Feature extraction','A frozen general-purpose DINOv2 ViT-S/14 encoder compares paired patch embeddings by cosine dissimilarity. Grayscale structural dissimilarity is (1 - SSIM) / 2. Feature maps are pooled over known pre-event footprints. The neural branch uses the balanced Siamese attention checkpoint and eight dropout passes.'),
        (355,'03   Ranking','A 200-tree class-balanced random forest learns from paired RGB statistics, DINOv2 change and structural change in the other event. Hybrid score is the equal mean of four within-event percentile ranks: DINOv2, SSIM, forest and neural. Scores are relative ranks, not calibrated damage probabilities. UID breaks ties.'),
        (466,'04   Evaluation','Training for the target event excludes all its tiles. The top K scores maximize summed rank under one equal inspection slot per building. Labels measure performance after ranking. Budgets describe cutoffs in historical data, not actual staff, travel times or resources. No events were reserved for final external confirmation.'),
        (573,'05   Limitations','The two events have very different damage prevalence. Nearby buildings are correlated. Building outlines are supplied, and results do not measure automatic detection. Human review notes do not alter reference labels. No statistically reliable claim of superiority is supported.'),
        (677,'06   Reproduction and attribution','Run research/pilot.py and hybrid.py from the application root, then restart the server. See results/rankings.csv and models/*.json. xBD: Gupta et al., arXiv 1911.09296. DINOv2: Oquab et al., arXiv 2304.07193. Original code: github.com/DarkNem4377/DisasterIQ. See NOTICE-REVAMP.txt for terms.')]:
        section(y,title);lines(y+21,body)
    c.showPage();c.save()
    return buf.getvalue()
