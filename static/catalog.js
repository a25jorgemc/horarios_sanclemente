import {help,helpLabel} from './help.js'
import {$,$$,h,button,input,options,select,ctx,data,get,modal,close,api,confirmBox,resultBox,badge,groupName,names,formData} from './ui.js'
export const filters={q:'',filter:'',facets:{},order:'name',desc:false,page:1,all:false}
// Preferences are independent for each catalogue and administrator, including after reload.
const viewPreferences=new Map(),pagePreferences=new Map();
const validPageSize=value=>Number.isSafeInteger(value)&&value>=1&&value<=9999;
// Never larger than the catalogue itself; the stored preference is kept if it grows again.
export const maxPageSize=k=>Math.max(1,data()[k]?.length||0);
export function pageSize(k){let value=pagePreferences.get(viewKey(k)+'.size');try{const saved=Number(localStorage.getItem(viewKey(k)+'.size'));if(validPageSize(saved))value=saved}catch{}return Math.min(validPageSize(value)?value:6,maxPageSize(k))}
function setPageSize(k,value){if(!validPageSize(value)||value>maxPageSize(k))return false;const key=viewKey(k)+'.size';pagePreferences.set(key,value);try{localStorage.setItem(key,String(value))}catch{}return true}
function pageSizeControl(value,max){return '<label class="pager-size" for="page-size">Por página</label><div class="numeric-control pager-size-control"><input id="page-size" name="catalog-page-size" class="form-control" type="number" inputmode="numeric" min="1" max="'+max+'" step="1" required aria-label="Registros por página" aria-describedby="page-size-error" value="'+value+'"><span class="spinner"><button type="button" data-step="1" data-target="catalog-page-size" aria-label="Aumentar registros por página"'+(value>=max?' disabled':'')+'><i aria-hidden="true"></i></button><button type="button" data-step="-1" data-target="catalog-page-size" aria-label="Reducir registros por página"'+(value<=1?' disabled':'')+'><i aria-hidden="true"></i></button></span></div><span id="page-size-error" class="pager-size-error" role="alert" hidden></span>'}
const validPageSizeInput=(el,k)=>/^\d+$/.test(el.value)&&Number(el.value)>=1&&Number(el.value)<=maxPageSize(k);
export function pageSizeInput(el){
 const valid=validPageSizeInput(el,ctx.page),max=maxPageSize(ctx.page),note=$('#page-size-error');
 el.setAttribute('aria-invalid',String(!valid));note.hidden=valid;note.textContent=valid?'':max===1?'Solo puede ser 1':'Escribe un número del 1 al '+max;
}
function viewKey(k){return 'horarios.catalog.view.'+(ctx.state.user?.id??'local')+'.'+k}
export function catalogMode(k){const key=viewKey(k);let mode=viewPreferences.get(key);try{mode=localStorage.getItem(key)||mode}catch{}return ['cards','table'].includes(mode)?mode:(typeof matchMedia!=='undefined'&&matchMedia('(max-width:991.98px)').matches?'cards':'table')}
export function setCatalogMode(k,mode){if(!['cards','table'].includes(mode))return;const key=viewKey(k);viewPreferences.set(key,mode);try{localStorage.setItem(key,mode)}catch{}}
const singular={students:'alumno',teachers:'profesor',modules:'módulo',cycles:'ciclo'}
const categories=['Grado básico','Grado medio','Grado superior','Curso de especialización']
const links=(col,id,other)=>data().links.filter(l=>l[col]===id).map(l=>l[other])
const linkYear=(module,cycle)=>data().links.find(l=>l.module===module&&l.cycle===cycle)?.year||get('modules',module).year||1
const moduleYears=id=>[...new Set(data().links.filter(l=>l.module===id).map(l=>l.year))].sort().map(y=>y+'º').join(' / ')
const studentMemberships=r=>{const ms=(data().memberships||[]).filter(m=>m.student===r.id);return ms.length?ms.sort((a,b)=>(a.cohort===r.cohort?-1:b.cohort===r.cohort?1:0)):(r.cohort?[{cohort:r.cohort,repeating:r.repeating}]:[])}
const studentGroups=r=>studentMemberships(r).map(m=>get('cohorts',m.cohort))
const actionButtons=(id)=>(ctx.page==='cycles'?button(icon('students')+'Grupos','groups','btn-light compact','data-id="'+id+'"'):'')+button('<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>Ver','viewRecord','view-record compact','data-id="'+id+'" aria-label="Ver datos de '+singular[ctx.page]+'" title="Ver datos"')+button(icon('edit')+'Editar','edit','soft compact','data-id="'+id+'"')+button(icon('delete')+'Eliminar','delete','danger compact','data-id="'+id+'"')
const heads={teachers:[['dni','DNI'],['given_name','Nombre'],['first_surname','Primer apellido'],['second_surname','Segundo apellido'],['teaching','Módulos que imparte']],students:[['dni','DNI'],['name','Nombre'],['surname','Apellidos'],['email','Correo electrónico'],['cohort','Ciclo y grupo'],['groupyear','Curso']],cycles:[['name','Ciclo formativo'],['description','Descripción'],['linked','Módulos asociados'],['duration_years','Duración']],modules:[['name','Módulo'],['weekly','Sesiones semanales'],['teacher','Profesor asignado'],['linked','Ciclos formativos'],['year','Curso']]}
const teacherModules=id=>[...new Set((data().teacher_modules||[]).filter(l=>l.teacher===id).map(l=>l.module))];
const moduleTeachers=id=>[...new Set((data().teacher_modules||[]).filter(l=>l.module===id).map(l=>l.teacher))];
const modalityNames=['Presencial','A distancia'];
const cycleModes=id=>(data().modalities||[]).filter(m=>m.cycle===id).map(m=>m.modality);
function cell(row,key){
 if(ctx.page==='teachers'){
  if(key==='given_name')return h(row.given_name||row.name);
  if(key==='first_surname'||key==='second_surname')return h(row[key]||'—');
  if(key==='teaching'){const ms=teacherModules(row.id).map(id=>get('modules',id));return ms.length?'<div class="associated teacher-linked">'+ms.slice(0,1).map(m=>'<button type="button" class="linked-chip" data-action="linked" data-id="'+row.id+'">'+h(m.name)+'<small>'+h(m.code+(moduleYears(m.id)?' · '+moduleYears(m.id):''))+'</small></button>').join('')+(ms.length>1?button('+'+(ms.length-1)+' más','linked','linked-more compact','data-id="'+row.id+'"'):'')+'</div>':'<span class="muted">Sin módulos asignados</span>';}
  if(key==='dni')return row.dni?'••••'+h(row.dni.slice(4)):'—';
  if(key==='email')return h(row.email||'—');
 }

 if(key==='linked'){
  if(ctx.page==='cycles'){const ms=links('cycle',row.id,'module').map(i=>get('modules',i));return ms.length?'<div class="associated">'+ms.slice(0,1).map(m=>'<button type="button" class="linked-chip" data-action="linked" data-id="'+row.id+'">'+h(m.name)+'<small>'+h(m.code+' · '+linkYear(m.id,row.id)+'º')+'</small></button>').join('')+(ms.length>1?button('+'+(ms.length-1)+' más','linked','linked-more compact','data-id="'+row.id+'"'):'')+'</div>':button('＋ Añadir módulos','edit','btn-primary compact','data-id="'+row.id+'"')}
  const cs=links('module',row.id,'cycle').map(i=>get('cycles',i));return cs.length?'<div class="associated module-linked">'+cs.slice(0,1).map(c=>'<button type="button" class="linked-chip" data-action="linked" data-id="'+row.id+'">'+h(c.abbr+' · '+c.name)+'<small>'+h(c.code+' · '+linkYear(row.id,c.id)+'º')+'</small></button>').join('')+(cs.length>1?button('+'+(cs.length-1)+' más','linked','linked-more compact','data-id="'+row.id+'"'):'')+'</div>':'<span class="muted">Sin ciclos asociados</span>'
 }
 if(key==='cohort')return studentGroups(row).map(g=>'<div>'+h(studentSummary(g))+(g.modality?'<small class="table-code">'+h(g.modality)+'</small>':'')+'</div>').join('')
 if(key==='name'&&ctx.page==='cycles')return '<div class="table-cycle-line"><b class="cycle-abbr" style="--c:'+h(row.color)+'">'+h(row.abbr)+'</b><span><strong>'+h(row.name)+'</strong><small>'+h(row.code)+'</small><small>'+h([row.category,cycleModes(row.id).join(' / ')].filter(Boolean).join(' · '))+'</small></span></div>'
 if(key==='name'&&ctx.page==='modules')return '<strong>'+h(row.name)+'</strong><small class="table-code">'+h(row.code)+'</small>'
 if(key==='duration_years')return '<span class="table-pill">'+h(row.duration_years)+(row.duration_years===1?' año':' años')+'</span>'
 if(key==='weekly')return '<span class="table-pill">'+h(row.weekly)+'</span>'
 if(key==='teacher')return teacherAssignment(row)
 if(key==='dni')return row.dni?'••••'+h(row.dni.slice(4)):'—'
 if(key==='year')return h(moduleYears(row.id)||row.year+'º')
 if(key==='groupyear')return studentGroups(row).map(g=>'<div>'+h(g.year)+'º</div>').join('')
 if(key==='name'&&row.color)return '<span class="dot" style="--c:'+h(row.color)+'"></span>'+h(row.name)
 return h(row[key])
}
function teacherAssignment(row,card=false){
 const owner=moduleTeachers(row.id)[0]||row.teacher;
 const name=h(owner?get('teachers',owner).name:'Sin asignar');
 const change=button(owner?'Cambiar profesor':'Asignar profesor','transferTeacher','module-teacher-action'+(card?' soft compact':''),'data-id="'+row.id+'" data-module="'+row.id+'"');
 return card?'<div class="module-teacher-row"><div class="module-teacher-details"><small>Profesor asignado</small><strong>'+name+'</strong></div>'+change+'</div>':'<span class="module-teacher-assignment"><span>'+name+'</span>'+change+'</span>';
}
const icon=name=>'<img class="list-icon" alt="" src="/static/'+name+'.svg">'
const studentGroupLabel=g=>g.group_name?'Grupo '+g.group_name:g.name.replace(/\s*·\s*(Mañana|Tarde)\s*$/i,'').trim()
const studentSummary=g=>[get('cycles',g.cycle).abbr||get('cycles',g.cycle).name,g.group_name||studentGroupLabel(g)].filter(Boolean).join(' · ')
function studentCard(r){
 const g=get('cohorts',r.cohort),c=get('cycles',g.cycle)
 return '<article class="record"><header class="student-head"><span class="avatar">'+h(r.name[0]+r.surname[0])+'</span><div><strong>'+h(r.name+' '+r.surname)+'</strong><small>'+h(r.email)+'</small><small>DNI · '+cell(r,'dni')+'</small></div><b class="year">'+h([...new Set(studentGroups(r).map(g=>g.year+'º'))].join(' / '))+'</b></header><div class="student-group"><span class="eyebrow">Ciclo y grupo</span><span>'+studentGroups(r).map(g=>h([studentSummary(g),g.modality].filter(Boolean).join(' · '))).join('<br>')+'</span></div><div class="actions">'+actionButtons(r.id)+'</div></article>'
}
function cycleSchedule(id) {
 const groups=data().cohorts.filter(g=>g.cycle===id)
 const plan=data().plans.find(p=>groups.some(g=>g.id===p.cohort))
 const label=plan?'Ver horario':'Añadir horario'
 if(!groups.length)return button('＋ Añadir grupo','groups','btn-light compact','data-id="'+id+'"');
 return button((plan?icon('plans'):'＋ ')+label,'cycleSchedule','btn-light compact','data-group="'+(plan?.cohort||groups[0]?.id||'')+'"')
}
function cycleCard(row){
 const count=links('cycle',row.id,'module').length
 return '<article class="record cycle-card"><header><b class="cycle-abbr" style="--c:'+h(row.color)+'">'+h(row.abbr)+'</b>'+badge(row.duration_years+' '+(row.duration_years===1?'año':'años'))+'</header><div class="cycle-card-copy"><h3>'+h(row.name)+'</h3><small>'+h(row.code)+'</small><p>'+h(row.category)+' · '+h(cycleModes(row.id).join(' / '))+'</p><p>'+h(row.description)+'</p></div><div class="cycle-modules"><strong>Módulos asociados</strong>'+(count?button(count+(count===1?' módulo':' módulos'),'linked','btn-light','data-id="'+row.id+'"'):button('＋ Añadir módulos','edit','btn-primary','data-id="'+row.id+'"'))+'</div><div class="actions">'+cycleSchedule(row.id)+actionButtons(row.id)+'</div></article>'
}
export function moduleList(group,existing=[],repeating=false,multi=false){
 const home=get('cohorts',group)
 if(!home.id)return '<p class="muted">Selecciona un ciclo y un curso para ver sus módulos.</p>'
 const modules=data().modules.filter(m=>links('module',m.id,'cycle').includes(home.cycle))
 function choices(year,target){
  const list=modules.filter(m=>linkYear(m.id,home.cycle)===year)
  if(!list.length||!target)return '<p class="muted">Este curso todavía no tiene módulos disponibles.</p>'
  return '<div class="enrollment-options" style="--enrollment-rows:'+Math.ceil(list.length/2)+'">'+list.map(m=>'<label><input class="form-check-input" type="checkbox" name="enroll-'+m.id+(multi?'-'+target.id:'')+'" value="'+target.id+'" '+(existing.some(e=>e.module===m.id&&(!multi||e.cohort===target.id))?'checked':'')+'><span>'+h(m.name)+' <small>· '+h(m.code)+'</small></span></label>').join('')+'</div>'
 }
 let html='',pending='';const heading=(label,target)=>'<div class="module-section-heading"><h3>'+label+' '+help(label)+'</h3><small class="section-module-count">'+existing.filter(e=>e.cohort===target?.id).length+' módulos seleccionados</small></div>';
 if(home.year===2){
  const groups=data().cohorts.filter(g=>g.cycle===home.cycle&&g.year===1)
  const target=groups.find(g=>g.group_id===home.group_id&&g.turn_id===home.turn_id&&g.modality===home.modality)||groups.find(g=>g.name===home.name)
  html+='<div class="repeat-settings"><label><input type="checkbox" class="form-check-input" name="repeating'+(multi?'-'+home.cycle:'')+'" '+(repeating?'checked':'')+'> '+'<span>Tiene módulos pendientes</span></label>'+help('Módulos pendientes')+'</div>'
  if(repeating)pending=heading('Módulos pendientes de 1º',target)+choices(1,target)
 }
 return html+heading('Módulos matriculados',home)+choices(home.year,home)+pending
}
function studentCyclePicker(ms){
 const selected=ms.map(m=>get('cohorts',m.cohort).cycle);
 return '<div class="association-picker student-cycle-picker" data-kind="student-cycles">'+helpLabel('Ciclos formativos')+'<details class="association-details"><summary><span class="association-summary"></span><span class="association-indicators" aria-hidden="true"><span class="association-tick"><svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9l3.2 3.2L14 5.5"/></svg></span><span class="association-arrow"></span></span></summary><div class="association-options" popover="manual">'+data().cycles.map(c=>'<label class="association-option student-cycle-option"><input class="form-check-input" type="checkbox" name="student-cycle" value="'+c.id+'" data-short="'+h(c.abbr)+'" data-full="'+h(c.name)+'" '+(selected.includes(c.id)?'checked':'')+'><span><b>'+h(c.abbr+' · '+c.name)+'</b><small>'+h(c.code+' · '+c.category)+'</small></span></label>').join('')+'</div></details></div>'
}
function studentMembershipFields(c,ms,enrolled){
 const existing=ms.find(m=>get('cohorts',m.cohort).cycle===c.id),g=get('cohorts',existing?.cohort);
 const available=data().cohorts.filter(x=>x.cycle===c.id),years=Array.from({length:c.duration_years||2},(_,i)=>i+1),year=g.year||years[0];
 const groupDefs=(data().groups||[]).filter(x=>x.cycle===c.id),turnDefs=(data().turns||[]).filter(x=>x.cycle===c.id),modes=cycleModes(c.id);
 const group=g.group_id||groupDefs[0]?.id,turn=g.turn_id||turnDefs[0]?.id,mode=g.modality||modes[0];
 const target=available.find(x=>x.year===year&&x.group_id===group&&x.turn_id===turn&&x.modality===mode);
 return '<section class="student-membership" data-cycle="'+c.id+'"><h3>'+h(c.abbr+' · '+c.name)+'</h3><div class="two">'+select('student-year-'+c.id,'Curso',years.map(y=>[y,y+'º curso']),year)+select('student-group-def-'+c.id,'Grupo',groupDefs.length?groupDefs.map(x=>[x.id,'Grupo '+x.name]):[['','Sin grupos disponibles']],group)+'</div><div class="two">'+select('student-modality-'+c.id,'Modalidad',modes.map(x=>[x,x]),mode)+select('student-turn-'+c.id,'Turno',turnDefs.length?turnDefs.map(x=>[x.id,x.name]):[['','Sin turnos disponibles']],turn)+'</div><input type="hidden" name="student-group-'+c.id+'" value="'+h(target?.id||'')+'">'+(!target?'<p class="msg warn">Configura los grupos y turnos del ciclo antes de matricular al alumno.</p>':'')+'<div class="student-membership-modules">'+moduleList(target?.id,enrolled,!!existing?.repeating,true)+'</div></section>'
}
function readMemberships(form){return $$('.student-membership',form).map(section=>{const c=section.dataset.cycle;return {cohort:Number(form.elements['student-group-'+c]?.value),repeating:!!form.elements['repeating-'+c]?.checked}}).filter(m=>m.cohort)}
function readEnrollments(form){return $$('input[name^="enroll-"]:checked',form).map(i=>({module:Number(i.name.split('-')[1]),cohort:Number(i.value)}))}
function updateStudentMemberships(el){
 const form=el.form||el.closest('form');if(!form)return;const container=form.querySelector('#module-grid');if(!container)return;
 const ms=readMemberships(form),enrolled=readEnrollments(form);
 if(/^student-(year|group-def|modality|turn)-/.test(el.name)){
  const cid=Number(el.name.split('-').at(-1)),old=ms.find(m=>get('cohorts',m.cohort).cycle===cid),prior=get('cohorts',old?.cohort),next=data().cohorts.find(x=>x.cycle===cid&&x.year===Number(form.elements['student-year-'+cid]?.value)&&x.group_id===Number(form.elements['student-group-def-'+cid]?.value)&&x.turn_id===Number(form.elements['student-turn-'+cid]?.value)&&x.modality===form.elements['student-modality-'+cid]?.value);
  if(next){if(old){old.cohort=next.id;if(prior.year!==next.year)old.repeating=false}else ms.push({cohort:next.id,repeating:false});
   // Preserve the student's selected modules when only the group/shift/mode changes.
   for(const e of enrolled){const previous=get('cohorts',e.cohort);if(previous.cycle!==cid)continue;const replacement=data().cohorts.find(x=>x.cycle===cid&&x.year===previous.year&&x.group_id===next.group_id&&x.turn_id===next.turn_id&&x.modality===next.modality);if(replacement)e.cohort=replacement.id}
  }
 }
 const chosen=$$('input[name="student-cycle"]:checked',form).map(i=>get('cycles',i.value));const order=ms.map(m=>get('cohorts',m.cohort).cycle);chosen.sort((a,b)=>(order.indexOf(a.id)<0?999:order.indexOf(a.id))-(order.indexOf(b.id)<0?999:order.indexOf(b.id)));
 const scroll=$('#dialog').scrollTop;const focusName=el.name,focusValue=el.value;container.innerHTML=chosen.map(c=>studentMembershipFields(c,ms,enrolled)).join('')||'<p class="muted">Selecciona uno o varios ciclos para ver sus módulos.</p>';
 countModules();$('#dialog').scrollTop=scroll;const next=[...form.elements].find(e=>e.name===focusName&&e.value===focusValue);next?.focus({preventScroll:true});
}
function countModules(){const node=$('#module-count');if(node)node.textContent=$$('#module-grid input[name^="enroll-"]:checked').length+' módulos seleccionados';for(const count of $$('.section-module-count'))count.textContent=$$('input:checked',count.closest('.module-section-heading').nextElementSibling).length+' módulos seleccionados'}
// First, current and last page only; null is a gap where another page can be typed.
export function pageNumbers(pages,current){
 const visible=[...new Set([1,current,pages])].filter(n=>n>=1&&n<=pages).sort((a,b)=>a-b)
 return visible.flatMap((n,i)=>i&&n-visible[i-1]>1?[null,n]:[n])
}
export function resetList(){Object.assign(filters,{q:'',filter:'',facets:{},order:'name',desc:false,page:1,all:false})}
function emptyCatalog(k,hasRecords,create){
 const title=hasRecords?({teachers:'No se han encontrado profesores',students:'No se han encontrado alumnos',cycles:'No se han encontrado ciclos formativos',modules:'No se han encontrado módulos'}[k]):({teachers:'Todavía no hay profesores',students:'Todavía no hay alumnos',cycles:'Todavía no hay ciclos formativos',modules:'Todavía no hay módulos'}[k]);
 const message=hasRecords?({teachers:'Prueba con otro nombre, apellido, DNI o módulo.',students:'Prueba con otro DNI, nombre, correo electrónico, ciclo o grupo.',cycles:'Prueba con otro nombre, siglas, código o categoría.',modules:'Prueba con otro nombre, código, profesor o ciclo.'}[k]):({teachers:'Registra al primer profesor y asocia sus módulos.',students:'Empieza registrando al primer alumno.',cycles:'Crea el primer ciclo para organizar la oferta formativa.',modules:'Crea el primer módulo para organizar la formación.'}[k]);
 return '<div class="catalog-empty '+(hasRecords?'no-results':'no-records')+'"><span class="catalog-empty-icon">'+(!hasRecords&&k==='students'?'<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 4v16M4 12h16"/></svg>':icon(hasRecords&&k==='students'?'search':k))+'</span><h3>'+title+'</h3><p>'+message+'</p>'+(!hasRecords?'<div class="desktoponly">'+create+'</div>':'')+'</div>'
}
const facetLabels={category:'Tipo de ciclo',modality:'Modalidad',cycle:'Ciclo',year:'Curso',module:'Módulo'};
const facetKeys={cycles:['category','modality'],modules:['cycle','year'],students:['category','modality','cycle','module'],teachers:['modality','cycle','module']};
function facetOptions(key,d){return key==='category'?categories.map(c=>[c,c]):key==='modality'?modalityNames.map(x=>[x,x]):key==='cycle'?d.cycles.map(c=>[c.id,c.abbr+' · '+c.name]):key==='year'?[[1,'1º curso'],[2,'2º curso']]:d.modules.map(m=>[m.id,m.code+' · '+m.name]);}
function matchesFacets(k,r,d){
 const f=filters.facets,match=(key,val)=>!f[key]?.length||f[key].includes(String(val));
 if(!Object.values(f).some(x=>x.length))return true;
 if(k==='cycles')return match('category',r.category)&&(!f.modality?.length||cycleModes(r.id).some(x=>match('modality',x)));
 if(k==='modules')return d.links.some(l=>l.module===r.id&&match('cycle',l.cycle)&&match('year',l.year));
 if(k==='students')return studentGroups(r).some(g=>match('cycle',g.cycle)&&match('category',get('cycles',g.cycle).category)&&match('modality',g.modality)&&(!f.module?.length||d.enrollments.some(e=>e.student===r.id&&match('module',e.module)&&get('cohorts',e.cohort).cycle===g.cycle)));
 return d.links.some(l=>teacherModules(r.id).includes(l.module)&&match('module',l.module)&&match('cycle',l.cycle)&&(!f.modality?.length||cycleModes(l.cycle).some(x=>match('modality',x))));
}
function filterMarkup(k,d){
 const count=Object.values(filters.facets).reduce((a,b)=>a+b.length,0);
 return '<details class="catalog-filter"><summary class="filter-select '+(count?'filter-active':'')+'"><svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 6h16M7 12h10M10 18h4"/></svg><span>Filtros'+(count?' · '+count:'')+'</span><span class="association-arrow"></span></summary><div class="catalog-filter-panel"><div class="facet-categories">'+facetKeys[k].map(key=>'<button type="button" class="facet-category" data-action="facetMenu" data-facet="'+key+'" aria-expanded="false">'+h(facetLabels[key])+(filters.facets[key]?.length?' <small>'+filters.facets[key].length+'</small>':'')+'<span class="facet-chevron">›</span></button>').join('')+(count?button('Limpiar filtros','clearFilters','facet-clear'):'')+'</div>'+facetKeys[k].map(key=>'<div class="facet-submenu" data-facet-menu="'+key+'" hidden><div class="facet-values">'+facetOptions(key,d).map(([v,label])=>{const on=filters.facets[key]?.includes(String(v));return '<button type="button" class="facet-value '+(on?'selected':'')+'" data-action="facetValue" data-facet="'+key+'" data-value="'+h(v)+'" aria-pressed="'+!!on+'"><span>'+h(label)+'</span>'+(on?'<svg width="16" height="16" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 9l3.2 3.2L14 5.5"/></svg>':'')+'</button>'}).join('')+'</div></div>').join('')+'</div></details>';
}
function showFacet(key){const filter=$('.catalog-filter');if(!filter)return;for(const b of $$('.facet-category',filter)){const on=b.dataset.facet===key;b.classList.toggle('active',on);b.setAttribute('aria-expanded',String(on))}for(const menu of $$('.facet-submenu',filter)){menu.hidden=menu.dataset.facetMenu!==key;if(!menu.hidden){menu.classList.remove('flip-left');if(innerWidth>=992&&menu.getBoundingClientRect().right>innerWidth-12)menu.classList.add('flip-left')}}}
if(typeof document!=='undefined')document.addEventListener('pointerover',e=>{const b=e.target.closest('.facet-category');if(b&&e.pointerType==='mouse')showFacet(b.dataset.facet)});
if(typeof document!=='undefined'){document.addEventListener('pointerdown',e=>{const f=$('.catalog-filter[open]');if(f&&!f.contains(e.target))f.open=false});document.addEventListener('keydown',e=>{const f=$('.catalog-filter[open]');if(f&&e.key==='Escape'){f.open=false;f.querySelector('summary').focus();e.preventDefault()}})}
function headerHelp(k,key,title){const labels={name:k==='cycles'?'Nombre, código y categoría del ciclo.':k==='modules'?'Nombre y código del módulo.':'Nombre del alumno.',given_name:'Nombre del profesor.',first_surname:'Primer apellido del profesor.',second_surname:'Segundo apellido del profesor, si tiene.',surname:'Apellidos registrados.',dni:'Documento de identidad, mostrado parcialmente por privacidad.',email:'Correo electrónico registrado.',cohort:'Ciclos y grupos de matrícula.',groupyear:'Curso de cada matrícula.',description:'Descripción de la oferta formativa.',linked:k==='cycles'?'Módulos profesionales vinculados.':'Ciclos y cursos a los que pertenece el módulo.',duration_years:'Duración del ciclo en cursos académicos.',weekly:'Número de sesiones lectivas semanales.',teacher:'Profesores asociados al módulo.',year:'Curso de cada asociación del módulo.',teaching:'Módulos que puede impartir el profesor.'};return labels[key]||title;}
// Every word must appear in some field, ignoring case and accents. A DNI may be typed with dots, hyphens or in part.
const plain=v=>String(v??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
function searchFields(k,r){
 const cycleText=c=>[c.abbr,c.name,c.code];
 if(k==='students')return [r.dni,r.name,r.surname,r.email,...studentGroups(r).flatMap(g=>[...cycleText(get('cycles',g.cycle)),studentGroupLabel(g),g.turn_name,g.modality,g.year+'º'])];
 if(k==='teachers')return [r.dni,r.name,r.email,...teacherModules(r.id).flatMap(id=>{const m=get('modules',id);return [m.name,m.code]})];
 if(k==='cycles')return [...cycleText(r),r.category,r.description,...cycleModes(r.id)];
 return [r.name,r.code,moduleYears(r.id),...moduleTeachers(r.id).map(id=>get('teachers',id).name),...links('module',r.id,'cycle').flatMap(id=>cycleText(get('cycles',id)))];
}
export function matchesSearch(k,r,q){
 const terms=plain(q).split(/\s+/).filter(Boolean);if(!terms.length)return true;
 const text=searchFields(k,r).map(plain).join('\n');
 return terms.every(t=>text.includes(t)||(/^[\d.-]+[a-z]?$/.test(t)&&/\d/.test(t)&&text.includes(t.replace(/[.-]/g,''))));
}
// Shared by the card view and the table, which redraws it when it is sorted.
export function pagerMarkup(k,n){
 const perPage=pageSize(k),pages=Math.ceil(n/perPage)
 return '<div class="pager"><div class="pager-summary"><small>'+(n?'Mostrando ':'')+(n?(filters.all?1:(filters.page-1)*perPage+1)+'–'+(filters.all?n:Math.min(filters.page*perPage,n))+' de '+n:k==='modules'?'0 módulos':'Sin registros')+'</small>'+pageSizeControl(perPage,maxPageSize(k))+'</div><div class="pager-actions">'+(!filters.all&&filters.page>1?button('Anterior','prev','pager-nav'):'')+(!filters.all&&pages>1?pageNumbers(pages,filters.page).map(i=>i===null?button('…','jumpPage','pager-ellipsis','data-max="'+pages+'" aria-label="Ir a una página (1–'+pages+')" title="Escribe el número de página"'):button(String(i),'page','pager-number '+(i===filters.page?'current':''),'data-number="'+i+'" '+(i===filters.page?'aria-current="page"':''))).join(''):'')+(!filters.all&&filters.page<pages?button('Siguiente','next','pager-nav'):'')+(pages>1?button((filters.all?'Ver por páginas':'Ver todos')+' <span class="pager-chevron '+(filters.all?'up':'')+'" aria-hidden="true"></span>','all','pager-all'):'')+'</div>'+(!n&&k==='modules'?'<small class="catalog-module-note">Sesiones semanales y profesorado de cada módulo</small>':'')+'</div>'
}
export function catalogPage(){
 const k=ctx.page,f=filters,d=data(),cols=heads[k];if(k==='teachers'&&f.order==='name')f.order='given_name'
 const opt=k==='cycles'?categories.map(c=>[c,c]):d.cycles.map(c=>[c.id,c.name])
 let rows=d[k].filter(r=>matchesSearch(k,r,f.q)&&matchesFacets(k,r,d))
 const sortValue=(r,key)=>k==='teachers'&&key==='teaching'?teacherModules(r.id).length:key==='linked'?(k==='cycles'?links('cycle',r.id,'module').length:links('module',r.id,'cycle').map(i=>get('cycles',i).name).join(' ')):key==='groupyear'?studentGroups(r).map(g=>g.year).join(' '):key==='cohort'?studentGroups(r).map(studentSummary).join(' '):key==='teacher'?moduleTeachers(r.id).map(id=>get('teachers',id).name).join(' '):key==='year'&&k==='modules'?moduleYears(r.id):r[key]
 const compare=key=>(a,b)=>String(sortValue(a,key)??'').localeCompare(String(sortValue(b,key)??''),'es',{numeric:true});
 rows.sort((a,b)=>compare(f.order)(a,b)*(f.desc?-1:1))
 const perPage=pageSize(k);const n=rows.length,pages=Math.ceil(n/perPage);f.page=Math.max(1,Math.min(f.page,pages));if(pages<=1)f.all=false
 const cards=catalogMode(k)==='cards',tabular=!cards&&n>0
 // DataTables sorts by these positions, so the order matches the card view and the masked DNI is not exposed.
 const ranks=tabular?Object.fromEntries(cols.map(([key])=>[key,new Map([...rows].sort(compare(key)).map((r,i)=>[r.id,String(i).padStart(6,'0')]))])):{}
 if(!f.all&&!tabular)rows=rows.slice((f.page-1)*perPage,f.page*perPage)
 const create=button('＋ Crear '+singular[k],'add','btn-primary create')
 const metrics='<div class="metrics"><div class="metric"><span class="eyebrow">'+names[k]+' registrados</span><b>'+d[k].length+'</b><small>En los ciclos de informática</small></div><div class="metric"><span class="eyebrow">'+(k==='cycles'?'Módulos':'Ciclos formativos')+'</span><b>'+(k==='cycles'?d.modules.length:d.cycles.length)+'</b><small>'+h(d.cycles.map(c=>c.abbr||c.code).join(', '))+'</small></div></div>'
 const heading='<div class="bar"><div><span class="eyebrow">'+(k==='students'?'Alumnado':k==='teachers'?'Profesorado':k==='cycles'?'Oferta académica':'Plan de estudios')+'</span><h1>Gestión de '+names[k].toLowerCase()+'</h1><p>'+({teachers:'Consulta y organiza el profesorado y los módulos que imparte.',students:'Consulta y organiza los estudiantes de los ciclos de informática.',modules:'Administra los módulos y los ciclos a los que están asociados.',cycles:'Organiza la oferta formativa y sus datos principales.'}[k])+'</p></div>'+(!['students','teachers'].includes(k)?'<div class="desktoponly">'+create+'</div>':'')+'</div>'
 const tools='<div class="tools"><div class="me-auto"><h2>'+names[k]+'</h2><small>'+n+' '+(k==='cycles'?'ciclos':k==='modules'?'módulos':d[k].length&&!n?'resultados':'registros')+'</small></div><div class="catalog-view-toggle">'+button(icon(cards?'table-off':'table-on')+'Tabla','table','toggle '+(!cards?'on':''))+button(icon(cards?'cards-on':'cards-off')+'Tarjetas','cards','toggle '+(cards?'on':''))+'</div>'+filterMarkup(k,d)+'<input id="query" class="form-control" aria-label="Buscar" placeholder="'+(k==='modules'?'Buscar módulo, código, profesor o ciclo':k==='teachers'?'Buscar por DNI, nombre o módulo':k==='students'?'Buscar por DNI, nombre, correo o ciclo':'Buscar por nombre, siglas o código')+'" value="'+h(f.q)+'">'+(matchMedia('(max-width:991.98px)').matches&&n>0?'<div class="sort-control"><select id="sort" class="form-select" aria-label="Ordenar por">'+options(cols.filter(([key])=>key!=='linked'),f.order)+'</select>'+button(f.desc?'↓':'↑','direction','soft','aria-label="Cambiar orden '+(f.desc?'descendente':'ascendente')+'"')+'</div>':'')+'</div>'
 const moduleCard=r=>'<article class="record module-record"><header>'+badge(r.weekly+' sesiones/sem.')+badge(moduleYears(r.id)||r.year+'º')+'</header><div class="module-card-copy"><h3>'+h(r.name)+'</h3><small>'+h(r.code)+'</small></div>'+teacherAssignment(r,true)+'<div class="cycle-modules"><strong>Ciclos formativos</strong>'+button(links('module',r.id,'cycle').length+(links('module',r.id,'cycle').length===1?' ciclo':' ciclos'),'linked','btn-light','data-id="'+r.id+'"')+'</div><div class="actions">'+actionButtons(r.id)+'</div></article>'
 const teacherCard=r=>'<article class="record teacher-record"><header class="student-head"><span class="avatar">'+h(r.name.slice(0,1)+(r.first_surname||'').slice(0,1))+'</span><div><strong>'+h(r.name)+'</strong><small>DNI · '+cell(r,'dni')+'</small></div></header><div class="cycle-modules"><strong>Módulos que imparte</strong>'+button(teacherModules(r.id).length+(teacherModules(r.id).length===1?' módulo':' módulos'),'linked','btn-light','data-id="'+r.id+'"')+'</div><div class="actions">'+actionButtons(r.id)+'</div></article>'
 const empty=emptyCatalog(k,d[k].length>0,create)
 const showEmptyTable=!rows.length&&!cards&&k==='students'
 const body=!rows.length&&!showEmptyTable?empty:cards?'<div class="cards">'+rows.map(r=>k==='students'?studentCard(r):k==='cycles'?cycleCard(r):k==='teachers'?teacherCard(r):moduleCard(r)).join('')+'</div>':'<div class="tablebox"'+(tabular?' data-rows="'+n+'"':'')+'><table class="table"><thead><tr>'+cols.map(([key,title])=>'<th scope="col" data-col="'+key+'" aria-sort="'+(f.order===key?(f.desc?'descending':'ascending'):'none')+'"><span class="table-heading"><button type="button" class="table-sort" data-key="'+key+'" aria-label="Ordenar por '+title+'"><span>'+title+'</span></button>'+help(title,headerHelp(k,key,title),'tip')+'</span></th>').join('')+'<th scope="col" data-col="actions"><span class="table-heading actions-heading">Acciones</span></th></tr></thead><tbody>'+rows.map(r=>'<tr>'+cols.map(([key])=>'<td data-col="'+key+'"'+(tabular?' data-order="'+ranks[key].get(r.id)+'"':'')+'>'+cell(r,key)+'</td>').join('')+'<td data-col="actions"><div class="actions">'+(k==='cycles'?cycleSchedule(r.id):'')+actionButtons(r.id)+'</div></td></tr>').join('')+(showEmptyTable?'<tr class="empty-table-row"><td colspan="'+(cols.length+1)+'">'+empty+'</td></tr>':'')+'</tbody></table></div>'
 return '<div class="catalog catalog-'+k+(!n?' catalog-is-empty':'')+(!d[k].length?' catalog-no-records':'')+'">'+heading+(['students','teachers'].includes(k)?'':metrics)+(['students','teachers'].includes(k)?'<div class="student-create-row desktoponly">'+create+'</div>':'')+'<section class="panel">'+tools+body+pagerMarkup(k,n)+'</section>'+(k==='cycles'?'<div class="catalog-note">'+icon('modules')+'<span>Los módulos formativos se asociarán a cada ciclo. La información del ciclo también será visible para el alumnado.</span></div>':'')+'<div class="mobileonly catalog-mobile-create">'+create+'</div></div>'
}
export function filterEvent(el,render){
 if(el.id==='page-size'){
  const previous=pageSize(ctx.page),value=Number(el.value);
  if(!validPageSizeInput(el,ctx.page)){el.value=String(previous);pageSizeInput(el);return true}
  if(value===previous&&!filters.all)return true;
  const focused=document.activeElement===el;
  setPageSize(ctx.page,value);filters.page=1;filters.all=false;render();
  if(focused)$('#page-size')?.focus({preventScroll:true});
  return true
 }
 if(!['query','filter','sort'].includes(el.id))return false
 if(el.id==='query')filters.q=el.value
 if(el.id==='filter')filters.filter=el.value
 if(el.id==='sort')filters.order=el.value
 const scrollY=window.scrollY, scrollX=window.scrollX
 const selection=el.id==='query'?[el.selectionStart,el.selectionEnd]:null
 filters.page=1;render()
 // Keep the viewport at the same document position, even when the result set shrinks.
 const shell=$('.shell');if(shell&&scrollY>0){const box=shell.getBoundingClientRect(),top=box.top+window.scrollY;const target=scrollY+innerHeight-top+24;if(box.height<target)shell.style.minHeight=Math.ceil(target)+'px'}
 if(el.id==='query'){const i=$('#query');i.focus({preventScroll:true});if(selection)i.setSelectionRange(...selection)}
 window.scrollTo({top:scrollY,left:scrollX,behavior:'instant'})
 return true
}
export function picker(value){
 return '<div class="two">'+input('color','Color',value,'color')+input('hex','HEX',value,'text','pattern="#[0-9A-Fa-f]{6}" maxlength="7"')+'</div><div class="rgb-fields">'+['R','G','B'].map((name,i)=>input(name,name,parseInt(value.slice(1+i*2,3+i*2),16),'number','min="0" max="255" step="1"')).join('')+'</div>'
}
function legacyColorEvent(el){
 const names=['R','G','B']
 if(!['color','hex',...names].includes(el.name)||!$('#f-hex'))return
 let hex=el.value
 if(names.includes(el.name)){
 const inputs=names.map(n=>$('#f-'+n))
 if(inputs.some(i=>i.value===''||!i.validity.valid))return
 hex='#'+inputs.map(i=>Number(i.value).toString(16).padStart(2,'0')).join('')
 }
 if(!/^#[a-f0-9]{6}$/i.test(hex))return
 $('#f-hex').value=hex.toUpperCase();$('#f-color').value=hex
 names.forEach((name,i)=>{$('#f-'+name).value=parseInt(hex.slice(1+i*2,3+i*2),16)})
 const preview=$('#color-preview')
 if(preview)preview.style.setProperty('--c',hex)
 if($('#color-caption'))$('#color-caption').textContent=hex.toUpperCase()
}

// The draft colour is deliberately not included in FormData until Apply.
const DEFAULT_COLOR='#007BC4'
let hsv=[0,0,0]
function hexToHSV(hex){const [r,g,b]=hex.slice(1).match(/../g).map(x=>parseInt(x,16)/255),max=Math.max(r,g,b),min=Math.min(r,g,b),d=max-min;let hue=0;if(d)hue=60*(max===r?((g-b)/d+6)%6:max===g?(b-r)/d+2:(r-g)/d+4);return [hue,max?d/max:0,max]}
function hsvToHex([h,s,v]){const f=n=>{const k=(n+h/60)%6;return Math.round(255*(v-v*s*Math.max(0,Math.min(k,4-k,1)))).toString(16).padStart(2,'0')};return ('#'+f(5)+f(3)+f(1)).toUpperCase()}
function paintDraft(hex=hsvToHex(hsv)){const pop=$('#cycle-color-pop');if(!pop)return;pop.style.setProperty('--hue',hsv[0]);pop.style.setProperty('--draft',hex);$('#color-hue').value=hsv[0];$('#color-cursor').style.left=(hsv[1]*100)+'%';$('#color-cursor').style.top=((1-hsv[2])*100)+'%';$('#draft-hex').value=hex.slice(1);['r','g','b'].forEach((x,i)=>$('#draft-'+x).value=parseInt(hex.slice(1+2*i,3+2*i),16));$('#color-apply').disabled=false}
function positionColor(){const pop=$('#cycle-color-pop'),trigger=$('#cycle-color-trigger'),dialog=$('#dialog');if(!pop?.matches(':popover-open')||!trigger)return;const t=trigger.getBoundingClientRect(),d=dialog.getBoundingClientRect(),w=pop.offsetWidth,ht=pop.offsetHeight;const right=d.right+12,left=d.left-w-12;let x=right+w<=innerWidth-8?right:left>=8?left:Math.max(8,Math.min(t.right-w,innerWidth-w-8));let y=Math.max(8,Math.min(t.top-24,innerHeight-ht-8));if(innerWidth<992){x=Math.max(8,(innerWidth-w)/2);y=Math.max(8,Math.min(t.bottom+6,innerHeight-ht-8))}pop.style.left=x+'px';pop.style.top=y+'px'}
function colorPicker(value,abbr){value=(value||DEFAULT_COLOR).toUpperCase();return '<input type="hidden" name="color" id="f-color" value="'+h(value)+'"><button type="button" class="cycle-color-trigger" id="cycle-color-trigger" aria-haspopup="dialog" aria-expanded="false" data-action="openColor"><span id="color-preview" class="dot" style="--c:'+h(value)+'"></span><span id="color-caption">'+(value===DEFAULT_COLOR?'Azul por defecto · Sin color personalizado':h(value))+'</span><span class="association-arrow" aria-hidden="true"></span></button><section id="cycle-color-pop" popover="auto" aria-label="Elegir color del ciclo" role="dialog"><strong>Elegir color del ciclo</strong><div id="color-sv" tabindex="0" role="group" aria-label="Saturación y luminosidad; usa las flechas para ajustar"><span id="color-cursor"></span></div><input id="color-hue" type="range" min="0" max="359" step="1" aria-label="Tono"><div class="color-values"><span class="draft-swatch"></span><label>HEX<div class="hex-box"><span>#</span><input id="draft-hex" maxlength="6" aria-label="HEX" autocomplete="off"></div></label>'+['r','g','b'].map(x=>'<label>'+x.toUpperCase()+'<input id="draft-'+x+'" inputmode="numeric" maxlength="3" aria-label="'+x.toUpperCase()+'"></label>').join('')+'</div><small>Vista previa de la etiqueta</small><span class="draft-abbr" id="draft-abbr">'+h(abbr||'CIC')+'</span><div class="color-buttons"><button type="button" class="btn btn-light" data-action="resetColor">Restablecer azul</button><button type="button" class="btn btn-primary" id="color-apply" data-action="applyColor">Aplicar</button></div></section>'}
// The same colour editor is used by module cards, personal sessions and the planner.
export function studentColorPicker(trigger,m,used,onApply,{admin=false,anchor=trigger,side=false}={}){
 const old=$('#cycle-color-pop');if(old){old.hidePopover?.();old.remove()}
 const host=document.createElement('div');host.innerHTML=colorPicker(m.color,m.short);
 const pop=host.querySelector('#cycle-color-pop');pop.classList.add('student-color-pop');pop.setAttribute('aria-label','Color del módulo '+m.short);pop.querySelector('strong').textContent='Color del módulo '+m.short;
 pop.querySelector('[data-action=resetColor]').textContent=admin?'Restablecer cambios':'Restablecer color';
 if(side){pop.classList.add('session-color-pop');pop.querySelector(':scope > small')?.remove();pop.querySelector('.draft-abbr')?.remove()}
 pop.querySelector('.color-buttons').insertAdjacentHTML('beforebegin','<div class="student-used-colors"><small>'+(admin?'Colores de los otros módulos del grupo':'Colores ya asignados a tus módulos')+' · '+used.length+'</small><div>'+used.map(o=>'<span><i style="--c:'+h(o.color)+'"></i>'+h(o.short)+'</span>').join('')+'</div><small>'+(admin?'El color general se aplica a todas las sesiones del módulo.':'Cada módulo de tu horario necesita un color distinto.')+'</small><div class="student-color-error" role="alert"></div></div>');
 document.body.append(pop);hsv=hexToHSV(m.color);paintDraft(m.color);
 function cleanup(){trigger.setAttribute('aria-expanded','false');window.removeEventListener('resize',place);window.removeEventListener('scroll',place,true);pop.remove()}
 function place(){if(!pop.isConnected)return;if(!anchor.isConnected||!trigger.isConnected){cleanup();return}const r=anchor.getBoundingClientRect(),w=pop.offsetWidth,ht=pop.offsetHeight;let x=r.right-w,y=r.bottom+6;if(side&&innerWidth>=768){if(r.right+w+10<=innerWidth-8){x=r.right+10;y=r.top}else if(r.left-w-10>=8){x=r.left-w-10;y=r.top}else{x=r.right-w;y=r.bottom+6}}if(innerWidth<768)x=(innerWidth-w)/2;pop.style.left=Math.max(8,Math.min(x,innerWidth-w-8))+'px';pop.style.top=Math.max(8,Math.min(y,innerHeight-ht-8))+'px'}
 pop.querySelector('[data-action=resetColor]').addEventListener('click',e=>{e.stopPropagation();hsv=hexToHSV(m.base_color);paintDraft(m.base_color)});
 pop.querySelector('[data-action=applyColor]').addEventListener('click',async e=>{e.stopPropagation();const b=e.currentTarget;b.disabled=true;try{await onApply('#'+pop.querySelector('#draft-hex').value.toUpperCase());cleanup()}catch(err){pop.querySelector('.student-color-error').textContent=err.message;b.disabled=false;place()}});
 pop.addEventListener('toggle',e=>{if(e.newState==='closed')cleanup()});pop.showPopover();trigger.setAttribute('aria-expanded','true');place();window.addEventListener('resize',place);window.addEventListener('scroll',place,true);
}
export function colorEvent(el){if(!el.closest('#cycle-color-pop')){legacyColorEvent(el);return;}if(el.id==='color-hue'){hsv[0]=Number(el.value);paintDraft();return}if(!el.id.startsWith('draft-'))return;let hex;if(el.id==='draft-hex'){hex='#'+el.value.trim();if(!/^#[0-9a-f]{6}$/i.test(hex)){$('#color-apply').disabled=true;return}}else{const vals=['r','g','b'].map(x=>$('#draft-'+x).value.trim());if(vals.some(x=>!/^\d{1,3}$/.test(x)||Number(x)>255)){$('#color-apply').disabled=true;return}hex='#'+vals.map(x=>Number(x).toString(16).padStart(2,'0')).join('')}hsv=hexToHSV(hex);paintDraft(hex.toUpperCase())}
function chooseColorPoint(e){const sv=$('#color-sv');if(!sv)return;const rect=sv.getBoundingClientRect();hsv[1]=Math.max(0,Math.min(1,(e.clientX-rect.left)/rect.width));hsv[2]=1-Math.max(0,Math.min(1,(e.clientY-rect.top)/rect.height));paintDraft()}
globalThis.document?.addEventListener('pointerdown',e=>{const sv=e.target.closest('#color-sv');if(sv){sv.setPointerCapture(e.pointerId);chooseColorPoint(e)}})
globalThis.document?.addEventListener('pointermove',e=>{const sv=e.target.closest('#color-sv');if(sv?.hasPointerCapture(e.pointerId))chooseColorPoint(e)})
globalThis.document?.addEventListener('keydown',e=>{if(e.target.closest('#cycle-color-pop')&&e.target.matches('input:not([type=range])')&&e.key==='Enter'){e.preventDefault();if(!$('#color-apply').disabled)$('#color-apply').click();return}if(e.target.id!=='color-sv'||!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;e.preventDefault();if(e.key==='ArrowLeft'||e.key==='ArrowRight')hsv[1]=Math.max(0,Math.min(1,hsv[1]+(e.key==='ArrowLeft'?-.02:.02)));else hsv[2]=Math.max(0,Math.min(1,hsv[2]+(e.key==='ArrowDown'?-.02:.02)));paintDraft()})
globalThis.document?.addEventListener('toggle',e=>{if(e.target.id==='cycle-color-pop'){$('#cycle-color-trigger')?.setAttribute('aria-expanded',String(e.newState==='open'));if(e.newState==='open')positionColor()}},true)
globalThis.window?.addEventListener('resize',positionColor);globalThis.document?.addEventListener('scroll',positionColor,true)
function jumpPage(el,render){
 const max=Number(el.dataset.max),input=document.createElement('input');
 input.type='text';input.inputMode='numeric';input.autocomplete='off';input.className='pager-jump';input.placeholder='…';input.setAttribute('aria-label','Número de página, del 1 al '+max);input.title='Pulsa Intro para ir a la página';
 el.replaceWith(input);input.focus();let finished=false;
 function finish(commit){if(finished)return;finished=true;const raw=input.value.trim(),n=Number(raw);if(commit&&/^\d+$/.test(raw)&&Number.isSafeInteger(n)&&n>=1&&n<=max){filters.page=n;render()}else{input.replaceWith(el)}}
 input.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key==='Escape'){e.preventDefault();finish(e.key==='Enter')}});
 input.addEventListener('blur',()=>finish(true));
 input.addEventListener('input',()=>{input.value=input.value.replace(/[^0-9]/g,'');input.setAttribute('aria-invalid',String(!!input.value&&(Number(input.value)<1||Number(input.value)>max))) });
}
function deletionDescription(k,r,d){
 const name=k==='students'?r.name+' '+r.surname:r.name;
 if(k==='students')return 'Se eliminará definitivamente la cuenta de '+name+', su DNI, correo, matrículas, preferencias y acceso. No se modificarán los horarios del centro. Esta acción no se puede deshacer.';
 if(k==='modules')return 'Se eliminará «'+name+'» de todos los ciclos, matrículas y horarios donde figure. Las demás sesiones se conservarán. Esta acción no se puede deshacer.';
 const ids=new Set(d.cohorts.filter(g=>g.cycle===r.id).map(g=>g.id));
 const affected=d.students.filter(u=>studentMemberships(u).some(m=>ids.has(m.cohort)));
 const exclusive=affected.filter(u=>studentMemberships(u).every(m=>ids.has(m.cohort))).length;
 const sharedStudents=affected.length-exclusive;
 const linked=d.links.filter(l=>l.cycle===r.id);
 const exclusiveModules=linked.filter(l=>!d.links.some(o=>o.module===l.module&&o.cycle!==r.id)).length;
 const plans=d.plans.filter(p=>ids.has(p.cohort));
 return ['Vas a eliminar '+name+' ('+r.abbr+').',{warn:'Esta acción puede afectar a los módulos asociados.'},'Comprueba su relación antes de continuar.','Se eliminará el ciclo «'+name+'», '+ids.size+' grupos, '+plans.length+' horarios, '+exclusive+' cuentas de alumnos sin otra matrícula y '+exclusiveModules+' módulos exclusivos. '+sharedStudents+' alumnos con otras matrículas conservarán su cuenta y '+(linked.length-exclusiveModules)+' módulos compartidos se conservarán en sus otros ciclos. Esta acción no se puede deshacer.'];
}
export async function catalogClick(action,el,render){
 const k=ctx.page,d=data(),id=Number(el.dataset.id),r=get(k,id)
 if(action==='transferTeacher'){
 const mid=Number(el.dataset.module||id),m=get('modules',mid),owner=moduleTeachers(mid)[0]||m.teacher||null;
 const replacements=d.teachers.filter(t=>t.id!==owner);dismissLinked();
 if(!m.id)return;
 if(!replacements.length){modal('Cambiar profesor','<p>No hay otro profesor disponible. Registra primero el nuevo docente desde Profesores, sin asignarle este módulo.</p><div class="actions">'+button('Cerrar','close','btn-primary')+'</div>');return}
 const title=owner?'Cambiar profesor':'Asignar profesor';
 modal(title,'<div class="transfer-form"><p class="form-intro">'+h(m.name+' · '+m.code)+'</p><div class="profile-field"><span class="profile-label">Profesor actual</span><div class="profile-value">'+h(owner?get('teachers',owner).name:'Sin asignar')+'</div></div>'+select('teacher','Nuevo profesor', [['','Selecciona un profesor'],...replacements.map(t=>[t.id,t.name])],'')+'<div class="hint teacher-transfer-note"><span class="context-info" aria-hidden="true">i</span><span>Se conservarán las sesiones, las aulas y las horas del borrador y de la última publicación. Si el docente tiene sesiones coincidentes, no se realizará ningún cambio.</span></div></div>',async f=>{await api('transferTeacher',{module:mid,from_teacher:owner,teacher:Number(f.elements.teacher.value)});close();render();resultBox('Profesor actualizado','La asignación se ha actualizado sin eliminar sesiones ni retirar horarios publicados.')},title,false);return
 }
 if(action==='viewRecord'&&k!=='students'&&r.id&&['teachers','cycles','modules'].includes(k)){
 const value=(label,v)=>'<div class="profile-field"><span class="profile-label">'+h(label)+'</span><div class="profile-value">'+h(v??'—')+'</div></div>';
 const list=(label,items)=>'<section class="readonly-membership"><h3>'+h(label)+'</h3>'+(items.map(([name,meta])=>'<div class="readonly-module">'+h(name)+' <small>'+h(meta)+'</small></div>').join('')||'<p class="muted">Sin asociaciones.</p>')+'</section>';
 let content='';
 if(k==='teachers')content='<div class="two">'+value('DNI',r.dni)+value('Nombre',r.given_name||r.name)+value('Primer apellido',r.first_surname)+value('Segundo apellido',r.second_surname||'—')+'</div>'+list('Módulos que imparte',teacherModules(id).map(mid=>{const m=get('modules',mid);return [m.name,m.code+' · '+moduleYears(mid)]}));
 if(k==='cycles')content='<div class="two">'+value('Nombre',r.name)+value('Código',r.code)+value('Siglas',r.abbr)+value('Categoría',r.category)+value('Duración',r.duration_years+(r.duration_years===1?' curso':' cursos'))+value('Modalidades',cycleModes(id).join(' / '))+'</div>'+value('Descripción',r.description||'—')+list('Grupos y turnos',[...new Set(d.cohorts.filter(g=>g.cycle===id).map(g=>studentGroupLabel(g)+' · '+g.turn_name))].map(x=>[x,'']))+list('Módulos asociados',links('cycle',id,'module').map(mid=>{const m=get('modules',mid);return [m.name,m.code+' · '+linkYear(mid,id)+'º']}));
 if(k==='modules')content='<div class="two">'+value('Nombre',r.name)+value('Código',r.code)+value('Sesiones semanales',r.weekly)+value('Profesor asignado',moduleTeachers(id).map(t=>get('teachers',t).name).join(' / ')||'Sin asignar')+'</div>'+list('Ciclos formativos',links('module',id,'cycle').map(cid=>{const c=get('cycles',cid);return [c.name,c.code+' · '+linkYear(id,cid)+'º']}));
 modal('Ver '+singular[k],'<p>Consulta los datos y las asociaciones. Esta vista es de solo lectura.</p>'+content+'<div class="actions mt-3">'+button('Cerrar','close','btn-primary')+'</div>');return
 }
 if(action==='viewRecord'&&k==='students'&&r.id){
 const value=(label,v)=>'<div class="profile-field"><span class="profile-label">'+h(label)+'</span><div class="profile-value">'+h(v||'—')+'</div></div>';
 const enroll=d.enrollments.filter(e=>e.student===id);
 const memberships=studentMemberships(r).map(m=>{const g=get('cohorts',m.cohort),c=get('cycles',g.cycle);const mods=enroll.filter(e=>get('cohorts',e.cohort).cycle===g.cycle);return '<section class="readonly-membership"><h3>'+h(c.name)+'</h3><div class="two">'+value('Curso',g.year+'º')+value('Grupo',studentGroupLabel(g))+value('Turno',g.turn_name)+value('Modalidad',g.modality)+'</div><h4>Módulos matriculados</h4>'+(mods.map(e=>{const mod=get('modules',e.module);return '<div class="readonly-module">'+h(mod.name)+' <small>'+h(mod.code+' · '+get('cohorts',e.cohort).year+'º')+'</small></div>'}).join('')||'<p class="muted">Sin módulos matriculados.</p>')+'</section>'}).join('');
 modal('Ver alumno','<p>Consulta los datos y las matrículas. Esta vista es de solo lectura.</p><div class="two">'+value('DNI',r.dni)+value('Nombre',r.name)+value('Primer apellido',r.first_surname||r.surname)+value('Segundo apellido',r.second_surname)+value('Correo electrónico',r.email)+'</div>'+memberships+'<div class="actions mt-3">'+button('Cerrar','close','btn-primary')+'</div>');return
 }
 if(action==='facetMenu'){showFacet(el.dataset.facet);return}
 if(action==='facetValue'){const key=el.dataset.facet,value=el.dataset.value,current=filters.facets[key]||[];filters.facets[key]=current.includes(value)?current.filter(v=>v!==value):[...current,value];filters.page=1;filters.all=false;render();const details=$('.catalog-filter');if(details){details.open=true;showFacet(key);[...details.querySelectorAll('.facet-value')].find(b=>b.dataset.facet===key&&b.dataset.value===value)?.focus({preventScroll:true})}return}
 if(action==='clearFilters'){filters.facets={};filters.page=1;filters.all=false;render();return}
 if(action==='resetStudent'){const student=get('students',id);confirmBox('Restablecer contraseña','El alumno recibirá nuevas credenciales temporales por correo y deberá cambiar la contraseña para acceder.',async()=>{await api('resetStudent',{id});close();render();resultBox('Credenciales restablecidas','Se ha enviado el correo informativo al alumno.','student')},'Restablecer',true);return}
 if(action==='openColor'){const pop=$('#cycle-color-pop');if(pop.matches(':popover-open')){pop.hidePopover();return}const value=$('#f-color').value;hsv=hexToHSV(value);paintDraft(value);const name=$('#f-name')?.value.trim();$('#draft-abbr').textContent=$('[name=abbr]')?.value||(name?name.split(/\s+/).filter(w=>w.length>2).map(w=>w[0]).join('').toUpperCase().slice(0,6):'CIC');pop.showPopover();positionColor();return}
 if(action==='resetColor'){hsv=hexToHSV(DEFAULT_COLOR);paintDraft(DEFAULT_COLOR);return}
 if(action==='applyColor'){const hex='#'+$('#draft-hex').value.toUpperCase();if(!/^#[0-9A-F]{6}$/.test(hex))return;$('#f-color').value=hex;$('#color-preview').style.setProperty('--c',hex);$('#color-caption').textContent=hex===DEFAULT_COLOR?'Azul por defecto · Sin color personalizado':hex;$('#cycle-color-pop').hidePopover();return}
 if(action==='jumpPage'){jumpPage(el,render);return}
 if(action==='direction'){filters.desc=!filters.desc;filters.page=1;render();return}
 if(['page','all','next','prev','cards','table'].includes(action)){
 if(action==='page')filters.page=Number(el.dataset.number)
 if(action==='all')filters.all=!filters.all
 if(action==='next')filters.page++
 if(action==='prev')filters.page--
 if(action==='table'||action==='cards')setCatalogMode(k,action)
 render();return
 }
 if(action==='groups'){
 const panel=(kind,label,rows)=>'<section class="structure-panel"><header><h3>'+label+'</h3>'+badge(rows.length)+'</header><div class="resource-list">'+(rows.map(g=>'<div class="resource-row"><span>'+h(kind==='group'?'Grupo '+g.name:g.name)+'</span><div class="actions">'+button(icon('edit'),'editStructure','soft compact','data-id="'+id+'" data-kind="'+kind+'" data-key="'+g.id+'" aria-label="Editar '+h(g.name)+'"')+button(icon('delete'),'deleteStructure','danger compact','data-id="'+id+'" data-kind="'+kind+'" data-key="'+g.id+'" aria-label="Eliminar '+h(g.name)+'"')+'</div></div>').join('')||'<p class="structure-empty">No hay '+label.toLowerCase()+' todavía.</p>')+'</div>'+button('＋ Añadir '+(kind==='group'?'grupo':'turno'),'addStructure','soft resource-add','data-id="'+id+'" data-kind="'+kind+'"')+'</section>';
 modal('Grupos y turnos de '+r.abbr,'<div class="structure-grid">'+panel('group','Grupos',d.groups.filter(g=>g.cycle===id))+panel('turn','Turnos',d.turns.filter(g=>g.cycle===id))+'</div>');return
 }
 if(['addStructure','editStructure','deleteStructure'].includes(action)){
 const cycle=id,kind=el.dataset.kind,key=Number(el.dataset.key)||null,g=get(kind==='group'?'groups':'turns',key),word=kind==='group'?'grupo':'turno';
 const back=()=>{render();catalogClick('groups',{dataset:{id:cycle}},render)};
 if(action==='deleteStructure'){confirmBox('Eliminar '+word,'Se eliminará '+g.name+'. Se eliminarán las sesiones vinculadas. Si tiene alumnos matriculados, cambia sus matrículas primero.',async()=>{await api('cycleStructure',{kind,cycle,id:key,delete:true});back()},'Eliminar');return}
 modal((key?'Editar ':'Añadir ')+word,input('name','Nombre del '+word,g.name||'','text','maxlength="48" placeholder="Ej. '+(kind==='group'?'C':'Noche')+'"'),async f=>{await api('cycleStructure',{kind,cycle,id:key,...formData(f)});if(key){back();return}render();resultBox((kind==='group'?'Grupo añadido':'Turno añadido')+' correctamente','El '+word+' ya figura en el ciclo.','cycle')},key?'Guardar cambios':'Añadir '+word);return
 }
 if(action==='linked'&&ctx.page==='modules'){
 const old=$('#associated-popup');if(old){const same=old.dataset.id===String(id);dismissLinked();if(same)return}
 const cs=links('module',id,'cycle').map(i=>get('cycles',i)),pop=document.createElement('section');pop.id='associated-popup';pop.className='linked-popup';pop.dataset.id=id;pop.setAttribute('aria-label','Ciclos formativos');pop.innerHTML='<header><div><strong>Ciclos formativos</strong><small>'+h(r.name)+' · '+cs.length+' ciclos</small></div>'+button('<span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span>','dismissLinked','popup-close','aria-label="Cerrar"')+'</header><div class="linked-rows">'+cs.map(c=>'<div class="linked-row"><span>'+h(c.abbr+' · '+c.name)+' <small>· '+h(c.code+' · '+linkYear(id,c.id)+'º curso')+'</small></span>'+button('<span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span>','unlinkCycle','danger compact','data-id="'+id+'" data-cycle="'+c.id+'" aria-label="Desvincular '+h(c.name)+'" '+(cs.length<=1?'disabled title="El módulo debe pertenecer al menos a un ciclo"':''))+'</div>').join('')+'</div>'+button('＋ Añadir ciclo','edit','btn-primary','data-id="'+id+'"')+'<div class="popup-feedback" role="alert" hidden></div>';document.body.append(pop);anchorLinked(pop,el);return;
 }
 if(action==='unlinkCycle'){const pop=$('#associated-popup'),cycles=links('module',id,'cycle').filter(c=>c!==Number(el.dataset.cycle));if(!cycles.length)return;el.disabled=true;try{await api('modules',{...r,cycles,association_years:Object.fromEntries(cycles.map(c=>[c,linkYear(id,c)]))});dismissLinked();render();const target=$('[data-action=linked][data-id="'+id+'"]');if(target)catalogClick('linked',target,render)}catch(e){const feedback=pop?.querySelector('.popup-feedback');if(feedback){feedback.textContent=e.message;feedback.hidden=false;}el.disabled=false;}return;}
 if(action==='linked'&&ctx.page==='teachers'){const old=$('#associated-popup');if(old&&old.dataset.id===String(id)){dismissLinked();return;}
  const r=get('teachers',id),ms=teacherModules(id).map(mid=>get('modules',mid));dismissLinked();const pop=document.createElement('section');pop.id='associated-popup';pop.className='linked-popup';pop.dataset.id=id;pop.setAttribute('aria-label','Módulos que imparte');pop.innerHTML='<header><div><strong>Módulos que imparte</strong><small>'+h(r.name)+' · '+ms.length+' módulos</small></div>'+button('<span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span>','dismissLinked','popup-close','aria-label="Cerrar"')+'</header><div class="linked-rows">'+ms.map(m=>'<div class="linked-row"><span>'+h(m.name)+' <small>· '+h(m.code)+'</small></span><div class="teacher-linked-actions">'+button('Cambiar profesor','transferTeacher','soft compact','data-id="'+id+'" data-module="'+m.id+'"')+button('<span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span>','unlinkTeacherModule','danger compact','data-id="'+id+'" data-module="'+m.id+'" aria-label="Desvincular '+h(m.name)+'"')+'</div></div>').join('')+'</div>'+button('＋ Añadir módulo','edit','btn-primary','data-id="'+id+'"')+'<div class="popup-feedback" role="alert" hidden></div>';document.body.append(pop);anchorLinked(pop,el);return;
 }
 if(action==='unlinkTeacherModule'){
 const mid=Number(el.dataset.module),m=get('modules',mid);dismissLinked();
 confirmBox('Desvincular módulo','Se eliminarán las sesiones de «'+m.name+'» con este profesor. Si forman parte de un horario publicado, se retirará la publicación completa de ese grupo hasta que se complete y publique de nuevo. Para conservar las sesiones, usa Cambiar profesor.',async()=>{await api('teachers',{id,name:r.given_name,first_surname:r.first_surname,second_surname:r.second_surname,dni:r.dni,modules:teacherModules(id).filter(x=>x!==mid)});close();render()},'Desvincular',true);return;
 }
 if(action==='linked'){
 const old=$('#associated-popup');if(old){const same=old.dataset.id===String(id);dismissLinked();if(same)return}
 const ms=links('cycle',id,'module').map(i=>get('modules',i)),pop=document.createElement('section');pop.id='associated-popup';pop.className='linked-popup';pop.dataset.id=id;pop.setAttribute('aria-label','Módulos asociados · '+r.abbr)
 pop.innerHTML='<header><div><strong>Módulos asociados · '+h(r.abbr)+'</strong><small>'+ms.length+' módulos vinculados a este ciclo</small></div>'+button('<span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span>','dismissLinked','popup-close','aria-label="Cerrar módulos asociados"')+'</header><div class="linked-rows">'+ms.map(m=>'<div class="linked-row"><span>'+h(m.name)+' <small>· '+h(m.code+' · '+linkYear(m.id,id)+'º curso')+'</small></span>'+button('<span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span>','unlinkModule','danger compact','data-id="'+id+'" data-module="'+m.id+'" aria-label="Desvincular '+h(m.name)+'"')+'</div>').join('')+'</div>'+button('＋ Añadir módulo','edit','btn-primary','data-id="'+id+'"')+'<div class="popup-feedback" role="alert" aria-live="assertive" hidden></div>'
 document.body.append(pop);anchorLinked(pop,el);return
 }
 if(action==='dismissLinked'){dismissLinked();return}
 if(action==='unlinkModule'){
 const pop=$('#associated-popup'),module=Number(el.dataset.module);el.disabled=true;if(pop){const feedback=pop.querySelector('.popup-feedback');feedback.hidden=true;feedback.textContent=''}
 api('cycles',{...r,modules:links('cycle',id,'module').filter(i=>i!==module)}).then(()=>{dismissLinked();render();const target=$('[data-action=linked][data-id="'+id+'"]');if(target)catalogClick('linked',target,render)}).catch(e=>{if(pop){const feedback=pop.querySelector('.popup-feedback');feedback.textContent=e.message;feedback.hidden=false;el.disabled=false;feedback.scrollTop=0}});return
 }
 if(action==='delete'){const name=k==='students'?r.name+' '+r.surname:r.name;confirmBox(k==='cycles'?'Eliminar ciclo formativo':'Eliminar '+singular[k],k==='teachers'?'Se eliminará el profesor «'+name+'» y sus asociaciones. También se eliminarán sus sesiones de los horarios. Las publicaciones completas que dependan de esas sesiones dejarán de estar disponibles para el alumnado hasta que se publiquen de nuevo. Si vas a sustituirlo, cambia primero el profesor de sus módulos.':deletionDescription(k,r,d),async()=>{await api(k,{id,delete:true,confirmed:true});close();render();if(k==='students')resultBox('Alumno eliminado correctamente',name+' se ha eliminado del listado.','student');else if(k==='teachers')resultBox('Profesor eliminado correctamente',name+' se ha eliminado del profesorado.');else if(k==='cycles')resultBox('Ciclo eliminado correctamente','El ciclo '+r.abbr+' se ha eliminado del catálogo.','cycle');else resultBox('Módulo eliminado correctamente','El módulo «'+name+'» ha sido eliminado.','module','Eliminación completada')},k==='cycles'?'Eliminar ciclo':'Eliminar');return}
 if(!['edit','add'].includes(action))return
 dismissLinked()
 if(k==='modules'&&!d.cycles.length){modal('No hay ciclos disponibles','<p>Para crear un módulo, primero debes registrar al menos un ciclo formativo.</p><div class="actions result-actions">'+button('Cancelar','close')+button('＋ Crear ciclo','goCreateCycle','btn-primary')+'</div>');return}
 let body=input('name','Nombre',r.name)
 const pairs=(rows)=>rows.map(x=>[x.id,x.code+' · '+x.name])
 const association=(key,rows,selected)=>{const isCycles=key==='cycles';return '<div class="association-picker" data-kind="'+key+'">'+(isCycles?helpLabel('Ciclos formativos'):'')+'<details class="association-details"><summary><span class="association-summary">'+(isCycles?'Selecciona uno o varios ciclos':'Añadir módulos existentes')+'</span><span class="association-indicators" aria-hidden="true"><span class="association-tick"><svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9l3.2 3.2L14 5.5"/></svg></span><span class="association-arrow"></span></span></summary><div class="association-options" popover="manual">'+(rows.map(x=>{const chosen=selected.includes(x.id),year=isCycles?linkYear(id,x.id):linkYear(x.id,id),max=isCycles?x.duration_years:(r.duration_years||2);return '<div class="association-year-row"><label class="association-option"><input type="checkbox" class="form-check-input" name="'+key+'" value="'+x.id+'" data-short="'+h(isCycles?x.abbr:x.name)+'" data-full="'+h(isCycles?x.abbr+' · '+x.name:x.name)+'" data-meta="'+h(x.code+(isCycles?' · '+x.category:''))+'" '+(chosen?'checked':'')+'><span><b>'+h(isCycles?x.abbr+' · '+x.name:x.name)+'</b><small>'+h(x.code+(isCycles?' · '+x.category:''))+'</small></span></label><select class="form-select association-year" aria-label="Curso de '+h(x.name)+'" name="association-year-'+x.id+'" '+(chosen?'':'disabled')+'>'+options(Array.from({length:max},(_,i)=>[i+1,(i+1)+'º curso']),Math.min(year,max))+'</select></div>'}).join('')||(isCycles||data().modules.length?'<p class="muted">No hay módulos existentes disponibles.</p>':'<div class="association-empty"><strong>'+icon('modules')+'Todavía no hay módulos creados</strong><p>Puedes crear este ciclo sin asociar módulos y añadirlos después.</p>'+button('Ir a Gestión de módulos','navigate','soft compact','data-page="modules"')+'</div>'))+'</div></details>'+(isCycles?'':'<div class="association-tags"></div>')+'<small class="association-help">Selecciona el curso de cada asociación.</small></div>'}

 if(k==='students'){
 const ms=studentMemberships(r),enrolled=d.enrollments.filter(e=>e.student===id)
 body='<h3>Datos personales</h3><div class="student-fields">'+input('dni','DNI',r.dni,'text','maxlength="9" pattern="[0-9]{8}[A-Za-z]" placeholder="Ej. 00000000T"')+input('name','Nombre',r.name,'text','placeholder="Ej. Lucía"')+input('first_surname','Primer apellido',r.first_surname||r.surname,'text','placeholder="Ej. Fernández"')+input('second_surname','Segundo apellido (opcional)',r.second_surname,'text','placeholder="Ej. Varela"',false)+input('email','Correo electrónico',r.email,'email','placeholder="Ej. nombre@centro.gal"')+studentCyclePicker(ms)+'</div>'
 body+='<fieldset id="enrollments"><legend class="visually-hidden">Matrículas y módulos</legend><div id="module-grid">'+ms.map(m=>studentMembershipFields(get('cycles',get('cohorts',m.cohort).cycle),ms,enrolled)).join('')+(!ms.length?'<p class="muted">Selecciona uno o varios ciclos para ver sus módulos.</p>':'')+'</div></fieldset>';
 }else if(k==='teachers'){
 const chosen=teacherModules(id);const teacherOptions=c=>d.modules.filter(m=>links('module',m.id,'cycle').includes(c.id)).map(m=>{const owner=moduleTeachers(m.id)[0]||m.teacher,unavailable=owner&&owner!==id;const note=unavailable?'Asignado a '+get('teachers',owner).name:'';return '<label class="teacher-module-option" data-search="'+h((m.name+' '+m.code+' '+note).toLocaleLowerCase())+'"><input type="checkbox" class="form-check-input" name="teacher-module" value="'+m.id+'" data-original="'+(chosen.includes(m.id)?'1':'0')+'" '+(chosen.includes(m.id)?'checked':'')+(unavailable?' disabled':'')+'><span class="teacher-module-name">'+h(m.name)+(note?'<small class="teacher-module-owner">'+h(note)+'</small>':'')+'</span><small class="teacher-module-code">'+h(m.code)+'</small></label>'}).join('');body='<h3>Datos personales</h3><div class="student-fields">'+input('dni','DNI',r.dni,'text','maxlength="9" pattern="[0-9]{8}[A-Za-z]" placeholder="Ej. 00000000T"')+input('name','Nombre',r.given_name,'text','placeholder="Ej. Lucía"')+input('first_surname','Primer apellido',r.first_surname,'text','placeholder="Ej. Pérez"')+input('second_surname','Segundo apellido (opcional)',r.second_surname,'text','placeholder="Ej. Varela"',false)+'</div><div class="teacher-associations"><div class="teacher-module-heading"><h3>Módulos que imparte (opcional) '+help('Módulos que imparte')+'</h3><small id="teacher-module-count">'+chosen.length+' módulos seleccionados</small></div><div class="teacher-module-search"><img src="/static/search.svg" alt=""><input type="search" id="teacher-module-search" class="form-control" placeholder="Buscar módulo por nombre o código..." aria-label="Buscar módulo por nombre o código"></div><div class="teacher-module-list">'+(d.cycles.map(c=>{const opts=teacherOptions(c);return opts?'<details class="teacher-cycle"><summary><span class="teacher-cycle-title">'+h(c.abbr+' · '+c.name)+'</span><span class="teacher-cycle-count">'+chosen.filter(mid=>links('module',mid,'cycle').includes(c.id)).length+' / '+links('cycle',c.id,'module').length+'</span><span class="association-arrow"></span></summary><div class="teacher-cycle-modules">'+opts+'</div></details>':''}).join('')||'<p class="muted">No hay módulos registrados.</p>')+'</div><small>Puedes guardar el profesor sin asignarle ningún módulo.</small></div><div class="teacher-removal-warning" hidden><p>Al retirar módulos sin sustituir al profesor se eliminarán sus sesiones. Si estaban publicadas, se retirará el horario publicado completo del grupo hasta que se publique de nuevo. Para conservarlo, utiliza «Cambiar profesor» en Módulos.</p><label><input type="checkbox" class="form-check-input" name="confirm_teacher_removal" disabled> Entiendo las consecuencias de desvincular.</label></div>';


 }else{

 if(k==='cycles'){
  const bound=links('cycle',id,'module')
  const code=input('code','Código *',r.code,'text','maxlength="25" placeholder="Ej. '+(k==='cycles'?'D3IFC000300':'MP0615')+'"').replace('</button></span>','</button><a class="xunta-link" href="https://www.edu.xunta.gal/fp/ciclos" target="_blank" rel="noopener">Anexo Xunta ↗</a></span>')
  body='<div class="cycle-form"><div class="cycle-intro"><p>Los ciclos definen la oferta formativa del centro.</p><p>'+(id?'También puedes asociar módulos existentes a este ciclo.':'Puedes asociar módulos existentes ahora o más adelante.')+'</p></div><div class="cycle-name-code">'+input('name','Nombre',r.name,'text','placeholder="Ej. Desarrollo de Aplicaciones Web"')+code+'</div>'+'<input type="hidden" name="abbr" value="'+h(r.abbr||'')+'">'+'<div class="field">'+helpLabel('Descripción','description')+'<textarea class="form-control" id="description" name="description" '+(!id||r.description?'required':'')+' maxlength="500" placeholder="Ej. Desarrollo de aplicaciones web">'+h(r.description)+'</textarea></div><div class="two">'+select('duration_years','Duración',[['','Selecciona una duración'],[1,'1 año'],[2,'2 años']],r.duration_years||'')+select('category','Categoría *',[['','Selecciona una categoría'],...categories.map(c=>[c,c])],r.category||'')+'</div><div class="cycle-modalities">'+helpLabel('Modalidad')+modalityNames.map(mode=>'<label class="facet-option"><input type="checkbox" class="form-check-input" name="modalities" value="'+h(mode)+'" '+((id?cycleModes(id):[]).includes(mode)?'checked':'')+'> '+h(mode)+'</label>').join('')+'</div>'+(!id?'<section class="initial-cycle-structure"><h3>Grupos y turnos</h3><p>Define el primer grupo y turno del ciclo. Podrás añadir más después.</p><div class="two">'+input('initial_group','Nombre del grupo','','text','maxlength="48" placeholder="Ej. A"')+input('initial_turn','Nombre del turno','','text','maxlength="48" placeholder="Ej. Mañana"')+'</div></section>':'')+helpLabel('Color (opcional)','cycle-color-trigger')+colorPicker(r.color,r.abbr)+'<small>Se aplica a la etiqueta de siglas del ciclo en tablas y tarjetas.</small><div class="linked-heading"><b>Módulos asociados '+help('Módulos asociados')+'</b><small id="linked-count">'+bound.length+' módulos vinculados</small></div>'+association('modules',d.modules,bound)+'<small>Opcional: podrás vincular módulos existentes más adelante.</small></div>'
 }
 else {
 const code=input('code','Código *',r.code,'text','maxlength="25" placeholder="Ej. '+(k==='cycles'?'D3IFC000300':'MP0615')+'"').replace('</button></span>','</button><a class="xunta-link" href="https://www.edu.xunta.gal/fp/ciclos" target="_blank" rel="noopener">Anexo Xunta ↗</a></span>')
 const cyclePicker=association('cycles',d.cycles,links('module',id,'cycle'))
 const core='<div class="cycle-name-code">'+input('name','Nombre',r.name,'text','placeholder="Ej. Programación"')+code+'</div><fieldset id="module-fields">'+input('weekly','Sesiones semanales',r.weekly||'','number','min="1" max="40" placeholder="Ej. 6"')+'</fieldset>'
 body='<div class="module-form"><p class="form-intro">'+(id?'Asocia el módulo a uno o varios ciclos. Puedes sustituir al docente desde la acción Cambiar profesor en el listado.':'Selecciona primero uno o varios ciclos para continuar.')+'</p>'+(id?core+cyclePicker:cyclePicker+core)+'<input type="hidden" name="year" value="'+h(r.year||1)+'"><input type="hidden" name="color" value="'+h(r.color||'#007bc4')+'"></div>' 
 }

 }
 modal((id?'Editar ':'Crear ')+singular[k]+(k==='cycles'?' formativo':''),body,async f=>{
 const v=formData(f);if(id)v.id=id
 if(k==='students'){v.memberships=readMemberships(f);v.enrollments=readEnrollments(f)}
 else if(k==='teachers'){v.modules=[...new Set(new FormData(f).getAll('teacher-module').map(Number))]}
 else{const name=k==='cycles'?'modules':'cycles';v[name]=new FormData(f).getAll(name).map(Number);v.association_years=Object.fromEntries(v[name].map(i=>[i,Number(v['association-year-'+i])]))}
 if(k==='cycles')v.modalities=new FormData(f).getAll('modalities');if(k==='cycles'&&!v.abbr)v.abbr=v.name.trim().split(/\s+/).filter(w=>w.length>2).map(w=>w[0]).join('').toUpperCase()||v.code;await api(k,v);close();render();if(k==='students'){const full=v.name+' '+v.first_surname+(v.second_surname?' '+v.second_surname:'');resultBox(id?'Cambios guardados correctamente':'Alumno creado correctamente',id?'Los datos y la matrícula de '+full+' se han actualizado.':full+' ya figura en el listado de alumnos. Se le ha enviado un correo con las credenciales temporales.','student')}else if(k==='teachers')resultBox(id?'Cambios guardados correctamente':'Profesor creado correctamente',v.name+' '+v.first_surname+' y sus asociaciones se han guardado.');else if(k==='cycles')resultBox(id?'Cambios guardados correctamente':'Ciclo creado correctamente',id?'Se han actualizado los datos de '+v.name+'.':'El ciclo «'+v.name+'» se ha añadido al catálogo.','cycle');else resultBox(id?'Cambios guardados correctamente':'Módulo creado correctamente',id?'Los datos del módulo y su asociación se han actualizado.':'El módulo «'+v.name+'» se ha incorporado a '+v.cycles.map(c=>get('cycles',c).abbr).join(', ')+'.','module','Operación completada')
 },id?'Guardar cambios':'Crear '+singular[k]);
 if(k==='students'&&id){const actions=$('#dialog form > .actions:last-child');if(actions){actions.classList.add('student-edit-actions');actions.insertAdjacentHTML('afterbegin',button('Restablecer contraseña','resetStudent','btn-outline-primary','data-id="'+id+'"'));}}
 if(k==='teachers'){const dialog=$('#dialog');dialog.classList.add('teacher-form-dialog');}
}


if(typeof document!=='undefined')document.addEventListener('input',e=>{if(e.target.id!=='teacher-module-search')return;const q=e.target.value.trim().toLocaleLowerCase();for(const section of $$('.teacher-cycle')){let any=false;for(const item of $$('.teacher-module-option',section)){item.hidden=!!q&&!item.dataset.search.includes(q);if(!item.hidden)any=true;}section.hidden=!any;if(q&&any)section.open=true;}});
export function homeChange(el){
 if(el.name==='teacher-module'){for(const i of $$('input[name="teacher-module"]',el.form))if(i.value===el.value)i.checked=el.checked;const count=$('#teacher-module-count');if(count)count.textContent=new Set($$('input[name="teacher-module"]:checked',el.form).map(i=>i.value)).size+' módulos seleccionados';for(const section of $$('.teacher-cycle',el.form)){const total=$$('input[name="teacher-module"]',section).length, selected=$$('input[name="teacher-module"]:checked',section).length;section.querySelector('.teacher-cycle-count').textContent=selected+' / '+total;}return;}

 if(el.name==='duration_years'){
  const max=Number(el.value)||2;
  for(const field of $$('.association-picker[data-kind=modules] .association-year')){const old=Number(field.value);field.innerHTML=options(Array.from({length:max},(_,i)=>[i+1,(i+1)+'º curso']),Math.min(old,max))}
 }
 if(['modules','cycles'].includes(el.name)&&el.type==='checkbox'){const field=el.closest('.association-year-row')?.querySelector('.association-year');if(field)field.disabled=!el.checked}

 if(el.name==='modules'&&$('#linked-count'))$('#linked-count').textContent=$$('input[name=modules]:checked').length+' módulos vinculados'
 if(el.name?.startsWith('enroll-')){countModules();return}
 if(el.name==='student-cycle'||/^(student-year-|student-group-def-|student-modality-|student-turn-|repeating-)/.test(el.name||'')){updateStudentMemberships(el);return}
}

// Keep the panel in its original form (FormData and checkbox state), but out of layout.
let activeAssociation=null;
function positionAssociation(){
 const a=activeAssociation;if(!a)return;
 const {details,panel,anchor}=a;
 if(!details.isConnected||!details.open||!details.closest('dialog')?.open){dismissAssociation();return;}
 const r=anchor.getBoundingClientRect();
 if(r.bottom<0||r.top>innerHeight){dismissAssociation();return;}
 const below=innerHeight-r.bottom-14,above=r.top-14,useAbove=below<160&&above>below;
 panel.style.width=Math.min(r.width,innerWidth-16)+'px';
 panel.style.maxHeight=Math.max(50,Math.min(260,useAbove?above:below))+'px';
 panel.style.left=Math.max(8,Math.min(r.left,innerWidth-panel.offsetWidth-8))+'px';
 panel.style.top=(useAbove?Math.max(8,r.top-panel.offsetHeight-6):r.bottom+6)+'px';
}
function dismissAssociation(){const a=activeAssociation;if(!a)return;activeAssociation=null;if(a.panel.matches(':popover-open'))a.panel.hidePopover();a.details.open=false;}
if(typeof document!=='undefined'){
 document.addEventListener('toggle',e=>{const details=e.target;if(!details.matches?.('.association-picker > .association-details'))return;const panel=details.querySelector(':scope > .association-options[popover]'),anchor=details.querySelector(':scope > summary');if(!panel||!anchor)return;if(!details.open){if(activeAssociation?.details===details)dismissAssociation();return;}if(activeAssociation?.details!==details)dismissAssociation();activeAssociation={details,panel,anchor};if(!panel.matches(':popover-open'))panel.showPopover();positionAssociation();},true);
 document.addEventListener('pointerdown',e=>{const a=activeAssociation;if(a&&!a.details.contains(e.target))dismissAssociation();},true);
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&activeAssociation){e.preventDefault();e.stopPropagation();const a=activeAssociation;dismissAssociation();a.anchor.focus({preventScroll:true});}},true);
 document.addEventListener('close',()=>dismissAssociation(),true);
 document.addEventListener('scroll',positionAssociation,true);window.addEventListener('resize',positionAssociation);
}

// A single scrollable list, stable placement while open and explicit trigger state.
let linkedAnchor=null, linkedAbove=false, linkedFrame=0;
export function dismissLinked(){
 if(linkedFrame){cancelAnimationFrame(linkedFrame);linkedFrame=0;}
 if(linkedAnchor){linkedAnchor.setAttribute('aria-expanded','false');linkedAnchor.removeAttribute('aria-controls');}
 $('#associated-popup')?.remove();linkedAnchor=null;
}
function positionLinked(){
 const pop=$('#associated-popup');if(!pop||!linkedAnchor?.isConnected){dismissLinked();return;}
 const r=linkedAnchor.getBoundingClientRect();
 if(r.bottom<=0||r.top>=innerHeight||r.right<=0||r.left>=innerWidth){dismissLinked();return;}
 const x=Math.max(8,Math.min(r.left,innerWidth-pop.offsetWidth-8));
 const y=linkedAbove?r.top-pop.offsetHeight-8:r.bottom+8;
 pop.style.left=x+'px';pop.style.top=Math.max(8,Math.min(y,innerHeight-pop.offsetHeight-8))+'px';
}
function anchorLinked(pop,el){
 const rows=pop.querySelector('.linked-rows');if(rows){const note=document.createElement('p');note.className='linked-dependency-note';note.textContent=el.closest('.catalog-teachers')?'Cambiar profesor conserva las sesiones. Desvincular sin sustituto elimina sus sesiones y puede retirar el horario publicado completo.':'Al desvincular se eliminan las sesiones y matrículas de módulo que ya no sean válidas.';rows.after(note);}
 linkedAnchor=el;el.setAttribute('aria-expanded','true');el.setAttribute('aria-controls',pop.id);
 const r=el.getBoundingClientRect(),below=innerHeight-r.bottom-16,above=r.top-16;
 linkedAbove=pop.offsetHeight>below&&above>below;
 const room=linkedAbove?above:below;
 pop.style.maxHeight=Math.min(innerHeight-16,520,Math.max(300,room))+'px';
 positionLinked();
}
if(typeof document!=='undefined'){
 document.addEventListener('scroll',e=>{
  const pop=$('#associated-popup');if(!pop||pop.contains(e.target))return;
  if(!linkedFrame)linkedFrame=requestAnimationFrame(()=>{linkedFrame=0;positionLinked();});
 },{capture:true,passive:true});
 window.addEventListener('resize',dismissLinked);
}
