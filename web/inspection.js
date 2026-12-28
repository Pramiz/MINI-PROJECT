let currentPlan,activeRecord,requestId=0
function recallPlot(d){
 const series=[d.scores.find(s=>s.id===d.method),d.scores.find(s=>s.id==='stub')]
 let svg='<svg viewBox="0 0 410 245" role="img" aria-label="Severe recall by inspection cutoff">'
 const x=i=>60+[0,103,309][i],y=v=>193-167*v
 for(let v of [0,.25,.5,.75,1])svg+='<path stroke="#344544" d="M52 '+y(v)+'H380"/><text x="3" y="'+(y(v)+4)+'" fill="#b2c4bb" font-size="12">'+pct(v)+'</text>'
 for(let i=0;i<3;i++)svg+='<text x="'+x(i)+'" text-anchor="middle" y="222" fill="#b2c4bb" font-size="13">'+[5,10,20][i]+'%</text>'
 for(let j of [1,0]){
  let s=series[j],color=j?'#ffa76b':'#b9f36d'
  svg+='<polyline points="'+s.curve.map((v,i)=>x(i)+','+y(v)).join(' ')+'" fill="none" stroke="'+color+'" stroke-width="2.5"/>'
  s.curve.forEach((v,i)=>svg+='<circle cx="'+x(i)+'" cy="'+y(v)+'" r="4" fill="'+color+'"><title>'+s.title+' · '+pct(v)+'</title></circle>')
 }
 return svg+'</svg><p>'+series[0].curve.map((v,i)=>[5,10,20][i]+'% → '+pct(v)).join(' &nbsp; / &nbsp; ')+'</p>'
}
function focusRecord(row){
 activeRecord=row
 all('#ilist button').forEach(b=>b.classList.toggle('on',Number(b.dataset.rank)===row.rank))
 $('idetail').textContent=row.tile+' · '+row.lat.toFixed(5)+', '+row.lon.toFixed(5)
 $('iphotos').innerHTML=['pre','post'].map((phase,i)=>'<div><img alt="'+phase+' disaster" src="/api/pair/'+row.tile+'/'+phase+'"><i style="left:'+row.x*100+'%;top:'+row.y*100+'%"></i><small>'+(i?'After':'Before')+'</small></div>').join('')
 $('ilabel').textContent='xBD label · '+row.label+'   /   Ranking score '+fmt(row.score)+'   /   Priority #'+row.rank
 try{$('inote').value=localStorage.getItem('revamp.review.'+row.uid)||''}catch{$('inote').disabled=true}
}
function listReview(){
 let sorted=[...currentPlan.picks].sort((a,b)=>a[$('iorder').value]-b[$('iorder').value])
 $('ilist').replaceChildren()
 sorted.forEach(v=>{
  let b=document.createElement('button');b.dataset.rank=v.rank
  b.innerHTML='<span>#'+v[$('iorder').value]+'</span> Tile '+Number(v.tile.split('_').at(-1))+' · '+v.uid.slice(0,6)+'<b>'+v.label+'</b>'
  b.onclick=()=>focusRecord(v);$('ilist').append(b)
 })
 $('ilist').scrollTop=0;focusRecord(sorted[0])
}
$('inote').onchange=()=>{try{localStorage.setItem('revamp.review.'+activeRecord.uid,$('inote').value)}catch{$('imsg').textContent='Browser storage unavailable. Review note was not saved.'}}
$('iorder').onchange=listReview
async function showPlan(){
 const id=++requestId,base='/api/inspection/'+[$('iev').value,$('imethod').value,$('icut').value].join('/')+'/'
 $('ibody').hidden=true;$('imsg').textContent='Reading evaluated building records…'
 ;['ipdf','icsv'].forEach(k=>$(k).removeAttribute('href'))
 try{
  let d=await get(base+'summary')
  if(id!==requestId)return
  currentPlan=d;$('ibody').hidden=false
  $('ipdf').href=base+'pdf';$('icsv').href=base+'csv'
  $('imsg').textContent='Scores rank candidates within this event. They are not probabilities. Severe includes major damage and destruction.'
  $('ikpi').innerHTML=[['Selected',d.k+' / '+d.n],['Severe found',d.hits+' / '+d.total],['Severe missed',d.total-d.hits],['Recall',pct(d.hits/d.total)]].map(([k,v])=>'<div><small>'+k+'</small><b>'+v+'</b></div>').join('')
  $('bars').innerHTML=d.scores.map(s=>'<button data-rank-method="'+s.id+'" class="ibar '+(s.id===d.method?'on':'')+'">'+s.title+'<span><i style="width:'+100*s.recall+'%"></i></span><b>'+s.hits+'/'+d.total+'</b></button>').join('')
  all('[data-rank-method]').forEach(b=>b.onclick=()=>{$('imethod').value=b.dataset.rankMethod;showPlan()})
  $('recall').innerHTML=recallPlot(d)
  $('itiles').innerHTML=table(['Tile','Classified','Selected','Severe found','Missed'],d.tiles.map(t=>[t.id,t.n,t.k,t.hits+' / '+t.total,t.total-t.hits]))
  $('ikm').textContent='Straight-line separation totals '+d.prior.toFixed(2)+' km in priority order and '+d.km.toFixed(2)+' km in proximity order. Both start at the highest-ranked footprint. No road or travel-time data is available.'
  listReview()
 }catch(e){if(id===requestId)$('imsg').textContent=e.message}
}
document.querySelector('[data-tab=inspection]').addEventListener('click',showPlan)
;['iev','imethod','icut'].forEach(id=>$(id).onchange=showPlan)
