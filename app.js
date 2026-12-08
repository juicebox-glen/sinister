const $=id=>document.getElementById(id);
const text=k=>new TextDecoder().decode(Uint8Array.from(atob(PAGES[k]),c=>c.charCodeAt(0)));
let now='',playing=false;
function show(id,extra={},mark=id){
  const s=STATES.find(s=>s[1]===id);if(!s||!s[3])return;
  now=id;
  const set=Object.entries({STATE:s[4],...extra}).map(([k,v])=>'window.'+k+'='+JSON.stringify(v)+';').join('');
  const html=text(s[3]).replace('<head>',()=>'<head><script>'+set+'<\/script>');
  /* a fresh frame each time, so every screen starts from the top */
  const f=document.createElement('iframe');f.id='f';f.title=s[2];$('f').replaceWith(f);f.srcdoc=html;
  if(s[3]==='games')f.onload=()=>f.contentWindow.focus(); /* so keys reach the game */
  document.querySelectorAll('#list button').forEach(b=>{const on=b.dataset.id===mark;b.setAttribute('aria-current',on);
    if(on&&innerWidth<=760)$('list').scrollTo({left:b.offsetLeft-$('list').offsetLeft-40,behavior:'smooth'})});
}
function pick(id){playing=false;$('test').hidden=true;show(id)}

/* ---- the run: what day it is and what you've done decide what you see ---- */
const DAYS=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
const fresh=veteran=>({day:1,entered:false,veteran,out:null,began:0,through:0,recap:0,seen:false});
let run=fresh(false);
try{run={...run,...JSON.parse(localStorage.getItem('onego-run'))}}catch(e){}
const save=()=>{try{localStorage.setItem('onego-run',JSON.stringify(run))}catch(e){}};
function where(){
  if(run.day===7)return'days';
  if(run.day===6)return'results';
  if(!run.entered)return run.day===1?'title':'days';
  if(run.out)return'out';
  if(run.through>=run.day)return run.day===5?'done':'made';
  return run.day>1&&run.recap<run.day?'recap':'how';
}
function go(id){
  $('when').textContent=DAYS[run.day-1];
  const extra={RUN:{day:run.day,out:run.out,entered:run.entered}};
  if(id==='days')extra.AHEAD=(7-run.day)*86400+14*3600+12*60+48;
  show(id,extra,'play');
}
/* what opening the link does */
function open_(){
  playing=true;$('test').hidden=false;
  /* started today's level and never finished it: that was your go */
  if(run.entered&&!run.out&&run.began===run.day&&run.through<run.day)run.out={day:run.day,why:'quit'};
  const id=where();
  save();go(id);
}
function newWeek(){run=fresh(run.veteran);save();open_()}
$('reopen').onclick=open_;
$('next').onclick=()=>{
  if(run.day===7){go('zero');return} /* Sunday night: the countdown hits zero */
  if(run.entered&&!run.out&&run.through<run.day)run.out={day:run.day,why:run.began===run.day?'quit':'missed'};
  run.day++;open_();
};
$('plus').onclick=()=>{try{localStorage.setItem('onego-coins',(+localStorage.getItem('onego-coins')||0)+10)}catch(e){}open_()};
$('over').onclick=()=>{try{for(const k of['onego-seen','onego-outseen','onego-coins','onego-owned','onego-got','onego-lost','onego-run','onego-name','onego-character-3','onego-score','onego-day'])localStorage.removeItem(k)}catch(e){}run=fresh(false);open_()};

{const b=document.createElement('button');b.type='button';b.dataset.id='play';b.textContent='▶ Play it';b.onclick=open_;$('list').append(b)}
for(const[group,id,label,page,,look]of STATES){
  if(group){const h=document.createElement('h2');h.textContent=group;$('list').append(h)}
  const b=document.createElement('button');b.type='button';b.dataset.id=id;b.disabled=!page;
  b.append(Object.assign(document.createElement('span'),{textContent:label}));
  if(look)b.append(Object.assign(document.createElement('small'),{textContent:look==='new'?'dungeon':'old look',className:look}));
  b.onclick=()=>pick(id);$('list').append(b);
}
/* single screens still hand on to each other */
const NEXT={'onego-open':'title','onego-enter':'how','onego-died':'out','onego-made':'made'};
/* in a run, the same messages change what has happened to you */
const PLAY={
  'onego-open':newWeek,
  'onego-enter':()=>{run.entered=run.veteran=true;open_()},
  'onego-began':()=>{run.began=run.day;save()},
  'onego-fell':()=>{run.out={day:run.day,why:'fell'};save()},
  'onego-died':open_,
  'onego-made':()=>{run.through=run.day;open_()},
  'onego:level':()=>go('level'),
  'onego:how':()=>{run.recap=run.day;save();go('how')},
  'onego:days':open_,
};
addEventListener('message',e=>{if(e.source!==$('f').contentWindow||typeof e.data!=='string')return;
  if(playing){PLAY[e.data]?.();return}
  const to=NEXT[e.data]||(e.data.startsWith('onego:')&&e.data.slice(6));if(to)pick(to)});
addEventListener('keydown',e=>{
  const d=e.key==='ArrowDown'?1:e.key==='ArrowUp'?-1:0;if(!d||now==='level')return;
  const ids=STATES.filter(s=>s[3]).map(s=>s[1]),i=ids.indexOf(now);e.preventDefault();pick(ids[(i+d+ids.length)%ids.length]);
});
open_();
