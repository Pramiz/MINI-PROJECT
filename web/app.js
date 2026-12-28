const $=id=>document.getElementById(id),all=q=>[...document.querySelectorAll(q)]
const fmt=x=>Number(x).toFixed(3),pct=x=>(x*100).toFixed(1)+'%',zone=i=>'ABCD'[Math.floor(i/4)]+(i%4+1)
const names={post:'Post-only U-Net',siamese:'Siamese U-Net',attention:'Siamese attention',balanced:'Attention + focal Dice',transfer:'ResNet-34 transfer',paired:'Paired forest',post_only:'Post-only forest',change:'Mean change',stub:'Heuristic'}
let study,r,selected='transfer',layer='compare'
function table(cols,rows){return '<div class="sheet"><table><thead><tr>'+cols.map(c=>'<th>'+c+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
async function get(url,opt){let v=await fetch(url,opt);if(!v.ok)throw Error((await v.json().catch(()=>({}))).detail||'Analysis unavailable. Check the server.');return v.json()}
all('[data-tab]').forEach(b=>b.onclick=async()=>{
 all('section').forEach(s=>s.hidden=s.id!==b.dataset.tab)
 all('[data-tab]').forEach(k=>k.classList.toggle('on',k===b))
 if(b.dataset.tab==='lab')lab()
 if(b.dataset.tab==='audit'){
 let v=await get('/api/audit')
 $('log').innerHTML=v.valid?'<p>Links verified · '+v.chain.length+' entries</p>'+table(['UTC time','Source','Model','Digest prefix'],v.chain.reverse().map(d=>[d.time.slice(0,19),d.source,d.model,d.hash.slice(0,20)])):'Chain failed validation.'
 }
})
function reset(){let file=$('source').value!=='demo';$('files').hidden=!file;$('pairLabel').hidden=file;$('workspace').hidden=true;$('status').textContent='Ready for analysis.'}
;['source','tile','mode','pre','post'].forEach(id=>$(id).onchange=reset)
async function analyze(e){
 e?.preventDefault()
 let tile=$('tile').value,mode=$('mode').value,opt={method:'POST'},url='/api/demo/'+tile+'?mode='+mode
 if($('source').value!=='demo'){
 if(!$('pre').files.length||!$('post').files.length){$('status').textContent='Choose both images first.';return}
 let data=new FormData();data.append('before',$('pre').files[0]);data.append('after',$('post').files[0]);data.append('mode',mode);opt.body=data;url='/api/upload'
 }
 $('workspace').hidden=true;$('status').textContent='Processing paired imagery and eight dropout passes…'
 all('#run input,#run select,#go').forEach(k=>k.disabled=true)
 try{
 r=await get(url,opt)
 $('status').textContent=r.empty?'No foreground was detected. This is a model failure risk, not a safety finding. Footprint rankings below are conditional.':'Exploratory predictions only. Verify every finding against the imagery.'
 if(!r.empty&&r.pixels[3]+r.pixels[4]===0)$('status').textContent='No major or destroyed pixels predicted. Severe damage may still be present. Rankings use probabilities, not confirmed detections.'
 if(r.pixels[3]+r.pixels[4]>32768)$('status').textContent='Over half the image was classified as severe. Possible model failure. Verify the mask manually.'
 $('workspace').hidden=false
 $('before').src=r.before;$('after').src=r.after;$('marker').hidden=true
 $('event').textContent=r.source.replaceAll('-',' ').replace('_',' · ')
 $('stats').innerHTML='<div><b>'+r.rows.length+'</b>'+(r.source==='Upload'?'Regions':'Footprints')+'</div><div><b>'+r.rows.filter(v=>v.review).length+'</b>Review flags</div>'
 $('brief').textContent=names[mode]+' · '+(r.source==='Upload'?'Predicted connected regions, not building counts. Alignment shift (y,x) '+r.shift.join(', ')+' px.':'Known pre-event outlines. Model trained on the other event.')+' Scores are experimental.'
 $('answer').textContent='';$('location').textContent='Select a zone to locate it.';setLayer('compare');queue();inspect()
 }catch(err){$('status').textContent=err.message}
 finally{all('#run input,#run select,#go').forEach(k=>k.disabled=false)}
}
$('run').onsubmit=analyze
$('slider').oninput=()=>{let n=$('slider').value;$('before').style.clipPath='inset(0 '+(100-n)+'% 0 0)';$('separator').style.left=n+'%'}
$('slider').oninput()
function setLayer(l){
 layer=l;let compare=l==='compare',grid=l==='grid'
 all('[data-layer]').forEach(b=>b.classList.toggle('on',b.dataset.layer===l))
 ;['slider','before','tags','separator'].forEach(id=>$(id).hidden=!compare)
 $('grid').hidden=!grid;$('after').classList.toggle('muted',grid)
 $('overlay').hidden=grid||compare;if(!grid&&!compare)$('overlay').src=r[l]
 $('caption').textContent={compare:'Drag the divider to compare acquisition dates.',mask:'Green · intact    Yellow · minor    Orange · major    Red · destroyed    Clear · background',entropy:'Warm pixels indicate higher predictive entropy across all five classes.',cam:'Warm pixels contribute positively to the average major and destroyed logits. This is not a damage mask.',grid:'Height represents estimated severe burden. Select a cell to inspect it.'}[l]
 if(grid)drawGrid()
}
all('[data-layer]').forEach(b=>b.onclick=()=>setLayer(b.dataset.layer))
function locate(x,y){if(layer==='grid')setLayer('mask');$('marker').hidden=false;$('marker').style.left=x*100+'%';$('marker').style.top=y*100+'%'}
function choose(z){
 locate((z.id%4+.5)/4,(Math.floor(z.id/4)+.5)/4)
 $('location').textContent=zone(z.id)+' · '+z.count+' candidates · '+z.review+' flags'+(z.pos?' · Approx. '+z.pos.map(x=>x.toFixed(4)).join(', '):'')
}
function drawGrid(){
 $('grid').replaceChildren()
 let max=Math.max(...r.zones.map(z=>z.burden),.001)
 r.zones.forEach(z=>{let b=document.createElement('button'),f=z.burden/max;b.style.background='hsl('+(155-145*f)+' 45% 32% / .9)';b.style.transform='translateZ('+f*48+'px)';b.textContent=zone(z.id)+' · '+z.burden.toFixed(1);b.onclick=()=>choose(z);$('grid').append(b)})
}
function queue(){
 const k=$('sort').value,arr=r.zones.filter(z=>z.count).sort((a,b)=>b[k]-a[k])
 $('queue').replaceChildren()
 arr.forEach(z=>{let b=document.createElement('button');b.className='zone';b.innerHTML=zone(z.id)+'<span><i style="width:'+100*z[k]/(arr[0][k]||1)+'%"></i></span>'+(k==='review'?z[k]:k==='intensity'?pct(z[k]):z[k].toFixed(2));b.onclick=()=>choose(z);$('queue').append(b)})
 if(!arr.length)$('queue').textContent='No candidate regions.'
}
function take(){return r.rows.slice(0,Math.ceil(parseInt($('budget').value)*r.rows.length/100))}
function inspect(){
 let rows=take();$('budgetCount').textContent=rows.length+' of '+r.rows.length
 $('inspect').replaceChildren()
 rows.forEach((v,i)=>{let b=document.createElement('button');b.className='zone';b.textContent='#'+(i+1)+' · '+zone(v.zone)+' · '+pct(v.severe)+' severe'+(v.review?' · Review':'');b.onclick=()=>{locate(v.x,v.y);$('caption').textContent='Conditional on a footprint | '+['Intact','Minor','Major','Destroyed'].map((c,j)=>c+' '+pct(v.probability[j])).join(' · ')+' | Background '+pct(v.background)};$('inspect').append(b)})
}
$('sort').onchange=queue;$('budget').onchange=inspect
$('save').onclick=()=>{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([['uid,zone,x_fraction,y_fraction,severe,entropy,background,review',...take().map(v=>[v.uid,zone(v.zone),v.x,v.y,v.severe,v.uncertainty,v.background,v.review].join(','))].join('\n')],{type:'text/csv'}));a.download='inspection.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
$('ask').onsubmit=e=>{e.preventDefault();let q=$('question').value.toLowerCase(),top=[...r.zones].sort((a,b)=>b.burden-a.burden)[0];$('answer').textContent=/zone|where|first/.test(q)?top.count?'Highest estimated severe burden is '+zone(top.id)+' with '+top.burden.toFixed(2)+' expected severe candidates. Verify manually.':'No candidates detected.':/budget|inspect/.test(q)?'Inspect '+take().length+' candidates at the selected budget.':/confidence|uncertainty|review/.test(q)?'Review is flagged when normalized conditional entropy exceeds 0.65 or mean background probability exceeds 0.5. These thresholds are exploratory.':/model|method/.test(q)?r.model+' uses eight dropout passes. See Research for performance.':'I can explain this run’s zones, inspection budget, confidence flags and model.'}
function plot(title,lines){
 const max=Math.max(.0001,...lines.flatMap(a=>a.map(p=>p[1]))),x=Math.max(...lines[0].map(p=>p[0]),1)
 return '<div><h3>'+title+'</h3><svg viewBox="0 0 360 170">'+lines.map((a,i)=>'<polyline fill="none" stroke-width="2" stroke="'+(i?'#f3a968':'#b9f36d')+'" points="'+a.map(p=>[8+344*p[0]/x,160-150*p[1]/max].join(',')).join(' ')+'"/>').join('')+'</svg><p>Y 0–'+max.toPrecision(3)+' · X 0–'+x+'</p></div>'
}
function lab(){
 let runs=study.runs.filter(d=>d.event===$('fold').value),d=runs.find(x=>x.mode===selected)||runs[0]
 $('runs').innerHTML=table(['Select model','Macro-F1','Severe pixel AP','ECE','Seconds / tile'],runs.map(v=>['<button class="'+(d===v?'on':'')+'" data-mode="'+v.mode+'">'+names[v.mode]+'</button>',fmt(v.macro),Number(v.ap).toFixed(5),fmt(v.ece),fmt(v.seconds)]))
 all('[data-mode]').forEach(b=>b.onclick=()=>{selected=b.dataset.mode;lab()})
 let labels=['Background','Intact','Minor','Major','Destroyed']
 $('detail').innerHTML='<h2>'+names[d.mode]+'</h2><p>Train '+d.train.length+' · Validation '+d.validation.length+' · Test '+d.test.length+' tiles · Selected epoch '+d.epoch+' · Temperature '+d.temperature+'. Macro-F1 excludes background and scores absent classes as zero. AP measures severe pixels. Calibration error includes background.</p><div class="plots">'+plot('Loss · training (green) / validation (orange)',[1,2].map(j=>d.history.map(h=>[h[0],h[j]])))+plot('Precision vs recall · severe pixels',[d.pr])+'</div>'+table(['Class','Precision','Recall','Dice / F1','IoU'],labels.map((n,i)=>[n,...[d.precision,d.recall,d.f1,d.iou].map(a=>fmt(a[i]))]))+'<h3>Confusion matrix · rows are actual labels</h3>'+table(['Actual ↓ / predicted →',...labels],labels.map((n,i)=>[n,...d.matrix[i]]))
 let z=$('unit').value==='zones'
 $('rank').innerHTML=table(['Method','Inspected','Severe found','Recall'],study[$('unit').value].filter(v=>v.event===d.event&&v.budget===$('pct').value).map(v=>[names[v.method]||v.method.replaceAll('_',' '),v.inspected+' '+(z?'zones':'buildings'),v.found+' / '+v.total,pct(v.recall)]))
}
;['fold','unit','pct'].forEach(id=>$(id).onchange=lab)
$('day').value=new Date(Date.now()-86400000).toISOString().slice(0,10)
$('gibs').onsubmit=e=>{
 e.preventDefault()
 const x=Number($('lon').value),y=Number($('lat').value)
 $('satmsg').textContent='Requesting a 4° regional scene…'
 $('sat').hidden=true
 $('sat').onload=()=>{$('sat').hidden=false;$('satmsg').textContent='NASA EOSDIS GIBS · MODIS Terra · '+$('day').value+' · Blank areas may indicate no coverage.'}
 $('sat').onerror=()=>{$('satmsg').textContent='Imagery unavailable. Check the date, network and NASA service.'}
 $('sat').src='/api/satellite?'+new URLSearchParams({lat:y,lon:x,day:$('day').value})
}
get('/api/study').then(s=>{
 study=s;s.ids.forEach(id=>$('tile').add(new Option(id.replaceAll('-',' ').replace('_',' · '),id)))
 $('tile').value=s.ids.at(-1);analyze()
}).catch(e=>$('status').textContent=e.message)
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{})
