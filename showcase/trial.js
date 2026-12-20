"use strict";
const $=id=>document.getElementById(id);
const controls=[...document.querySelectorAll('select')];
const overview=JSON.parse($('source').textContent);
const count=x=>x.toLocaleString('en-US');
const sign=(x,d=2)=> (x>0?'+':x<0?'−':'')+Math.abs(x).toFixed(d);
const put=(id,t)=>{$(id).textContent=t};
function paint(metric,unit,conclusion,heading,subtitle,values,places,center,caption,extra) {
  put('number',metric);put('unit',unit);put('conclusion',conclusion);
  put('heading',heading);put('subtitle',subtitle);put('note',caption);put('extra',extra);
  const scale=Math.max(0.000001,...values.map(v=>Math.abs(v[1])))*1.05;
  $('plot').classList.toggle('splitbar',center);
  $('plot').replaceChildren(...values.map(([name,x,light])=>{
    const bar=document.createElement('div');
    bar.className='item';
    const track=document.createElement('span');
    track.className='track';
    track.setAttribute('aria-hidden','true');
    const ink=document.createElement('span');
    ink.className='fill'+(light?' ghost':'')+(x<0?' negative':'');
    ink.style.width=(Math.abs(x)/scale*(center?50:100))+'%';
    ink.style.left=(center?50+Math.min(0,x)/scale*50:0)+'%';
    track.append(ink);
    const label=document.createElement('span'), value=document.createElement('b');
    label.textContent=name;
    value.textContent=center?sign(x,places):x.toFixed(places);
    bar.append(label,track,value);
    return bar;
  }));
}
function update() {
  const keys=Object.fromEntries(controls.map(node=>[node.id,node.value]));
  const state=new URLSearchParams(keys).toString();
  const link=document.body.dataset.address+'?'+state;
  $('share').href=link;
  try{history.replaceState(null,'','?'+state)}catch{}
  put('status','');
  const [fields,rows]=draw(keys);
  const body=$('comparison');
  body.replaceChildren(...[fields,...rows].map((parts,i)=>{
    const line=document.createElement('tr');
    for(const [j,word] of parts.entries()){
      const cell=document.createElement(!i||!j?'th':'td');
      if(!i||!j)cell.scope=!i?'col':'row';
      cell.textContent=word;
      line.append(cell);
    }
    return line;
  }));
  $('save').onclick=()=>{
    const rec=[fields,...rows].map(r=>[...Object.keys(keys).map(k=>r===fields?k:keys[k]),...r]);
    const csv=rec.map(r=>r.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n')+'\r\n';
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    a.download=document.body.dataset.report+'.csv';
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
    put('status','CSV prepared.');
  };
}
function restore(){
  const query=new URLSearchParams(location.search);
  for(const node of controls) {
    const key=query.get(node.id);
    node.value=key && [...node.options].some(o=>o.value===key)?key:node.dataset.initial;
  }
  update();
}
$('reset').onclick=()=>{for(const node of controls)node.value=node.dataset.initial;update()};
$('copy').onclick=async()=>{
  try {await navigator.clipboard.writeText($('share').href);put('status','Link copied.')}
  catch {put('status','Share the Public view link.');$('share').focus()}
};
for(const node of controls){node.dataset.initial=node.value;node.addEventListener('change',update)}
window.addEventListener('popstate',restore);
restore();

function draw({panel,trial,margin,cap}) {
  const row=overview[panel].find(r=>r.anchor===trial&&r.margin===+margin);
  const bounds=row.full_schedule.find(v=>v.cap===+cap);
  const {errors:e,delta:d,shuffled:sh}=row;
  const marks=[['Apple only',e.apple,true],['Fitbit only',e.fitbit,true],['By activity',e.bath,true],['After the trial',e.trial]];
  const outcomes=[[row.wins,'did better'],[row.losses,'did worse'],[row.switched-row.wins-row.losses,'tied']].filter(([n])=>n>0);
  const result=outcomes.length===1?(row.switched===1?'That wearer ':('All '+row.switched+' '))+outcomes[0][1]:outcomes.map(pair=>pair.join(' ')).join(', ');
  const action=!row.switched?'Nobody switched. The trial and Apple-only policies agree.':
   row.switched+' of '+row.people+' would switch to Fitbit. '+result+' on the other paired activities.';
  paint(sign(d),'percentage points vs Apple only',action,'Error on the other activities',
    'Mean absolute percentage error · lower is better',marks,2,false,
    row.anchors+' usable trials. Both watches recorded '+row.scored+' of '+row.planned+' target activities. With one wearer omitted, the difference ranges from '+sign(row.drop_one[0])+' to '+sign(row.drop_one[1])+' points.',
    'If missing errors lie between 0% and '+cap+'%, the change over all planned slots ranges from '+sign(bounds.low)+' to '+sign(bounds.high)+' points.'+(bounds.low<0&&bounds.high>0?' The result can reverse.':''));
  put('context','Giving Fitbit to the same number of people, '+count(sh.at_least_as_good)+' of '+count(sh.choices)+' assignments match or beat the trial. The average difference over these assignments is '+sign(sh.mean_delta)+' points.');
  return [['Measure','Value','Unit'],[
   ...marks.map(([label,x])=>[label,x,'% error']),
   ['People with a trial',row.anchors,'people'],['Switches',row.switched,'people'],['Observed pairs',row.scored,'pairs'],
   ['Improved',row.wins,'people'],['Unchanged',row.ties,'people'],['Worsened',row.losses,'people'],
   ['All assignments',sh.choices,'sets'],['As good or better',sh.at_least_as_good,'sets'],
   ['Mean change',d,'points'],['Full schedule low',bounds.low,'points'],['Full schedule high',bounds.high,'points']
  ]];
}
