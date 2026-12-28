function visualBars(items,total){
 return '<div class="vbars">'+items.map(([label,n,color])=>'<div class="vrow"><span>'+label+'</span><div class="vtrack"><i style="width:'+(total?100*n/total:0)+'%;background:'+color+'"></i></div><strong>'+n.toLocaleString()+' · '+(total?100*n/total:0).toFixed(1)+'%</strong></div>').join('')+'</div>'
}
function visualRing(items,total){
 let offset=0;
 const stops=items.map(([label,n,color])=>{let start=offset;offset+=total?100*n/total:0;return color+' '+start+'% '+offset+'%'});
 return '<div class="vring" style="background:'+(total?'conic-gradient('+stops.join(',')+')':'#344544')+'"><div><strong>'+total.toLocaleString()+'</strong><small>Total</small></div></div>'
}
function renderAssessmentVisual(){
 if(!r||!r.pixels)return;
 const colors=['#77838a','#45b99a','#e5c35b','#ef934d','#e65c68'];
 const items=['Background','No damage','Minor damage','Major damage','Destroyed'].map((n,i)=>[n,Number(r.pixels[i])||0,colors[i]]);
 const total=items.reduce((s,v)=>s+v[1],0);
 $('visualSummary').innerHTML='<h2>What did the AI predict?</h2><p>Image pixels, not confirmed building counts. Background is included in the denominator.</p><div class="vlayout">'+visualRing(items,total)+visualBars(items,total)+'</div><p>Next: drag the before/after slider or choose Damage map. Review flagged candidates before making any decision.</p>';
}
function renderInspectionVisual(){
 if(!currentPlan)return;
 const d=currentPlan,items=[['Severe cases found',d.hits,'#45b99a'],['Severe cases missed',d.total-d.hits,'#e65c68']];
 $('inspectionVisual').innerHTML='<h2>How many severe cases did we find?</h2><p>Historical xBD labels, not live predictions. The selected inspection budget covers '+d.k+' of '+d.n+' classified buildings.</p><div class="vlayout">'+visualRing(items,d.total)+visualBars(items,d.total)+'</div><p>Missed cases remain important: a low ranking does not establish safety.</p>';
}
new MutationObserver(()=>{if(!$('workspace').hidden)renderAssessmentVisual()}).observe($('workspace'),{attributes:true,attributeFilter:['hidden']});
new MutationObserver(()=>{if(!$('ibody').hidden)renderInspectionVisual()}).observe($('ikpi'),{childList:true});
