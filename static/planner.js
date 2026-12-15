import {beginLoading} from './loading.js'
import {help,helpLabel} from './help.js'
import {picker,colorEvent,studentColorPicker} from './catalog.js'
import {$,$$,h,button,input,select,options,ctx,data,get,modal,close,api,inlineFeedback,confirmBox,resultBox,error,badge,days,clock,formData,syncDialog} from './ui.js'
let cohort=null, dayIndex=0, selectedCycle=null
export function showGroup(id){cohort=Number(id);selectedCycle=get('cohorts',cohort).cycle;dayIndex=0}
const scheduleGroup=id=>(data().schedule_groups||[]).find(g=>g.cohort===Number(id));
const current=()=>{
 const g=get('cohorts',scheduleGroup(cohort)?.canonical||cohort);
 return data().plans.find(p=>p.cohort===g.id)||(g.id?{cohort:g.id,...g.defaults,published:false}:null)
}
const scheduleGroupName=id=>{const g=get('cohorts',id),c=get('cycles',g.cycle);return (c.abbr||c.code||'')+' · '+g.year+'º · '+(g.group_name?'Grupo '+g.group_name+' · '+g.turn_name:g.name)}
const shiftName=name=>String(name||'').replace(/^(.+?)\s*·\s*(Mañana|Tarde)$/i,'$2 · $1')
const sessionContext=p=>scheduleGroupName(p.cohort)
const jsonValue=(raw,fallback)=>typeof raw==='string'?JSON.parse(raw):raw??fallback;
const records=p=>[{key:1,pos:p.after_slot,duration:p.pause,days:jsonValue(p.pause_days,{}),positions:jsonValue(p.pause_positions,{})},{key:2,pos:p.after_slot2,duration:p.pause2||0,days:jsonValue(p.pause2_days,{}),positions:jsonValue(p.pause2_positions,{})},...jsonValue(p.extra_recesses,[])].filter(b=>b.duration>0);
const overrides=(p,key)=>records(p).find(b=>b.key===key)?.days||{};
const positions=(p,key)=>records(p).find(b=>b.key===key)?.positions||{};
const recesses=(p,day=null)=>records(p).map(b=>({...b,pos:day!==null&&Object.hasOwn(b.positions,day)?b.positions[day]:b.pos,duration:b.days[day]??b.duration})).filter(b=>b.pos!==null).sort((a,b)=>a.pos-b.pos);
function packRecesses(p,list){const values={...p};for(const [key,prefix,field] of [[1,'pause','after_slot'],[2,'pause2','after_slot2']]){const b=list.find(b=>b.key===key);Object.assign(values,{[prefix]:b?.duration||0,[field]:b?.pos??Math.min(key===1?3:5,p.slots),[prefix+'_days']:b?.days||{},[prefix+'_positions']:b?.positions||{}})}values.extra_recesses=list.filter(b=>b.key>2).map(({key,pos,duration,days,positions})=>({key,pos,duration,days,positions}));return values}
const recessNumber=(p,key)=>recesses(p).findIndex(b=>b.key===key)+1;
const possiblePositions=p=>Array.from({length:p.slots+1},(_,i)=>i);
function dayChoices(p,key,day){const others=recesses(p,day).filter(b=>b.key!==key);return possiblePositions(p).filter(pos=>!others.some(b=>b.pos===pos)).map(pos=>({pos,time:p.start+p.duration*pos+others.filter(b=>b.pos<pos).reduce((a,b)=>a+b.duration,0)}))}
function commonChoices(p,key){const enabled=days.map((_,day)=>day).filter(day=>recesses(p,day).some(b=>b.key===key));if(!enabled.length)return [];return dayChoices(p,key,enabled[0]).flatMap(choice=>{const perDay=Object.fromEntries(enabled.map(day=>[day,dayChoices(p,key,day).find(c=>c.time===choice.time)?.pos]));return Object.values(perDay).every(v=>v!==undefined)?[{time:choice.time,pos:choice.pos,perDay}]:[]})}
const start=(p,s,day=null)=>p.start+p.duration*s+recesses(p,day).filter(b=>s>=b.pos).reduce((a,b)=>a+b.duration,0);
const breakStart=(p,b,day=null)=>p.start+p.duration*b.pos+recesses(p,day).filter(o=>o.pos<b.pos).reduce((a,o)=>a+o.duration,0);
const allowed=p=>{const g=get('cohorts',p.cohort);return data().modules.filter(m=>data().links.some(l=>l.module===m.id&&l.cycle===g.cycle&&l.year===g.year))}
const daySelect=()=>'<div class="mobileonly mb-3">'+select('viewday','Día de la semana',days.map((d,i)=>[i,d]),dayIndex)+'</div>'
const moduleShort=(name,code)=>{
 const known={MP0612:'DWEC',MP0613:'DWES',MP0615:'DIW',MP0614:'DAW',MP0484:'BD',MP0485:'PROG',MP0483:'SI',MP0487:'ED',MP0373:'LMSGI',MP0179:'ING',MP1710:'IPE II',MP1709:'IPE I',MP5021:'IC',MP5022:'BRS',MP5023:'PPS',MP5024:'AFI',MP5025:'HE',MP5026:'NC'}
 return known[code]||String(name).split(/\s+/).filter(w=>!['de','del','la','las','el','los','en','y','e','a','al','para'].includes(w.toLowerCase())).map(w=>w[0]).join('').toUpperCase().slice(0,7)||'Módulo'
}
const eventLabel=(e,count=1,rooms=[e.room],compact=false)=>'<strong>'+h(moduleShort(e.name,e.code))+(compact?'':' <span class="event-code">· '+h(e.code)+'</span>')+'</strong>'+(compact?'':'<span class="event-name">'+h(e.name)+'</span>')+'<small>'+h(rooms.join(' / '))+(count>1?' · '+count+' ses.':'')+((e.teacher_name||typeof e.teacher==='string'&&e.teacher)?' · '+h(e.teacher_name||e.teacher):'')+'</small>'+(compact?'<small>'+h(e.year+'º '+e.cycle_abbr)+'</small>':'')
const freeSlot=(day,i,a,b)=>button('<span class="free-slot-label"><span aria-hidden="true">＋</span> Franja libre</span><small class="free-slot-time">'+clock(a)+' – '+clock(b)+'</small>','lesson','slotadd','data-day="'+day+'" data-slot="'+i+'" aria-label="Añadir sesión, '+days[day]+' '+clock(a)+'"');
function grid(events,spans,editable,p){
 if(!editable)return personalGrid(events,spans);
 return customWeek(events,p);
}
// A minute-based shared axis makes different daily durations visible without
// changing the logical slot IDs used by the API or drag-and-drop.
function customWeek(events,p){
 const mobile=matchMedia('(max-width:991.98px)').matches,visible=mobile?[dayIndex]:[0,1,2,3,4],offset=mobile?1:2;
 const finish=Math.max(start(p,p.slots),...visible.map(day=>start(p,p.slots,day))),total=finish-p.start;
 // Shared axis: preserve chronological alignment and reserve readable minimum heights.
 const minuteHeights=Array(total).fill(Math.max(1.7,50/p.duration));
 for(const day of visible)for(const b of recesses(p,day)){const a=breakStart(p,b,day);const height=Math.max(1.7,22/b.duration);for(let t=a;t<a+b.duration;t++)minuteHeights[t-p.start]=Math.max(minuteHeights[t-p.start],height);}
 const row=n=>n-p.start+offset,at=(a,b,col)=>'grid-row:'+row(a)+' / '+row(b)+';grid-column:'+col;
 const differentDays=visible.some(day=>Array.from({length:p.slots},(_,i)=>start(p,i,day)).some((time,i)=>time!==start(p,i,visible[0])));
 let body=mobile?'':'<div class="axis-reference" title="'+(differentDays?'Horas de referencia del lunes. Consulta las horas reales en cada sesión.':'Inicio y fin de cada franja')+'">'+(differentDays?'Horas · Lun.':'Horas')+'</div><div class="recess-gutter-heading" title="Mover recreos de toda la semana">Recreos</div>'+days.map(d=>'<strong class="day">'+d+'</strong>').join('');
 const axisDay=visible[0];
 for(let i=0;i<p.slots;i++){const a=start(p,i,axisDay),b=a+p.duration;body+='<div class="time custom-axis slot-axis" style="'+at(a,b,1)+'"><b>'+clock(a)+'</b><span>'+clock(b)+'</span></div>'}
 for(const b of recesses(p,axisDay)){const a=breakStart(p,b,axisDay),end=a+b.duration;body+='<div class="time custom-axis break-axis" style="'+at(a,end,1)+'" title="Recreo · '+clock(a)+' – '+clock(end)+'">'+clock(a)+' – '+clock(end)+'</div>'}
 for(const b of recesses(p)){if(!days.some((_,day)=>recesses(p,day).some(o=>o.key===b.key)))continue;const a=breakStart(p,b),end=a+b.duration;body+='<button type="button" class="recess-global-handle" data-move="'+b.key+'" data-global="true" style="'+at(a,end,2)+'" aria-label="Mover recreo '+recessNumber(p,b.key)+' de toda la semana" data-hover-hint="Arrastra para mover este recreo en toda la semana"><svg viewBox="0 0 16 16" width="13" height="13" fill="currentColor" aria-hidden="true"><circle cx="5" cy="3" r="1.3"/><circle cx="11" cy="3" r="1.3"/><circle cx="5" cy="8" r="1.3"/><circle cx="11" cy="8" r="1.3"/><circle cx="5" cy="13" r="1.3"/><circle cx="11" cy="13" r="1.3"/></svg><span>R'+recessNumber(p,b.key)+'</span></button>'}
 for(const [col,day] of visible.entries()){
  const column=col+3,rests=recesses(p,day);
  for(const b of rests){const a=breakStart(p,b,day),end=a+b.duration;body+='<div class="break custom-break'+(b.duration<12?' short-break':'')+'" style="'+at(a,end,column)+'" data-move="'+b.key+'" data-day="'+day+'" tabindex="0" role="button" aria-haspopup="dialog" aria-expanded="false" data-hover-hint="Arrástralo para cambiar la hora del recreo" aria-label="Recreo '+b.key+' de '+days[day]+'. Pulsa para ver acciones o arrastra para mover"><span>Recreo · '+clock(a)+' – '+clock(end)+' · '+b.duration+' min</span></div>'}
  for(let i=0;i<p.slots;i++){const a=start(p,i,day);body+='<div class="custom-slot-anchor" data-slot="'+i+'" data-day="'+day+'" data-start="'+a+'" data-end="'+(a+p.duration)+'" style="'+at(a,a+p.duration,column)+'"></div>'}
  for(let i=0;i<p.slots;i++){
   const a=start(p,i,day),entries=events.filter(e=>e.day===day&&e.slot===i);let end=a+p.duration,ids=entries.map(e=>e.id),rooms=entries.map(e=>e.room),last=i;
   if(entries.length===1){const first=entries[0];for(let j=i+1;j<p.slots;j++){const next=events.filter(e=>e.day===day&&e.slot===j);if(start(p,j,day)!==end||next.length!==1||next[0].module!==first.module||next[0].teacher!==first.teacher)break;last=j;end+=p.duration;ids.push(next[0].id);if(!rooms.includes(next[0].room))rooms.push(next[0].room)}}
   body+='<div class="cell custom-cell" style="'+at(a,end,column)+'">'+(entries.length?entries.map(e=>'<button class="event" style="--c:'+h(e.color)+'" aria-haspopup="dialog" aria-expanded="false" data-action="lessonSelected" data-id="'+e.id+'" data-ids="'+ids.join(',')+'">'+eventLabel(e,ids.length,rooms)+'<small class="custom-event-time">'+clock(a)+' – '+clock(end)+'</small></button>').join(''):freeSlot(day,i,a,end))+'</div>';i=last;
  }
 }
 return '<div class="week custom-week" style="grid-template-rows:'+(mobile?'':'36px ')+minuteHeights.map(v=>v.toFixed(3)+'px').join(' ')+'">'+body+'</div>';
}
function spinner(name){return '<span class="spinner"><button type="button" data-step="1" data-target="'+name+'" aria-label="Aumentar"><i></i></button><button type="button" data-step="-1" data-target="'+name+'" aria-label="Reducir"><i></i></button></span>'}
function timeControl(start){const [hh,mm]=clock(start).split(':');return '<div class="field">'+helpLabel('Hora de inicio','start-hour')+'<div class="segmented-time"><input type="text" inputmode="numeric" maxlength="2" id="start-hour" aria-label="Hora de inicio: horas" value="'+hh+'"><span>:</span><input type="text" inputmode="numeric" maxlength="2" id="start-minute" aria-label="Hora de inicio: minutos" value="'+mm+'">'+spinner('time')+'<input type="hidden" name="plan-start" value="'+clock(start)+'"></div></div>'}
function numberControl(name,title,value,min,max){return '<div class="field">'+helpLabel(title,'f-'+name)+'<div class="numeric-control"><input class="form-control" id="f-'+name+'" name="'+name+'" type="number" min="'+min+'" max="'+max+'" value="'+value+'"><span>min</span>'+spinner(name)+'</div></div>'}
let activeSegment='start-hour'
function commitTime(){const a=$('#start-hour'),b=$('#start-minute'),hidden=$('[name=plan-start]');if(!a||!b||!hidden)return;const norm=(v,max)=>Math.min(max,Math.max(0,Number(v)||0));const value=clock(norm(a.value,23)*60+norm(b.value,59));[a.value,b.value]=value.split(':');if(value!==hidden.value){hidden.value=value;hidden.dispatchEvent(new Event('change',{bubbles:true}))}}
if(typeof document!=='undefined')document.addEventListener('focusin',e=>{if(e.target.matches('#start-hour,#start-minute')){activeSegment=e.target.id;e.target.select()}})
if(typeof document!=='undefined')document.addEventListener('input',e=>{if(e.target.matches('#start-hour,#start-minute'))e.target.value=e.target.value.replace(/[^0-9]/g,'').slice(0,2)})
if(typeof document!=='undefined')document.addEventListener('focusout',e=>{if(e.target.matches('#start-hour,#start-minute')&&!e.relatedTarget?.closest('.segmented-time'))commitTime()})
if(typeof document!=='undefined')document.addEventListener('keydown',e=>{if(e.target.id==='new-room-name'&&e.key==='Enter'){e.preventDefault();e.target.closest('.room-create-panel').querySelector('[data-action=addRoom]').click();return}if(!e.target.matches('#start-hour,#start-minute'))return;if(e.key==='Enter'){e.preventDefault();commitTime()}if(['ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();const n=e.target.id==='start-hour'?24:60;e.target.value=String((Number(e.target.value)+(e.key==='ArrowUp'?1:n-1))%n).padStart(2,'0');e.target.select()}})
if(typeof document!=='undefined')document.addEventListener('pointerdown',e=>{if(e.target.closest('.spinner button'))e.preventDefault()})
if(typeof document!=='undefined')document.addEventListener('click',e=>{const btn=e.target.closest('.spinner button');if(!btn)return;const step=Number(btn.dataset.step);if(btn.dataset.target==='time'){const field=$('#'+activeSegment),n=activeSegment==='start-hour'?24:60;field.value=String((Number(field.value)+n+step)%n).padStart(2,'0');commitTime()}else{const field=$('[name="'+btn.dataset.target+'"]');field.value=Math.max(Number(field.min),Math.min(Number(field.max),Number(field.value)+step));field.dispatchEvent(new Event('change',{bubbles:true}));if(field.closest('#dialog'))syncDialog()}})
function sessionModules(p,l){
 const all=allowed(p).map(m=>{const n=data().lessons.filter(e=>e.plan===p.id&&e.module===m.id&&e.id!==l.id).length;const complete=n>=m.weekly&&m.id!==l.module;const unassigned=!data().teacher_modules?.some(t=>t.module===m.id)&&!m.teacher;return [m.id,moduleShort(m.name,m.code)+' · '+m.name,{short:moduleShort(m.name,m.code),color:m.color,status:unassigned?'Sin profesor':complete?'Completo':n+' / '+m.weekly+' · falta '+Math.max(0,m.weekly-n),tone:complete||unassigned?'neutral':'pending',disabled:complete||unassigned}]})
 all.sort((a,b)=>Number(a[2].disabled)-Number(b[2].disabled));return [['','Selecciona un módulo'],...all]
}
function sessionSlots(form){return form.elements.slot?(form.elements.slot.value===''?[]:[Number(form.elements.slot.value)]):[...new FormData(form).getAll('slots')].map(Number).sort((a,b)=>a-b)}
function sessionValues(form){return {module:form.elements.module.value,teacher:form.elements.teacher.value,day:form.elements.day.value,slots:sessionSlots(form),room:form.elements.room.value}}
function refreshSessionOptions(form,p,l,wanted=[],roomValue=''){
 const d=data(),day=form.elements.day.value,mod=get('modules',form.elements.module.value),other=d.lessons.filter(e=>e.id!==l.id&&String(e.day)===day)
 const assigned=(d.teacher_modules||[]).filter(t=>t.module===mod.id).map(t=>get('teachers',t.teacher)).filter(t=>t.id);
 if(!assigned.length&&mod.teacher)assigned.push(get('teachers',mod.teacher));
 const prev=Number(form.elements.teacher.value)||((l.module===mod.id)?(l.teacher||mod.teacher):null);
 const tid=assigned.some(t=>t.id===prev)?prev:assigned.length===1?assigned[0].id:'';
 form.elements.teacher.innerHTML=options([['','Selecciona un profesor'],...assigned.map(t=>[t.id,t.name])],tid);
 const overlap=(e,i)=>{const plan=d.plans.find(x=>x.id===e.plan);return plan&&start(p,i,Number(day))<start(plan,e.slot,Number(day))+plan.duration&&start(plan,e.slot,Number(day))<start(p,i,Number(day))+p.duration}
 const rows=Array.from({length:p.slots},(_,i)=>{const clash=other.find(e=>e.plan===p.id&&e.slot===i);const teacher=tid&&other.find(e=>(e.teacher||get('modules',e.module).teacher)===tid&&overlap(e,i));return [i,clock(start(p,i,Number(day)))+' – '+clock(start(p,i,Number(day))+p.duration),{status:clash?get('modules',clash.module).code:teacher?'Profesor ocupado':'Libre',tone:clash||teacher?'neutral':'ok',disabled:!!(clash||teacher)}]})
 const remaining=mod.id?Math.max(0,mod.weekly-d.lessons.filter(e=>e.plan===p.id&&e.module===mod.id&&e.id!==l.id).length):p.slots
 const valid=wanted.filter(i=>rows.some(([key,_,info])=>key===i&&!info.disabled)).slice(0,remaining)
 if(form.elements.slot){form.elements.slot.innerHTML=options([['','Selecciona una franja'],...rows],valid[0]??'')}
 else {const multi=form.querySelector('.session-slot-multi'),focused=document.activeElement?.name==='slots'?document.activeElement.value:null;multi.querySelector('.session-slot-options').innerHTML=rows.map(([i,label,info])=>'<label class="association-option '+(info.disabled?'slot-occupied':'')+'"><input type="checkbox" class="form-check-input" name="slots" value="'+i+'" '+(valid.includes(i)?'checked':'')+(info.disabled?' disabled':'')+'><span>'+h(label)+'</span><small class="option-status '+info.tone+'">'+h(info.status)+'</small></label>').join('');multi.querySelector('#slot-multi-caption').textContent=valid.length?valid.map(i=>rows[i][1]).join(', '):'Selecciona una o varias franjas';multi.classList.toggle('has-selection',valid.length>0);if(focused!==null)multi.querySelector('input[value="'+focused+'"]')?.focus({preventScroll:true})}
 const rooms=d.rooms.map(r=>{const occupied=valid.length&&other.find(e=>e.room===r.id&&valid.some(i=>overlap(e,i)));const g=occupied&&d.plans.find(x=>x.id===occupied.plan);return [r.id,r.name,{status:valid.length?(occupied?'Ocupada · '+scheduleGroupName(g.cohort):'Libre'):'',tone:occupied?'neutral':'ok',disabled:!!occupied}]})
 form.elements.room.innerHTML=options([['','Selecciona un aula'],...rooms],rooms.some(([key,_,info])=>String(key)===String(roomValue)&&!info.disabled)?roomValue:'')
 syncDialog()
}
const roomManagerMarkup=()=>'<div class="room-manager" hidden><div class="resource-title"><strong>Aulas disponibles</strong>'+button('＋ Añadir aula','newRoom','soft compact')+'</div><div class="room-management-list resource-list"></div></div><div class="room-create-panel" hidden><label class="room-editor-label" for="new-room-name">Nueva aula</label>'+help('Nueva aula')+'<div class="room-create-controls"><input id="new-room-name" class="form-control" maxlength="80" placeholder="Ej. Aula 3.1" autocomplete="off"><button type="button" class="btn btn-primary" data-action="addRoom">＋ Añadir</button><button type="button" class="btn btn-light" data-action="cancelRoom">Cancelar</button></div><small class="room-error" role="alert"></small></div>';
function renderRoomList(form){
 const list=form.querySelector('.room-management-list');if(!list)return;
 list.innerHTML=data().rooms.map(r=>'<div class="resource-row"><span>'+h(r.name)+'</span><div class="actions">'+button('<img class="list-icon" src="/static/edit.svg" alt="">','editRoom','soft compact','data-id="'+r.id+'" aria-label="Editar '+h(r.name)+'"')+button('<img class="list-icon" src="/static/delete.svg" alt="">','deleteRoom','danger compact','data-id="'+r.id+'" aria-label="Eliminar '+h(r.name)+'"')+'</div></div>').join('')||'<p class="muted">Todavía no hay aulas.</p>';
}
function roomEditor(form,id,remove=false){
 const panel=form.querySelector('.room-create-panel'),field=panel.querySelector('#new-room-name'),r=get('rooms',id);panel.hidden=false;panel.dataset.roomId=id||'';panel.dataset.remove=remove?'1':'';panel.querySelector('.room-editor-label').textContent=remove?'¿Eliminar '+r.name+'?':id?'Editar aula':'Nueva aula';field.value=id?r.name:'';field.hidden=remove;panel.querySelector('[data-action=addRoom]').textContent=remove?'Eliminar':id?'Guardar':'＋ Añadir';panel.querySelector('[data-action=addRoom]').classList.toggle('btn-danger',remove);panel.querySelector('[data-action=addRoom]').classList.toggle('btn-primary',!remove);panel.querySelector('.room-error').textContent=remove?'También se eliminarán las sesiones asignadas a esta aula.':'';if(!remove)field.focus();
}
export function plansPage(){
 const d=data();
 if(!d.cohorts.some(g=>g.id===Number(cohort))){
  if(selectedCycle&&d.cycles.some(c=>c.id===selectedCycle))cohort=d.cohorts.find(g=>g.cycle===selectedCycle)?.id??null;
  else{cohort=d.plans[0]?.cohort||d.cohorts[0]?.id;selectedCycle=get('cohorts',cohort).cycle||d.cycles[0]?.id;}
 }
 const p=current()
 const head='<span class="eyebrow">Planificación</span><div class="bar"><div><h1>Gestión de horarios</h1><p>Asigna días, horas y aulas a cada módulo. Un curso no puede tener dos sesiones a la misma hora.</p></div></div>'
 const g=get('cohorts',cohort)
 const cid=g.cycle||selectedCycle||d.cycles[0]?.id,c=get('cycles',cid);selectedCycle=cid;
 const cycleField=select('pc','Ciclo formativo',d.cycles.map(c=>[c.id,c.abbr+' · '+c.name,{meta:c.code+' · '+c.category}]),cid).replace('</select>','</select><span class="filter-cycle-copy" aria-hidden="true"><span>'+h(c.abbr?c.abbr+' · '+c.name:'Selecciona un ciclo')+'</span><small>'+h(c.code?c.code+' · '+c.category:'')+'</small></span>');
 const groups=d.groups.filter(x=>x.cycle===cid),turns=d.turns.filter(x=>x.cycle===cid),years=Array.from({length:c.duration_years||1},(_,i)=>i+1);
 const fields='<div class="filters plan-filter-fields">'+cycleField+select('py','Curso',years.map(y=>[y,y+'º curso']),g.year||1)+select('pg','Grupo',groups.length?groups.map(x=>[x.id,'Grupo '+x.name]):[['','Sin grupos']],g.group_id)+select('pt','Turno',turns.length?turns.map(x=>[x.id,x.name]):[['','Sin turnos']],g.turn_id)+'</div>'

 const filters=matchMedia('(max-width:991.98px)').matches
 ? '<details class="plan-filters"><summary>Filtros · '+h(g.id?scheduleGroupName(cohort):'Sin grupos')+'</summary>'+fields+'</details>':fields
 const infoIcon='<span class="student-empty-icon"><svg viewBox="0 0 24 24" width="28" height="28" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#007bc4"/><path d="M12 11v6" stroke="white" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="7.5" r="1.2" fill="white"/></svg></span>'
 if(!p){
  const preview={start:525,duration:50,pause:30,after_slot:3,pause2:0,slots:6};const spans=Array.from({length:preview.slots},(_,i)=>[start(preview,i),start(preview,i)+preview.duration]);
  const missingStructure=!groups.length||!turns.length, missingModules=cid&&!d.links.some(l=>l.cycle===cid);
  const title=!cid?'Todavía no hay ciclos formativos':missingStructure?'Este ciclo todavía no tiene un grupo y turno disponibles':missingModules?'Este ciclo todavía no tiene módulos':'No hay una combinación de curso, grupo y turno disponible';
  const action=!cid?button('＋ Crear ciclo formativo','goCreateCycle','btn-primary'):missingStructure||!missingModules?button('Configurar grupos y turnos','goCycleStructure','btn-primary','data-id="'+cid+'"'):button('Gestionar módulos','goEditCycle','btn-primary','data-id="'+cid+'"');
  const text=!cid?'Crea un ciclo formativo antes de organizar el horario.':missingStructure?'Configura al menos un grupo y un turno para poder crear su horario.':missingModules?'Asocia módulos a este ciclo para organizar el horario.':'Revisa la estructura de grupos y turnos del ciclo.';
  return head+filters+'<section class="panel timetable-panel unconfigured-plan"><div class="bar"><div><h2>Horario semanal'+(c.abbr?' · '+h(c.abbr):'')+'</h2><small>Curso '+academicYear()+' · Sin configurar</small></div></div>'+daySelect()+'<div class="grid-wrap empty-grid">'+grid([],spans,true,preview).replace(/data-move="[12]"/g,'aria-disabled="true"').replaceAll('tabindex="0" role="button"','')+'<section class="empty-plan">'+infoIcon+'<h3>'+h(title)+'</h3><p>'+text+'</p>'+action+'</section></div></section>';
 }
 if((scheduleGroup(cohort)?.plans.length||0)>1)return head+filters+'<section class="panel"><h2>Horarios anteriores duplicados</h2><p>Este grupo tiene horarios de distintas modalidades guardados en la versión anterior. Los datos se conservan; deben revisarse antes de editar un horario compartido.</p></section>';
 const events=d.lessons.filter(l=>l.plan===p.id).map(l=>({...l,...Object.fromEntries(['code','name','color'].map(k=>[k,get('modules',l.module)[k]])),begin:start(p,l.slot,l.day),end:start(p,l.slot,l.day)+p.duration,room:get('rooms',l.room).name,teacher_name:get('teachers',l.teacher||get('modules',l.module).teacher).name}))
 const modules=allowed(p)
 const complete=modules.length>0&&modules.every(m=>events.filter(e=>e.module===m.id).length===m.weekly)
 const full=events.length>=p.slots*5
 const target=modules.reduce((n,m)=>n+m.weekly,0)
 const summary='<section class="panel plan-summary"><strong>'+events.length+' / '+target+'</strong><small>sesiones semanales asignadas</small><span class="plan-status '+(events.length?'status-ok':'')+'">'+(events.length?'Sin solapamientos':'Sin sesiones')+'</span><span class="plan-status '+(complete?'status-ok':'status-pending')+'">'+(complete?'Completo':Math.max(0,target-events.length)+' sin asignar')+'</span></section>'
 const timing='<div class="timing">'+timeControl(p.start)+numberControl('plan-duration','Duración de franja',p.duration,10,180)+button('<img class="list-icon" src="/static/recess.svg" alt="">Recreos ('+recesses(p).length+')','settings','btn-light recess-button')+'</div>'
 const teachable=modules.some(m=>m.teacher||d.teacher_modules.some(t=>t.module===m.id));
 const empty='<section class="empty-plan">'+infoIcon+'<h3>'+(!modules.length?(d.links.some(l=>l.cycle===cid)?'Este curso todavía no tiene módulos':'Este ciclo todavía no tiene módulos'):!teachable?'Los módulos todavía no tienen profesor':'Este grupo todavía no tiene sesiones')+'</h3><p>'+(!modules.length?'Asocia módulos a este ciclo y curso para empezar a montar el horario.':!teachable?'Asigna un profesor a los módulos antes de añadir sesiones.':'Añade la primera sesión para empezar a montar el horario. Solo se ofrecerán las franjas y aulas libres.')+'</p>'+(!modules.length?button('Gestionar módulos','goEditCycle','btn-primary','data-id="'+cid+'"'):!teachable?button('Gestionar profesores','navigate','btn-primary','data-page="teachers"'):button('＋ Añadir primera sesión','lesson','btn-primary'))+'</section>' 
 const spans=Array.from({length:p.slots},(_,i)=>[start(p,i),start(p,i)+p.duration])
 const add='<div class="planner-resource-actions">'+button('<img class="list-icon" src="/static/rooms.svg" alt="">Aulas','roomCatalog','btn-light')+button('＋ Añadir sesión','lesson','btn-primary',full||!teachable||complete?'disabled':'')+'</div>'
 const controls='<div class="actions planner-actions">'+button(p.has_publication&&!p.published?'Publicar cambios':'Publicar horario','publish','btn-primary',(p.published&&complete)||!complete?'disabled':'')+'</div>'
 const details=modules.map(m=>{
  const n=events.filter(e=>e.module===m.id).length
  return '<span class="schedule-legend-item" style="--c:'+h(m.color)+'"><span class="legend-dot"></span><b>'+h(moduleShort(m.name,m.code)+' · '+m.code)+'</b><span>'+n+' / '+m.weekly+' ses.</span>'+(n<m.weekly?'<span class="legend-pending">· faltan '+(m.weekly-n)+'</span>':'')+'</span>'
 }).join('')
 return head+'<div class="planner-overview">'+filters+summary+'</div><div class="plan-timing">'+timing+add+'</div><section class="panel timetable-panel"><div class="bar"><div><h2>Horario semanal · '+h(g.year+'º '+c.abbr+' · '+(g.turn_name||'')+' '+(g.group_name||''))+'</h2><small>Curso '+academicYear()+' · '+(events.length?'Pulsa una sesión para editarla':'Todavía sin sesiones')+'</small>'+ (p.published&&complete?badge('Publicado'):p.has_publication?'<span class="publication-pending">Publicado · cambios pendientes</span>':badge('Borrador'))+'</div></div>'+(p.has_publication&&!p.published?'<div class="planner-info publication-info">'+infoIcon+'<span>El alumnado sigue viendo la última versión publicada. '+(complete?'El horario está completo. Publica los cambios para actualizarlo.':'Completa las sesiones y publica los cambios cuando estén listos.')+'</span></div>':'')+'<div class="break-feedback" aria-live="polite" hidden></div>'+daySelect()+'<div class="grid-wrap '+(!events.length?'empty-grid':'')+'">'+grid(events,spans,true,p)+(!events.length?empty:'')+'</div>'+'<div class="schedule-legend mt-3">'+details+'</div>'+controls+'</section><div class="planner-info">'+infoIcon+'<span>Al guardar una sesión se comprueba la disponibilidad del grupo, el profesor y el aula. El alumnado verá el horario publicado filtrado por sus módulos.</span></div>'

}
const warningGlyph='<svg width="18" height="18" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="8" fill="currentColor"/><path d="M9 4.7v5.1" stroke="white" stroke-width="1.6" stroke-linecap="round"/><circle cx="9" cy="12.5" r=".9" fill="white"/></svg>';
function moduleOverlapContent(overlaps){
 const groups=new Map();
 for(const o of overlaps){const name=moduleShort(o.name,o.code)+' ('+o.year+'º '+o.cycle_abbr+')';if(!groups.has(name))groups.set(name,[]);groups.get(name).push(o);}
 return [...groups].map(([name,items])=>{const merged=[];for(const o of items.sort((a,b)=>a.day-b.day||a.begin-b.begin)){const last=merged.at(-1);if(last&&last.day===o.day&&last.end>=o.begin)last.end=Math.max(last.end,o.end);else merged.push({day:o.day,begin:o.begin,end:o.end});}return '<span class="overlap-group"><strong>'+h(name)+'</strong>'+merged.map(o=>'<span class="overlap-line">'+days[o.day]+' · '+clock(o.begin)+' – '+clock(o.end)+'</span>').join('')+'</span>';}).join('');
}
function overlapTip(content){return '<span class="conflict-icon overlap-trigger" tabindex="0" aria-label="Coincidencia horaria">'+warningGlyph+'<span class="student-overlap-pop overlap-tooltip" popover="manual" role="tooltip"><span class="overlap-heading">'+warningGlyph+'<strong>Coincidencia horaria</strong></span>'+content+'</span></span>'}
// Enrolled modules the student has not added to the personal timetable yet.
function pendingModules(modules,mine){
 const missing=modules.filter(m=>!m.selected);if(!missing.length)return '';
 const one=missing.length===1;
 return '<div class="pending-modules" role="status">'+warningGlyph+'<div><strong>Tienes '+missing.length+(one?' módulo pendiente':' módulos pendientes')+' de seleccionar para tu horario</strong><span>'+h(missing.map(m=>moduleShort(m.name,m.code)+' · '+m.name).join(', '))+'. '+(one?'No aparecerá':'No aparecerán')+' en tu horario hasta que '+(one?'lo selecciones':'los selecciones')+'.</span></div>'+(mine?'':button('Seleccionar módulos','mine','btn-primary compact'))+'</div>'
}
const enrolKey=e=>e.module+'-'+e.cohort;
function conflictButton(day,begin,end,events=data().lessons){
 const related=events.filter(e=>e.day===day&&e.begin<end&&begin<e.end);
 const points=[...new Set([begin,end,...related.flatMap(e=>[Math.max(begin,e.begin),Math.min(end,e.end)])])].sort((a,b)=>a-b);
 const rows=[];for(let i=0;i<points.length-1;i++){const a=points[i],b=points[i+1],entries=related.filter(e=>e.begin<b&&a<e.end);if(entries.length<2)continue;const key=entries.map(e=>enrolKey(e)+'-'+e.room).sort().join('|');const last=rows.at(-1);if(last&&last.key===key&&last.end===a)last.end=b;else rows.push({begin:a,end:b,entries,key})}
 return overlapTip(rows.map(r=>'<span class="overlap-period">'+days[day]+' '+clock(r.begin)+' – '+clock(r.end)+'</span>'+r.entries.map(e=>'<span class="overlap-line">'+h(moduleShort(e.name,e.code)+' · '+e.year+'º '+e.cycle_abbr+' · '+e.room)+'</span>').join('')).join(''));
}
function mergedPersonal(events){
 const result=[];for(const e of [...events].sort((a,b)=>a.day-b.day||a.module-b.module||a.cohort-b.cohort||a.begin-b.begin)){const prev=result.at(-1);if(prev&&prev.day===e.day&&enrolKey(prev)===enrolKey(e)&&prev.end===e.begin&&prev.teacher===e.teacher&&prev.teacher_name===e.teacher_name){prev.end=e.end;prev.ids.push(e.id);if(!prev.rooms.includes(e.room))prev.rooms.push(e.room)}else result.push({...e,ids:[e.id],rooms:[e.room]})}return result;
}
const personalColorAttrs=e=>'role="button" tabindex="0" data-action="moduleColor" data-session-color="true" data-id="'+e.module+'" data-cohort="'+e.cohort+'" aria-label="Cambiar color de '+h(moduleShort(e.name,e.code))+'" aria-haspopup="dialog" aria-expanded="false"';
function personalGrid(events,spans){
 const mobile=matchMedia('(max-width:991.98px)').matches,visible=mobile?[dayIndex]:[0,1,2,3,4],offset=mobile?1:2;
 let body=mobile?'':'<div></div>'+days.map(d=>'<strong class="day">'+d+'</strong>').join('');
 const timeline=data().timeline;
 spans.forEach(([a,b],i)=>{const row=i+offset;body+='<div class="time" style="grid-row:'+row+';grid-column:1"><b>'+clock(a)+'</b><br>'+clock(b)+'</div>';for(const [col,day] of visible.entries()){if(!timeline[i]?.recess_days?.includes(day)&&!timeline[i]?.recess)body+='<div class="cell personal-empty-cell" style="grid-row:'+row+';grid-column:'+(col+2)+'"></div>';}});
 for(const [col,day] of visible.entries()){
  for(let i=0;i<spans.length;i++){if(!timeline[i]?.recess&&!timeline[i]?.recess_days?.includes(day))continue;let last=i;while(last+1<spans.length&&spans[last][1]===spans[last+1][0]&&(timeline[last+1]?.recess||timeline[last+1]?.recess_days?.includes(day)))last++;
   body+='<div class="break personal-day-break" style="grid-row:'+(i+offset)+' / span '+(last-i+1)+';grid-column:'+(col+2)+'">Recreo · '+clock(spans[i][0])+' – '+clock(spans[last][1])+'</div>';i=last;}
 }
 const merged=mergedPersonal(events);
 for(const [col,day] of visible.entries()){
  const blocks=merged.filter(e=>e.day===day).sort((a,b)=>a.begin-b.begin||b.end-a.end||a.module-b.module);const clusters=[];
  for(const e of blocks){const prev=clusters.at(-1);if(prev&&e.begin<prev.end){prev.events.push(e);prev.end=Math.max(prev.end,e.end)}else clusters.push({end:e.end,events:[e]})}
  for(const c of clusters){const ends=[];for(const e of c.events){let lane=ends.findIndex(t=>t<=e.begin);if(lane<0)lane=ends.length;ends[lane]=e.end;e.lane=lane}const n=ends.length;
   for(const e of c.events){const first=spans.findIndex(([a,b])=>e.begin<b&&a<e.end),last=spans.findLastIndex(([a,b])=>e.begin<b&&a<e.end);if(first<0||last<first)continue;const overlap=c.events.some(o=>o!==e&&o.begin<e.end&&e.begin<o.end);const warn=overlap&&e.lane>0;body+='<div class="personal-event-slot'+(n>1?' personal-collision':'')+(n>2?' dense-collision':'')+'" style="grid-row:'+(first+offset)+' / span '+(last-first+1)+';grid-column:'+(col+2)+';--lane:'+e.lane+';--lanes:'+n+'"><div class="event personal-color-event" '+personalColorAttrs(e)+' style="--c:'+h(e.color)+'">'+eventLabel(e,e.ids.length,e.rooms,n>1)+(warn?conflictButton(day,e.begin,e.end):'')+'</div></div>'}
  }
 }
 return '<div class="week personal-week">'+body+'</div>';
}
function mobileWeek(events,timeline){
 const merged=mergedPersonal(events);
 return days.map((day,index)=>{const blocks=merged.filter(e=>e.day===index).sort((a,b)=>a.begin-b.begin||a.end-b.end);return '<section class="agenda-day"><h3>'+day+'</h3>'+(blocks.map(e=>{const clash=blocks.some(o=>o!==e&&o.begin<e.end&&e.begin<o.end);return '<div class="agenda-block personal-color-event" '+personalColorAttrs(e)+' style="--c:'+h(e.color)+'"><small>'+clock(e.begin)+' – '+clock(e.end)+'</small>'+(clash?conflictButton(index,e.begin,e.end):'')+'<div>'+eventLabel(e,e.ids.length,e.rooms)+'</div></div>'}).join('')||'<p>Sin clases.</p>')+timeline.filter(t=>t.recess||t.recess_days?.includes(index)).map(t=>'<p class="agenda-recess">Recreo · '+clock(t.begin)+' – '+clock(t.end)+'</p>').join('')+'</section>'}).join('');
}
function academicYear(){const now=new Date(),y=now.getFullYear()-(now.getMonth()<8?1:0);return y+'/'+String(y+1).slice(-2)}
function publishedTime(events){const mins=events.reduce((sum,e)=>sum+e.end-e.begin,0),hours=Math.floor(mins/60),rest=mins%60;return (hours?hours+' h':'')+(hours&&rest?' ':'')+(rest||!hours?rest+' min':'')}
export function studentPage(){
 const d=data(),mine=ctx.page==='mine',chosen=d.modules.filter(m=>m.selected),events=d.lessons
 const head='<span class="eyebrow">'+(mine?'Matrícula':'Horario personal')+'</span><div class="bar"><div><h1>'+(mine?'Mis módulos':'Mi horario')+' '+help(mine?'Mis módulos':'Mi horario')+'</h1><p>'+(mine?'Marca los módulos en los que estás matriculado. Tu horario se genera solo con ellos.':'Tu horario semanal con los módulos en los que estás matriculado.')+'</p></div><div class="actions">'+(mine?'':button('Cambiar módulos','mine')+(events.length?' <a class="btn btn-primary" data-action="exportPDF" href="/api/pdf">Exportar a PDF</a>':' <button class="btn btn-primary" disabled>Exportar a PDF</button>')+'<span class="export-help">'+help('Exportar a PDF')+'</span>')+'</div></div>'
 const profile=d.profile
 const memberships=profile.memberships?.length?profile.memberships:[profile];
 const multiple=memberships.length>1,distinct=values=>[...new Set(values)].join(' / ');
 const identity='<div class="panel profile student-identity"><div class="student-identity-name"><span class="avatar">'+h(profile.name[0]+profile.surname[0])+'</span><div><strong>'+h(profile.name+' '+profile.surname)+'</strong><small>'+h(profile.email)+'</small></div></div><div class="student-identity-dni"><small>DNI</small><b>••••'+h(profile.dni.slice(4))+'</b></div><div class="student-identity-cycles"><small>'+(multiple?'Matrículas':'Ciclo formativo')+'</small>'+(multiple?'<b title="'+h(memberships.map(g=>g.cycle).join(' / '))+'">'+h(memberships.map(g=>g.year+'º '+g.abbr).join(' + '))+'</b>':'<b>'+h(profile.abbr+' · '+profile.cycle)+'</b><small class="student-profile-code">'+h(profile.code+(profile.category?' · '+profile.category:''))+'</small>')+'</div><div class="student-identity-course"><small>Curso</small><b>'+h(distinct(memberships.map(g=>g.year+'º curso')))+'</b></div><div class="student-identity-group"><small>Grupo</small><b>'+h(distinct(memberships.map(g=>shiftName(g.group_name))))+'</b></div><div class="student-identity-year"><small>Año académico</small><b>'+academicYear()+'</b></div></div>';


 if(mine){
 const card=m=>{const short=moduleShort(m.name,m.code),pending=m.pending;return '<article class="record modulecard student-module '+(m.selected?'selected':'')+'" style="--c:'+h(m.color)+'"><label class="modulepick"><input class="form-check-input" type="checkbox" data-module="'+m.id+'" data-cohort="'+m.cohort+'" '+(m.selected?'checked':'')+'><span class="student-module-copy"><span class="chip">'+h(short)+'</span>'+(pending?'<span class="pending-chip">Pendiente</span>':'')+'<strong>'+h(m.name)+' <small>· '+h(m.code)+'</small></strong><span class="module-meta">'+m.weekly+' sesiones semanales'+(m.rooms?.length?' · '+h(m.rooms.join(' / ')):'')+'</span></span></label><div class="student-module-actions">'+(m.overlaps?.length?overlapTip(moduleOverlapContent(m.overlaps)):'')+button('<span class="dot" style="--c:'+h(m.color)+'"></span>','moduleColor','module-color-button','data-id="'+m.id+'" data-cohort="'+m.cohort+'" aria-label="Color de '+h(short)+'" aria-haspopup="dialog" aria-expanded="false"')+help('Color')+'</div></article>'}

 const groups=new Map()
 for(const m of d.modules){
  const title=m.pending?m.year+'º '+m.cycle_abbr+' · Solo módulos pendientes':'Módulos de '+m.year+'º curso · '+m.cycle_abbr
  if(!groups.has(title))groups.set(title,[])
  groups.get(title).push(m)
 }
 const cards=Array.from(groups,([title,modules])=>'<section class="module-group"><h3>'+h(title)+'</h3><div class="cards">'+modules.map(card).join('')+'</div></section>').join('')
 const summary='<section class="panel bar student-summary mt-3"><strong>'+chosen.length+' de '+d.modules.length+' seleccionados · '+chosen.reduce((n,m)=>n+m.weekly,0)+' sesiones semanales</strong>'+'<div class="student-cta">'+button('Ver mi horario','week','btn-primary',chosen.length?'':'disabled')+help('Ver mi horario')+'</div></section>'
 return head+identity+'<div class="page-feedback" role="status" hidden></div><section class="panel enrollment-list"><div class="bar"><h2>Módulos matriculados '+help('Seleccionar módulos')+'</h2><div class="student-selection-toolbar"><div class="student-selection-actions">'+button('Seleccionar todos','selectAll','soft')+button('Deseleccionar todos','clearAll')+'</div>'+button('<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 1 2.6 6.4M3 12V5m0 7h7"/></svg> Restablecer colores','resetColors','student-reset-colors')+help('Restablecer colores')+'</div></div>'+cards+(!d.modules.length?'<p class="empty">Todavía no tienes módulos matriculados.</p>':'')+(events.some(e=>e.conflict)?'<div class="msg warn mt-3">Hay sesiones coincidentes en los módulos seleccionados. '+help('Coincidencia horaria')+'</div>':'')+'</section>'+pendingModules(d.modules,true)+summary
 }
 const spans=d.timeline.map(t=>[t.begin,t.end])
 const empty='<section class="empty-plan student-empty"><span class="student-empty-icon"><img src="/static/plans.svg" alt=""></span><h3>'+(chosen.length?'Todavía no hay un horario publicado':'Todavía no has elegido tus módulos')+'</h3><p>'+(chosen.length?'Tu horario aparecerá aquí cuando el centro lo publique.':'Marca los módulos en los que estás matriculado y aquí aparecerá tu horario con días, horas y aulas.')+'</p>'+(chosen.length?'':button('Elegir mis módulos','mine','btn-primary'))+'</section>'
 const mobile=matchMedia('(max-width:991.98px)').matches
 return head+identity+'<div class="page-feedback" role="status" hidden></div>'+(chosen.length?pendingModules(d.modules,false):'')+'<section class="panel"><h2>Mi horario semanal'+(multiple?' · '+h(memberships.map(g=>g.year+'º '+g.abbr).join(' + ')):'')+'</h2><p>Curso '+academicYear()+' · '+(chosen.length?chosen.length+(chosen.length===1?' módulo':' módulos'):'Ningún módulo seleccionado')+'</p><div class="grid-wrap '+(!events.length?'empty-grid student-empty-grid':'')+'">'+(events.length&&mobile?mobileWeek(events,d.timeline):grid(events,spans,false))+(!events.length?empty:'')+'</div>'+(events.length?'<div class="legend">'+chosen.map(m=>button('<span class="dot" style="--c:'+h(m.color)+'"></span>'+h(moduleShort(m.name,m.code)+' · '+m.code+' · '+events.filter(e=>e.module===m.id&&e.cohort===m.cohort).length+' ses.'+' · '+publishedTime(events.filter(e=>e.module===m.id&&e.cohort===m.cohort))+(m.rooms?.length?' · '+m.rooms.join(' / '):'')),'moduleColor','btn-light compact','data-id="'+m.id+'" data-cohort="'+m.cohort+'" aria-label="Cambiar color de '+h(m.name)+'"')).join('')+'</div>':'')+'</section>'+(!events.length?'<div class="planner-info"><span class="student-empty-icon"><img src="/static/plans.svg" alt=""></span><span>'+(chosen.length?'Podrás exportar tu horario a PDF cuando el centro publique sesiones de tus módulos.':'Podrás exportar tu horario a PDF cuando selecciones módulos con sesiones publicadas.')+'</span></div>':'')

}
async function preferences(rows,render){
 const cta=$('.student-summary [data-action=week]');if(cta)cta.disabled=true
 try{await api('preferences',{modules:rows});render()}
 finally{if(cta?.isConnected)cta.disabled=!data().modules.some(m=>m.selected)}
}
export async function planChange(el,render){
 if(el.closest('.session-form')&&['module','teacher','day','slot','slots'].includes(el.name)){const form=el.form,l=data().lessons.find(x=>x.id===Number(form.dataset.lessonId))||{};refreshSessionOptions(form,current(),l,sessionSlots(form),form.elements.room.value);return}
 if(['plan-start','plan-duration','plan-pause','plan-pause2'].includes(el.name)){
 const p=current()
 if(!el.value||!el.checkValidity()){render();error(el.name==='plan-start'?'Introduce una hora de inicio válida, entre 00:00 y 23:59.':'La duración de la franja debe estar entre '+el.min+' y '+el.max+' minutos.');return}
 const key={'plan-start':'start','plan-duration':'duration','plan-pause':'pause','plan-pause2':'pause2'}[el.name]
 const parts=el.value.split(':').map(Number)
 const value=key==='start'?parts[0]*60+parts[1]:parts[0]
 if(value===p[key])return
 const values={...p,[key]:value}
 await api('settings',values);close();render();inlineFeedback('Franjas actualizadas.')
 return
 }
 if(el.name==='viewday'){dayIndex=Number(el.value);render();return}
 if(['pc','py','pg','pt'].includes(el.name)){
  const cid=Number($('#f-pc').value),y=Number($('#f-py').value),gid=Number($('#f-pg').value),tid=Number($('#f-pt').value);selectedCycle=cid;
  const rows=data().cohorts.filter(g=>g.cycle===cid);
  cohort=(el.name==='pc'?(rows.find(g=>g.year===y)||rows[0]):rows.find(g=>g.year===y&&g.group_id===gid&&g.turn_id===tid)||rows.find(g=>g.year===y)||rows[0])?.id||null;
  render();return
 }

 if(el.dataset.module||el.dataset.color){const id=Number(el.dataset.module||el.dataset.color),m=data().modules.find(m=>m.id===id&&m.cohort===Number(el.dataset.cohort));if(!m)return;await preferences([{id,cohort:m.cohort,selected:el.dataset.module?el.checked:!!m.selected,color:el.dataset.color?el.value:m.color}],render)}
}
export async function plannerClick(action,el,render){
 const p=currentSafe()
 if(action==='recessSelected'){if(p){if(el.dataset.global)editRecessAll(p,Number(el.dataset.move),render);else recessMenu(p,el)}return}
 if(action==='editRecessDay'){dismissLessonMenu();if(p)editRecessDay(p,Number(el.dataset.break??el.dataset.move),Number(el.dataset.day),render);return}
 if(action==='deleteRecessDay'){dismissLessonMenu();const key=Number(el.dataset.break),day=Number(el.dataset.day);confirmBox('Eliminar recreo','Se eliminará únicamente el recreo del '+days[day].toLowerCase()+'. El horario pasará a borrador.',async()=>{await saveRecessDay(p,key,day,{delete:true});close();render();inlineFeedback('Recreo eliminado de '+days[day].toLowerCase()+'.')},'Eliminar');return}
 if(action==='moduleColor'){
  const m=data().modules.find(m=>m.id===Number(el.dataset.id)&&m.cohort===Number(el.dataset.cohort)),short=o=>({...o,short:moduleShort(o.name,o.code)});if(!m)return;
  studentColorPicker(el,short(m),data().modules.filter(o=>(o.id!==m.id||o.cohort!==m.cohort)).map(short),async value=>{if(value!==m.color.toUpperCase())await preferences([{id:m.id,cohort:m.cohort,selected:!!m.selected,color:value===m.base_color.toUpperCase()?null:value}],render)},{side:el.dataset.sessionColor==='true'});return
 }
 if(action==='lessonColor'){
  const m=get('modules',el.dataset.id);if(!m.id||!p)return;
  const short=o=>({...o,short:moduleShort(o.name,o.code)}),anchor=$('#lesson-menu')||el;
  studentColorPicker(el,short({...m,base_color:m.color}),allowed(p).filter(o=>o.id!==m.id).map(short),async value=>{if(value!==m.color.toUpperCase()){await api('moduleColor',{id:m.id,color:value});dismissLessonMenu();render();inlineFeedback('Color del módulo actualizado.')}},{admin:true,anchor,side:true});return
 }
 if(action==='baseColor'){
  const elColor=$('#f-color')
  elColor.value=get('modules',el.dataset.id).base_color
  colorEvent(elColor)
  elColor.dispatchEvent(new Event('input',{bubbles:true}))
  return
 }
 if(action==='exportPDF'){
  const profile=data().profile
  modal('Exportar horario a PDF','<p>Descarga tu horario semanal en PDF.</p><p>Formato A4 horizontal.</p>'+input('filename','Nombre del archivo','horario_'+profile.year+profile.abbr+'.pdf','text','maxlength="100"'),async f=>{
   const name=f.elements.filename.value.trim()
   if(!name||/[\\/<>:"|?*]/.test(name))throw Error('Introduce un nombre de archivo válido.')
   const finish=beginLoading('pdf');
   let response,blob;try{response=await fetch('/api/pdf')
   if(!response.ok){const result=await response.json();throw Error(result.error||'No se pudo generar el PDF.')}
   blob=await response.blob()}finally{finish()}
   const url=URL.createObjectURL(blob)
   const link=document.createElement('a')
   link.href=url;link.download=/\.pdf$/i.test(name)?name:name+'.pdf'
   document.body.append(link);link.click();link.remove()
   setTimeout(()=>URL.revokeObjectURL(url),60000)
   close();resultBox('Horario exportado','Se ha descargado «'+link.download+'» en tu dispositivo.','schedule')
  },'Descargar PDF')
  return
 }
 if(['selectAll','clearAll','resetColors'].includes(action)){await preferences(data().modules.map(m=>({id:m.id,cohort:m.cohort,selected:action==='resetColors'?!!m.selected:action==='selectAll',color:action==='resetColors'?null:m.color})),render);return}
 if(action==='settings'){if(p)settings(p,render);return}
 if(action==='publish'){confirmBox('Publicar horario','El horario estará disponible para el alumnado matriculado.',async()=>{await api('publish',{plan:p.id});close();render();resultBox('Horario publicado','El horario de '+scheduleGroupName(p.cohort)+' ya está disponible para el alumnado.','schedule')},'Publicar');return}
 if(action==='roomCatalog'){modal('Gestión de aulas',roomManagerMarkup());const form=$('#dialog form');form.querySelector('.room-manager').hidden=false;renderRoomList(form);return}
 if(action==='manageRooms'){const form=$('#dialog form'),list=form.querySelector('.room-manager');list.hidden=!list.hidden;if(!list.hidden)renderRoomList(form);return}
 if(action==='newRoom'||action==='editRoom'||action==='deleteRoom'){roomEditor($('#dialog form'),action==='newRoom'?null:Number(el.dataset.id),action==='deleteRoom');return}
 if(action==='cancelRoom'){const panel=$('.room-create-panel');panel.hidden=true;$('#new-room-name').value='';panel.querySelector('.room-error').textContent='';return}
 if(action==='addRoom'){
  const form=$('#dialog form'),field=$('#new-room-name'),panel=$('.room-create-panel'),note=panel.querySelector('.room-error'),name=field.value.trim(),id=Number(panel.dataset.roomId),remove=panel.dataset.remove==='1';if(!remove&&!name){note.textContent='Introduce el nombre del aula.';field.focus();return}
  el.disabled=true;try{const old=Number(form.elements.room?.value);const result=await api(id?'manageRoom':'addRoom',id?{id,name,delete:remove}:{name});if(form.elements.room)refreshSessionOptions(form,p,data().lessons.find(x=>x.id===Number(form.dataset.lessonId))||{},sessionSlots(form),remove?(old===id?'':old):id?old:result.room_id);else render();renderRoomList(form);panel.hidden=true;field.value='';note.textContent='';form.elements.room?.focus({preventScroll:true})}catch(err){note.textContent=err.message;if(!remove)field.focus()}finally{el.disabled=false}return
 }
 if(action==='lesson'){
 dismissLessonMenu();const l=data().lessons.find(x=>x.id===Number(el.dataset.id))||{}
 const selectedDay=l.day??el.dataset.day??'',selectedSlot=l.slot??el.dataset.slot??''
 const slots=!l.id?'<div class="field session-slot-multi"><span class="help-label"><label id="slot-multi-label">Franjas horarias</label>'+help('Franjas horarias')+'</span><details class="association-details slot-details"><summary aria-labelledby="slot-multi-label slot-multi-caption"><span id="slot-multi-caption">Selecciona una o varias franjas</span><span class="association-indicators" aria-hidden="true"><span class="association-tick"><svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9l3.2 3.2L14 5.5"/></svg></span><span class="association-arrow"></span></span></summary><div class="association-options session-slot-options"></div></details><small class="field-message" hidden></small></div>':select('slot','Franja horaria',[['','Selecciona una franja']],selectedSlot)
 const body='<div class="session-form"><div class="session-intro"><p>'+h(sessionContext(p))+'</p><p>'+(l.id?'Al guardar se vuelve a comprobar que la franja y el aula estén libres.':'Solo aparecen los módulos de este curso y las franjas libres.')+'</p></div>'+select('module','Módulo',sessionModules(p,l),l.module)+select('teacher','Profesor',[['','Selecciona un profesor']],l.teacher)+ '<div class="session-pair">'+select('day','Día',[['','Selecciona un día'],...days.map((d,i)=>[i,d])],selectedDay)+slots+'</div>'+select('room','Aula',[['','Selecciona un aula'],...data().rooms.map(r=>[r.id,r.name])],l.room)+roomManagerMarkup()+'<div id="warning"></div></div>'
 modal(l.id?'Editar sesión':'Añadir sesión',body,async f=>{
 const v={...formData(f),cohort:p.cohort,slots:sessionSlots(f),plan:p.id,id:l.id,accept:!!$('#accept')?.checked}
 let res;try{res=await api('lesson',v)}catch(err){if(/aula|franja|profesor|otra sesión/i.test(err.message))$('#warning').innerHTML=button('Ver alternativas disponibles','suggest','soft compact','data-id="'+(l.id||'')+'"')+'<div id="suggestions" class="lesson-suggestions"></div>';throw err}
 if(res.warning){$('#warning').innerHTML='<label class="msg warn accept-warning mt-3"><input type="checkbox" class="form-check-input" id="accept"><span>'+h(res.warning)+' Guardar de todos modos.</span></label>';return}
 close();render();inlineFeedback(v.id?'Cambios guardados correctamente':'Sesión añadida correctamente')
 },l.id?'Guardar cambios':'Añadir sesión',false)
 const form=$('#dialog form');form.dataset.lessonId=l.id||''
 refreshSessionOptions(form,p,l,selectedSlot===''?[]:[Number(selectedSlot)],l.room)
 // The form's initial dynamic options must be present before taking the snapshot.
 const original=JSON.stringify(sessionValues(form));const save=ctx.modal
 if(l.id)ctx.modal=async f=>{if(JSON.stringify(sessionValues(f))===original){close();return}return save(f)}
 return
 }
 if(action==='lessonSelected'){
 const l=data().lessons.find(x=>x.id===Number(el.dataset.id));if(!l)return
 dismissLessonMenu();el.classList.add('session-selected');el.setAttribute('aria-expanded','true')
 const grouped=(el.dataset.ids||String(l.id)).split(',').map(id=>data().lessons.find(x=>x.id===Number(id))).filter(Boolean);const pop=document.createElement('section');pop.id='lesson-menu';pop.className='lesson-menu';pop.setAttribute('aria-label','Acciones de sesión');pop.innerHTML='<header><b>'+h(days[l.day]+' · '+clock(start(p,l.slot,l.day))+' – '+clock(start(p,grouped.at(-1).slot,l.day)+p.duration))+'</b><small>'+h(get('modules',l.module).name+' · '+[...new Set(grouped.map(e=>get('rooms',e.room).name))].join(' / ')+' · '+get('teachers',l.teacher||get('modules',l.module).teacher).name)+'</small></header>'+grouped.map(e=>(grouped.length>1?'<small class="lesson-menu-time">'+clock(start(p,e.slot,e.day))+' – '+clock(start(p,e.slot,e.day)+p.duration)+' · '+h(get('rooms',e.room).name)+'</small>':'')+button('<img alt="" src="/static/edit.svg">Editar sesión','lesson','lesson-edit','data-id="'+e.id+'"')+button('<img alt="" src="/static/delete.svg">Eliminar sesión','removeLesson','lesson-remove','data-id="'+e.id+'"')).join('')+button('<span class="lesson-color-dot" style="--c:'+h(get('modules',l.module).color)+'"></span>Cambiar color','lessonColor','lesson-color','data-id="'+l.module+'" aria-haspopup="dialog" aria-expanded="false"');document.body.append(pop);positionLessonMenu();return
 }
 if(action==='suggest'){
 const f=$('#dialog form'),v=formData(f)
 if(!v.module||!v.teacher||v.day===''){error('Selecciona el módulo, el profesor y el día para buscar alternativas.');return}
 const res=await api('suggest',{...v,cohort:p.cohort,plan:p.id,id:Number(el.dataset.id)||null})
 $('#suggestions').innerHTML=res.options.map(o=>button(h(days[o.day]+' '+clock(start(p,o.slot,o.day))+' · '+get('rooms',o.room).name),'useSuggestion','soft compact','data-day="'+o.day+'" data-slot="'+o.slot+'" data-room="'+o.room+'"')).join('')||'<p>No hay alternativas disponibles.</p>';return
 }
 if(action==='useSuggestion'){const form=$('#dialog form'),l=data().lessons.find(x=>x.id===Number(form.dataset.lessonId))||{};$('#f-day').value=el.dataset.day;refreshSessionOptions(form,p,l,[Number(el.dataset.slot)],Number(el.dataset.room));form.querySelector('.feedback').innerHTML='';$('#warning').innerHTML='';syncDialog();return}
 if(action==='removeLesson'){dismissLessonMenu();confirmBox('Eliminar sesión','El horario pasará a borrador.',async()=>{await api('removeLesson',{plan:p.id,id:Number(el.dataset.id)});close();render();inlineFeedback('Sesión eliminada correctamente')},'Eliminar')}
}
function currentSafe(){return data().plans?current():null}
function settings(p,render){
 const v=p||{start:525,duration:50,pause:30,after_slot:3,slots:6,pause2:0,after_slot2:5};
 let draft=recesses(v).map(b=>({...b,days:{...overrides(v,b.key)},positions:{...positions(v,b.key)},open:false}));
 const row=(b,i)=>'<section class="recess-item"><div class="recess-item-main"><div><strong>Recreo '+(i+1)+'</strong><small>Duración general</small></div><div class="numeric-control recess-duration"><input type="number" class="form-control" name="recess-'+b.key+'" aria-label="Duración del recreo '+(i+1)+'" min="5" max="60" required value="'+b.duration+'"><span>min</span>'+spinner('recess-'+b.key)+'</div><button class="btn danger recess-delete" type="button" data-action="removeRecess" data-break="'+b.key+'" aria-label="Eliminar recreo '+(i+1)+'"><img src="/static/delete.svg" alt=""></button></div><button type="button" class="recess-personalize" data-action="personalizeRecess" data-break="'+b.key+'" aria-expanded="'+b.open+'">Personalizar por día <span class="association-arrow"></span></button><div class="recess-day-panel" '+(b.open?'':'hidden')+'><div class="recess-day-grid">'+['Lun','Mar','Mié','Jue','Vie'].map((day,j)=>'<label>'+day+'<span class="numeric-control recess-duration day-duration"><input type="number" min="5" max="60" required name="recess-'+b.key+'-day-'+j+'" data-break="'+b.key+'" data-recess-day="'+j+'" aria-label="Recreo '+(i+1)+', '+days[j]+'" class="form-control '+(Object.hasOwn(b.days,j)?'custom-duration':'')+'" value="'+(b.days[j]??b.duration)+'" '+(b.positions[j]===null?'disabled':'')+'>'+spinner('recess-'+b.key+'-day-'+j)+'</span>'+(b.positions[j]===null?'<button type="button" class="recess-restore" data-action="restoreRecessDay" data-break="'+b.key+'" data-day="'+j+'">Activar</button>':'')+'</label>').join('')+'</div><small>Los días en gris heredan la duración general; los azules conservan su valor.</small><button type="button" class="recess-reset" data-action="resetRecessDays" data-break="'+b.key+'">Restablecer duración general</button></div></section>';
 const body='<p class="recess-intro">Añade los recreos que necesites y ajusta su duración en minutos.</p><div class="recess-heading"><strong id="recess-count">Recreos configurados ('+draft.length+')</strong>'+button('＋ Añadir recreo','addRecess','btn-outline-primary compact','id="add-recess"')+'</div><div class="recess-table-wrap recess-table" id="recess-rows"></div><small class="recess-note">Duración mínima: 5 minutos. Máxima: 60 minutos.</small>';
 function capture(){for(const b of draft){const el=$('[name="recess-'+b.key+'"]');if(el)b.duration=Number(el.value);}}
 function draw(){const rows=$('#recess-rows');if(!rows)return;rows.innerHTML=draft.map(row).join('')||'<p class="recess-empty">No hay recreos configurados.</p>';$('#recess-count').textContent='Recreos configurados ('+draft.length+')';$('#add-recess').disabled=!possiblePositions(v).some(i=>!draft.some(b=>b.pos===i));syncDialog();}
 const snapshot=list=>JSON.stringify(list.map(b=>[b.key,b.pos,b.duration,Object.entries(b.days).sort(),Object.entries(b.positions).sort()]).sort((a,b)=>a[0]-b[0]));
 const initial=snapshot(records(v));
 modal('Configurar recreos',body,async f=>{capture();if(v.id&&initial===snapshot(draft)){close();return}await api('settings',packRecesses({...v,cohort:v.cohort||cohort},draft));close();render();inlineFeedback('Recreos actualizados.')},'Guardar cambios',false);
 const dialog=$('#dialog');dialog.classList.add('recess-dialog');const form=dialog.querySelector('form');
 function updateDuration(e){const input=e.target;if(input.matches('[data-recess-day]')){const b=draft.find(b=>b.key===Number(input.dataset.break));if(!b)return;b.days[input.dataset.recessDay]=Number(input.value);input.classList.add('custom-duration');}else if(/^recess-\d+$/.test(input.name)){const b=draft.find(b=>b.key===Number(input.name.split('-')[1]));if(!b)return;b.duration=Number(input.value);for(const el of $$('[data-break="'+b.key+'"][data-recess-day]',form)){if(!Object.hasOwn(b.days,el.dataset.recessDay))el.value=input.value;}}syncDialog();}
 form.addEventListener('input',updateDuration);form.addEventListener('change',updateDuration);
 form.addEventListener('click',e=>{const btn=e.target.closest('[data-action=addRecess],[data-action=removeRecess],[data-action=personalizeRecess],[data-action=resetRecessDays],[data-action=restoreRecessDay]');if(!btn)return;e.stopPropagation();capture();const b=draft.find(b=>b.key===Number(btn.dataset.break));if(btn.dataset.action==='personalizeRecess'&&b)b.open=!b.open;else if(btn.dataset.action==='resetRecessDays'&&b)b.days={};else if(btn.dataset.action==='restoreRecessDay'&&b){const day=Number(btn.dataset.day),used=draft.filter(o=>o!==b&&o.positions[day]!==null).map(o=>o.positions[day]??o.pos),pos=possiblePositions(v).find(i=>!used.includes(i));if(pos===undefined){error('No hay otra posición disponible.');return}b.positions[day]=used.includes(b.pos)?pos:b.pos;}else if(btn.dataset.action==='removeRecess')draft=draft.filter(b=>b.key!==Number(btn.dataset.break));else{const key=Math.max(0,...draft.map(b=>b.key))+1,used=new Set(draft.map(b=>b.pos)),candidates=possiblePositions(v).filter(i=>!used.has(i));if(!candidates.length){error('No hay otra posición disponible para un recreo.');return}const preferred=key===1?Math.min(3,v.slots-1):Math.min(5,v.slots-1);const pos=candidates.sort((a,b)=>Math.abs(a-preferred)-Math.abs(b-preferred))[0];const dayPositions={};for(let day=0;day<5;day++){const taken=draft.filter(o=>o.positions[day]!==null).map(o=>o.positions[day]??o.pos);if(taken.includes(pos)){const alt=possiblePositions(v).find(i=>!taken.includes(i));dayPositions[day]=alt??null;}}draft.push({key,pos,duration:15,days:{},positions:dayPositions,open:false});draft.sort((a,b)=>a.pos-b.pos);}draw();});draw();
}

function recessMenu(p,el){
 const key=Number(el.dataset.move),day=Number(el.dataset.day),rest=recesses(p,day).find(b=>b.key===key);if(!rest)return;
 const wasOpen=el.classList.contains('session-selected');dismissLessonMenu();if(wasOpen)return;
 const a=breakStart(p,rest,day);el.classList.add('session-selected');el.setAttribute('aria-expanded','true');
 const pop=document.createElement('section');pop.id='lesson-menu';pop.className='lesson-menu recess-menu';pop.setAttribute('aria-label','Acciones de recreo');const attrs='data-break="'+key+'" data-day="'+day+'"';
 pop.innerHTML='<header><b>'+h(days[day]+' · '+clock(a)+' – '+clock(a+rest.duration))+'</b><small>Recreo '+recessNumber(p,key)+' · '+rest.duration+' min</small></header>'+button('<img alt="" src="/static/edit.svg">Editar recreo','editRecessDay','lesson-edit',attrs)+button('<img alt="" src="/static/delete.svg">Eliminar recreo','deleteRecessDay','lesson-remove',attrs);document.body.append(pop);positionLessonMenu();
}
function editRecessDay(p,key,day,render){
 const rest=recesses(p,day).find(b=>b.key===key);if(!rest)return;
 const available=dayChoices(p,key,day);
 const body='<p class="recess-intro">'+days[day]+' · Recreo '+recessNumber(p,key)+'. Los cambios solo afectan a este día.</p>'+select('recess-position','Hora de inicio',available.map(c=>[c.pos,clock(c.time)]),rest.pos)+'<div class="field">'+helpLabel('Duración del recreo','recess-day-duration')+'<div class="numeric-control recess-duration"><input id="recess-day-duration" name="recess-edit-duration" type="number" min="5" max="60" required class="form-control" value="'+rest.duration+'"><span>min</span>'+spinner('recess-edit-duration')+'</div></div>';
 modal('Editar recreo',body,async f=>{const duration=Number(f.elements['recess-edit-duration'].value),pos=Number(f.elements['recess-position'].value);await saveRecessDay(p,key,day,{duration,after_slot:pos});close();render();inlineFeedback('Recreo del '+days[day].toLowerCase()+' actualizado.')},'Guardar cambios',false);
 $('#dialog').classList.add('recess-dialog');syncDialog();
}
async function saveRecessDay(p,key,day,values){
 if(p.id)return api(values.delete||Object.hasOwn(values,'duration')?'editBreakDay':'moveBreak',{plan:p.id,break:key,day,...values});
 const list=records(p).map(b=>({...b,days:{...b.days},positions:{...b.positions}})),b=list.find(b=>b.key===key);b.positions[day]=values.delete?null:values.after_slot;if(values.delete)delete b.days[day];else if(Object.hasOwn(values,'duration'))b.days[day]=values.duration;
 return api('settings',packRecesses(p,list));
}
async function saveRecessAll(p,key,choice){
 if(p.id)return api('moveBreakAll',{plan:p.id,break:key,time:choice.time});
 const list=records(p).map(b=>({...b,days:{...b.days},positions:{...b.positions}})),b=list.find(b=>b.key===key);Object.assign(b.positions,choice.perDay);if(!list.some(o=>o!==b&&o.pos===choice.pos))b.pos=choice.pos;return api('settings',packRecesses(p,list));
}
function editRecessAll(p,key,render){
 const choices=commonChoices(p,key);if(!choices.length){error('No hay una hora común disponible para todos los días activos.');return}
 const body='<p class="recess-intro">Mueve el recreo '+recessNumber(p,key)+' a la misma hora en todos los días activos. Se conservan las duraciones personalizadas.</p>'+select('recess-all-time','Hora de inicio',choices.map(c=>[c.time,clock(c.time)]),choices.find(c=>c.time===breakStart(p,recesses(p).find(b=>b.key===key)))?.time??choices[0].time);
 modal('Mover recreo semanal',body,async f=>{await saveRecessAll(p,key,choices.find(c=>c.time===Number(f.elements['recess-all-time'].value)));close();render();inlineFeedback('Recreos movidos a la hora seleccionada.')},'Guardar cambios',false);
}
// A merged event is moved as one atomic block. The pointer retains the
// offset of the specific slot grabbed, including when grabbing its last slot.
let lessonDragPending=false;
function moveNotice(text,x,y){
 if(!text)return;
 $('.lesson-move-notice')?.remove();const n=document.createElement('div');n.className='lesson-move-notice';n.setAttribute('role','status');n.textContent=text;document.body.append(n);
 n.style.left=Math.max(8,Math.min(x+12,innerWidth-n.offsetWidth-8))+'px';n.style.top=Math.max(8,Math.min(y+12,innerHeight-n.offsetHeight-8))+'px';setTimeout(()=>n.remove(),2400);
}
function sessionDrag(e,handle,render){
 if(lessonDragPending)return;
 const p=current(),week=handle.closest('.custom-week');if(!p?.id||!week)return;
 const ids=(handle.dataset.ids||handle.dataset.id).split(',').map(Number),block=ids.map(id=>data().lessons.find(l=>l.id===id)).filter(Boolean).sort((a,b)=>a.slot-b.slot);if(!block.length)return;
 const first=block[0],anchors=$$('.custom-slot-anchor',week),rect=handle.getBoundingClientRect();
 const origin={x:e.clientX,y:e.clientY},offset={x:e.clientX-rect.left,y:e.clientY-rect.top};
 const sourceAnchors=anchors.filter(a=>Number(a.dataset.day)===first.day&&block.some(l=>l.slot===Number(a.dataset.slot)));
 // Choose the actual underlying slot, not the top of the merged card.
 let grab=sourceAnchors.findIndex(a=>{const r=a.getBoundingClientRect();return e.clientY>=r.top&&e.clientY<r.bottom});
 if(grab<0)grab=Math.max(0,Math.min(block.length-1,Math.floor(offset.y/rect.height*block.length)));
 let active=false,ghost=null,dragHint=null,frame=0,last=origin,target=null,done=false;
 function canPlace(day,slot){
  if(slot<0||slot+block.length>p.slots)return 'No hay espacio para todo el bloque.';
  for(let i=0;i<block.length-1;i++)if(start(p,slot+i+1,day)!==start(p,slot+i,day)+p.duration)return 'El bloque no puede atravesar un recreo.';
  for(let i=0;i<block.length;i++){
   const l=block[i],begin=start(p,slot+i,day),end=begin+p.duration;
   for(const other of data().lessons){
    if(ids.includes(other.id)||other.day!==day)continue;
    const op=data().plans.find(q=>q.id===other.plan);if(!op)continue;
    const a=start(op,other.slot,day);if(!(begin<a+op.duration&&a<end))continue;
    if(other.plan===p.id||scheduleGroup(op.cohort)?.canonical===p.cohort)return 'La franja está ocupada.';
    if(other.room===l.room)return 'El aula está ocupada por '+scheduleGroupName(op.cohort)+'.';
    if((other.teacher||get('modules',other.module).teacher)===(l.teacher||get('modules',l.module).teacher))return 'El profesor está ocupado en '+scheduleGroupName(op.cohort)+'.';
   }
  }return '';
 }
 function begin(){active=true;dismissLessonMenu();$('.lesson-move-notice')?.remove();handle.classList.add('lesson-drag-origin');document.body.classList.add('lesson-dragging');ghost=handle.cloneNode(true);ghost.removeAttribute('data-action');ghost.removeAttribute('data-id');ghost.removeAttribute('data-ids');ghost.removeAttribute('tabindex');ghost.classList.remove('lesson-drag-origin','session-selected');ghost.classList.add('lesson-drag-ghost');ghost.setAttribute('aria-hidden','true');ghost.style.width=rect.width+'px';ghost.style.height=rect.height+'px';document.body.append(ghost);}
 function paint(){frame=0;if(!active||!handle.isConnected){clear();return}ghost.style.transform='translate3d('+(last.x-offset.x)+'px,'+(last.y-offset.y)+'px,0)';
  anchors.forEach(a=>a.classList.remove('lesson-drop-target'));target=null;
  const a=anchors.find(a=>{const r=a.getBoundingClientRect();return last.x>=r.left&&last.x<r.right&&last.y>=r.top&&last.y<r.bottom});
  if(a){const day=Number(a.dataset.day),slot=Number(a.dataset.slot)-grab,reason=canPlace(day,slot);target={day,slot,reason};if(!reason)anchors.filter(a=>Number(a.dataset.day)===day&&Number(a.dataset.slot)>=slot&&Number(a.dataset.slot)<slot+block.length).forEach(a=>a.classList.add('lesson-drop-target'));}
  ghost.classList.toggle('invalid',!target||!!target.reason);
  const reason=target?.reason||'';
  if(reason){if(!dragHint){dragHint=document.createElement('div');dragHint.className='lesson-move-notice lesson-drag-hint';dragHint.setAttribute('role','status');document.body.append(dragHint)}if(dragHint.textContent!==reason)dragHint.textContent=reason;dragHint.style.left=Math.max(8,Math.min(last.x+16,innerWidth-dragHint.offsetWidth-8))+'px';dragHint.style.top=Math.max(8,Math.min(last.y+22,innerHeight-dragHint.offsetHeight-8))+'px';}
  else{dragHint?.remove();dragHint=null;}
 }
 function queue(){if(active&&!frame)frame=requestAnimationFrame(paint)}
 function update(ev){if(ev.pointerId!==e.pointerId)return;last={x:ev.clientX,y:ev.clientY};if(!active){if(Math.hypot(last.x-origin.x,last.y-origin.y)<5)return;begin()}queue()}
 function suppressClick(){function suppress(ev){if(ev.target===handle||handle.contains(ev.target)){ev.preventDefault();ev.stopImmediatePropagation()}}document.addEventListener('click',suppress,true);setTimeout(()=>document.removeEventListener('click',suppress,true),350)}
 function clear(){if(done)return;done=true;if(frame)cancelAnimationFrame(frame);handle.onpointermove=handle.onpointerup=handle.onpointercancel=handle.onlostpointercapture=null;window.removeEventListener('scroll',queue,true);window.removeEventListener('resize',cancel);window.removeEventListener('blur',cancel);document.removeEventListener('keydown',onKey,true);anchors.forEach(a=>a.classList.remove('lesson-drop-target'));ghost?.remove();dragHint?.remove();handle.classList.remove('lesson-drag-origin');document.body.classList.remove('lesson-dragging');if(handle.hasPointerCapture(e.pointerId))handle.releasePointerCapture(e.pointerId)}
 function cancel(){if(active)suppressClick();clear()}
 function onKey(ev){if(ev.key==='Escape'){ev.preventDefault();cancel()}}
 handle.setPointerCapture(e.pointerId);handle.onpointermove=update;handle.onpointercancel=handle.onlostpointercapture=cancel;window.addEventListener('scroll',queue,{capture:true,passive:true});window.addEventListener('resize',cancel);window.addEventListener('blur',cancel);document.addEventListener('keydown',onKey,true);
 handle.onpointerup=async ev=>{if(ev.pointerId!==e.pointerId)return;if(!active){clear();return}last={x:ev.clientX,y:ev.clientY};if(frame){cancelAnimationFrame(frame);frame=0}paint();const dest=target;suppressClick();clear();if(!dest)return;if(dest.reason){moveNotice(dest.reason,last.x,last.y);return}if(dest.day===first.day&&dest.slot===first.slot)return;
  lessonDragPending=true;try{const result=await api('moveLessons',{plan:p.id,ids,day:dest.day,slot:dest.slot});if(result.moved){render();moveNotice(block.length>1?'Sesiones movidas.':'Sesión movida.',last.x,last.y)}else moveNotice(result.reason,last.x,last.y)}catch(err){moveNotice(err.message,last.x,last.y)}finally{lessonDragPending=false}
 };
}

export function dragStart(e,render){
 if(e.button!==0||!e.isPrimary)return;
 const lesson=e.target.closest('.custom-week [data-action=lessonSelected]');if(lesson){sessionDrag(e,lesson,render);return}
 const handle=e.target.closest('[data-move]');if(!handle)return;
 const p=current();if(!p)return;
 const global=handle.dataset.global==='true',day=global?null:Number(handle.dataset.day),key=Number(handle.dataset.move),rest=recesses(p,day).find(b=>b.key===key);if(!rest)return;
 const choices=global?commonChoices(p,key):dayChoices(p,key,day),week=handle.closest('.week'),origin=e.clientY;
 const initial=handle.getBoundingClientRect(),offset=origin-initial.top;
 let active=false,chosen=null,ghost=null,markers=[],frame=0,lastY=origin,geometry=null,lastGuideX=null,lastGuideTop=null;
 // Measure the minute axis once. The floating preview never changes the grid layout.
 function begin(){
  active=true;dismissLessonMenu();
  const style=getComputedStyle(week),rows=style.gridTemplateRows.split(/\s+/).map(parseFloat),header=matchMedia('(max-width:991.98px)').matches?0:1,gap=parseFloat(style.rowGap)||0;
  const offsets=[0];for(const row of rows)offsets.push(offsets[offsets.length-1]+row+gap);
  const r=handle.getBoundingClientRect(),wr=week.getBoundingClientRect(),firstDay=week.querySelector('.custom-cell,.custom-break'),dayRect=firstDay?.getBoundingClientRect();
  const left=global&&dayRect?dayRect.left-wr.left:r.left-wr.left,width=global&&dayRect?wr.right-dayRect.left:r.width;
  geometry={left,width,axis:choices.map(c=>offsets[c.time-p.start+header])};
  handle.classList.add('drag-origin');document.body.classList.add('recess-dragging');
  ghost=document.createElement('div');ghost.className='break-ghost';ghost.setAttribute('aria-hidden','true');ghost.style.width=width+'px';ghost.style.height=Math.max(24,global?Math.min(r.height,44):r.height)+'px';document.body.append(ghost);
  for(const c of choices){const marker=document.createElement('div');marker.className='snap-marker';marker.setAttribute('aria-hidden','true');marker.innerHTML='<span>'+clock(c.time)+'</span>';marker.style.width=width+'px';document.body.append(marker);markers.push(marker)}
 }
 function paint(){
  frame=0;if(!active||!handle.isConnected||!week.isConnected){clear();return}
  const wr=week.getBoundingClientRect(),x=wr.left+geometry.left,y=lastY-offset,localY=y-wr.top;
  let nearest=0;for(let i=1;i<choices.length;i++)if(Math.abs(geometry.axis[i]-localY)<Math.abs(geometry.axis[nearest]-localY))nearest=i;
  // The card follows the pointer continuously. Only the guide and the proposed time snap.
  ghost.style.transform='translate3d('+x+'px,'+y+'px,0)';
  if(x!==lastGuideX||wr.top!==lastGuideTop){markers.forEach((m,i)=>{m.style.transform='translate3d('+x+'px,'+(wr.top+geometry.axis[i]+offset)+'px,0)'});lastGuideX=x;lastGuideTop=wr.top}
  if(chosen!==choices[nearest]){markers.forEach((m,i)=>m.classList.toggle('active',i===nearest));chosen=choices[nearest];ghost.textContent='Recreo '+recessNumber(p,key)+' · '+clock(chosen.time)+(global?' · Toda la semana':' – '+clock(chosen.time+rest.duration));}
 }
 function queue(){if(active&&!frame)frame=requestAnimationFrame(paint)}
 function update(ev){if(ev.pointerId!==e.pointerId)return;lastY=ev.clientY;if(!active){if(Math.abs(lastY-origin)<4||!choices.length)return;begin()}queue()}
 function cancel(){clear()}
 function onKey(ev){if(ev.key==='Escape'){ev.preventDefault();clear()}}
 function clear(){
  if(frame){cancelAnimationFrame(frame);frame=0}handle.onpointermove=null;handle.onpointerup=null;handle.onpointercancel=null;handle.onlostpointercapture=null;
  window.removeEventListener('scroll',queue,true);window.removeEventListener('resize',cancel);window.removeEventListener('blur',cancel);document.removeEventListener('keydown',onKey,true);
  ghost?.remove();markers.forEach(m=>m.remove());markers=[];ghost=null;handle.classList.remove('drag-origin');document.body.classList.remove('recess-dragging');if(handle.hasPointerCapture(e.pointerId))handle.releasePointerCapture(e.pointerId);
 }
 handle.setPointerCapture(e.pointerId);handle.onpointermove=update;handle.onpointercancel=cancel;handle.onlostpointercapture=cancel;
 window.addEventListener('scroll',queue,{capture:true,passive:true});window.addEventListener('resize',cancel);window.addEventListener('blur',cancel);document.addEventListener('keydown',onKey,true);
 handle.onpointerup=async ev=>{
  if(ev.pointerId!==e.pointerId)return;
  if(!active){clear();if(global)editRecessAll(p,key,render);else recessMenu(p,handle);return}
  // Process the last pointer sample even if it arrived before the next animation frame.
  lastY=ev.clientY;if(frame){cancelAnimationFrame(frame);frame=0}paint();const target=chosen;clear();if(!target)return;
  try{if(global)await saveRecessAll(p,key,target);else await saveRecessDay(p,key,day,{after_slot:target.pos});close();render();inlineFeedback(global?'Recreo semanal movido a '+clock(target.time)+'.':'Recreo del '+days[day].toLowerCase()+' movido a '+clock(target.time)+' – '+clock(target.time+rest.duration)+'.')}catch(err){render();error(err.message)}
 };
}

function positionLessonMenu(){const pop=$('#lesson-menu'),el=$('.session-selected');if(!pop||!el){if(pop)pop.remove();return}const r=el.getBoundingClientRect();if(r.bottom<0||r.top>innerHeight){dismissLessonMenu();return}const side=pop.classList.contains('recess-menu');pop.style.left=Math.max(8,Math.min(side?(r.right+8+pop.offsetWidth<=innerWidth-8?r.right+8:r.left-pop.offsetWidth-8):r.right-24,innerWidth-pop.offsetWidth-8))+'px';pop.style.top=Math.max(8,Math.min(side?r.top:r.bottom-5,innerHeight-pop.offsetHeight-8))+'px'}
export function dismissLessonMenu(){if(typeof document==='undefined')return;const menu=$('#lesson-menu');if(menu?.querySelector('[aria-expanded=true]'))$('#cycle-color-pop.student-color-pop')?.hidePopover();menu?.remove();$$('.session-selected').forEach(el=>{el.classList.remove('session-selected');el.setAttribute('aria-expanded','false')})}
if(typeof document!=='undefined'){
 document.addEventListener('pointerdown',e=>{if(!e.target.closest('#lesson-menu,#cycle-color-pop,[data-action=lessonSelected],[data-move]'))dismissLessonMenu()})
 document.addEventListener('keydown',e=>{if(e.key==='Escape'){dismissLessonMenu();return}if(e.target.matches('[data-session-color]')&&['Enter',' '].includes(e.key)){e.preventDefault();e.target.click()}})
 window.addEventListener('resize',dismissLessonMenu);window.addEventListener('scroll',positionLessonMenu,{passive:true})
}

// Accessible hover/focus tooltip, with viewport-aware placement. No click action.
if(typeof document!=='undefined'){
 const place=trigger=>{const tip=trigger.querySelector('.overlap-tooltip');if(!tip)return;const r=trigger.getBoundingClientRect();const w=tip.offsetWidth,ht=tip.offsetHeight;const x=r.right+w+9<=innerWidth-8?r.right+9:r.left-w-9>=8?r.left-w-9:Math.max(8,Math.min(r.left,innerWidth-w-8));tip.style.left=x+'px';tip.style.top=Math.max(8,Math.min(r.top,innerHeight-ht-8))+'px'};
 const show=e=>{const trigger=e.target.closest?.('.overlap-trigger');if(trigger){const tip=trigger.querySelector('.overlap-tooltip');if(!tip)return;trigger.classList.add('tip-visible');if(!tip.matches(':popover-open'))tip.showPopover();place(trigger)}};
 const hide=e=>{const trigger=e.target.closest?.('.overlap-trigger');if(trigger&&!trigger.contains(e.relatedTarget)){trigger.classList.remove('tip-visible');const tip=trigger.querySelector('.overlap-tooltip');if(tip?.matches(':popover-open'))tip.hidePopover()}};
 document.addEventListener('pointerover',show);document.addEventListener('pointerout',hide);document.addEventListener('focusin',show);document.addEventListener('focusout',hide);
 window.addEventListener('scroll',()=>document.querySelectorAll('.overlap-trigger.tip-visible').forEach(place),true);window.addEventListener('resize',()=>document.querySelectorAll('.overlap-trigger.tip-visible').forEach(place));
}
