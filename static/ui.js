import {beginLoading,beginButtonLoading,holdVisible,loadingTrigger} from './loading.js'
import {helpLabel} from './help.js'
export const $=(s,el=document)=>el.querySelector(s)
export const $$=(s,el=document)=>[...el.querySelectorAll(s)]
export const h=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
export const button=(label,action,style='btn-light',attr='')=>'<button type="button" class="btn '+style+'" data-action="'+action+'" '+attr+'>'+label+'</button>'
export const input=(key,title,value='',type='text',extra='',required=true)=>'<div class="field">'+helpLabel(title,'f-'+key)+'<input id="f-'+key+'" name="'+key+'" class="form-control" type="'+type+'" value="'+h(value)+'" '+extra+' '+(required?'required':'')+'></div>'
export const options=(rows,value)=>rows.map(([k,t,info={}])=>'<option value="'+h(k)+'" '+(String(k)===String(value)?'selected':'')+(info.disabled?' disabled':'')+(info.meta?' data-meta="'+h(info.meta)+'"':'')+(info.status?' data-status="'+h(info.status)+'"':'')+(info.tone?' data-tone="'+h(info.tone)+'"':'')+(info.color?' data-color="'+h(info.color)+'"':'')+(info.short?' data-short="'+h(info.short)+'"':'')+'>'+h(t)+'</option>').join('')
export const select=(key,title,rows,value)=>'<div class="field">'+helpLabel(title,'f-'+key)+'<select required class="form-select" name="'+key+'" id="f-'+key+'">'+options(rows,value)+'</select></div>'
export const days=['Lunes','Martes','Miércoles','Jueves','Viernes']
export const clock=n=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0')
export const ctx={page:'',state:{},modal:null}
export const data=()=>ctx.state.data
export const get=(kind,id)=>data()[kind].find(x=>x.id===Number(id))||{}
// Inline feedback is reserved for timetable operations. No bottom-right toasts.
export function inlineFeedback(msg){const n=$('.break-feedback')||$('.page-feedback');if(!n)return resultBox('Operación completada',msg);n.classList.remove('invalid');n.innerHTML='<span>'+h(msg)+'</span><span class="inline-status" aria-hidden="true">'+stateIcon(false)+'</span>';n.hidden=false}
const modalLabels={'Crear profesor':'Nuevo profesor','Editar profesor':'Editar profesor','Configurar recreos':'Horario semanal','Crear alumno':'Nuevo alumno','Crear módulo':'Nuevo módulo','Crear ciclo formativo':'Nuevo ciclo','Editar ciclo formativo':'Modificar ciclo','Editar alumno':'Editar alumno','Editar módulo':'Modificar módulo','Añadir sesión':'Nueva sesión','Editar sesión':'Modificar sesión','Exportar horario a PDF':'Exportar'}
export const passwordRequirements='La contraseña no cumple los requisitos de seguridad. Consulta la ayuda del campo.'
const fieldMessages={name:'Introduce el nombre.',code:'Introduce el código.',description:'Añade una descripción.',duration_years:'Selecciona la duración.',category:'Selecciona una categoría.',weekly:'Introduce un número válido de sesiones semanales.',teacher:'Selecciona un profesor.',teacher_name:'Indica el profesor asignado.',year:'Selecciona un curso.',dni:'Introduce un DNI válido.',email:'Introduce un correo electrónico válido.',first_surname:'Introduce un apellido válido.',second_surname:'Introduce un apellido válido o déjalo vacío.',homecycle:'Selecciona un ciclo.',homeyear:'Selecciona un curso.',cohort:'Selecciona un grupo.',password:'Introduce tu contraseña.',confirm:'Las contraseñas no coinciden.',module:'Selecciona el módulo de la sesión.',day:'Selecciona un día.',slot:'Selecciona una franja.',room:'Selecciona un aula.',filename:'Introduce el nombre del archivo.',start:'Introduce una hora válida.',duration:'Introduce una duración válida.',slots:'Introduce un número válido de franjas.',pause:'Introduce una duración válida del recreo.',after_slot:'Selecciona una franja válida.'}
function validationMessage(el,form){
 const value=el.value.trim(),auth=form.id==='auth',name=el.name
 if(el.dataset.serverError)return el.dataset.serverError
 if(name==='email')return auth?(value?'Introduce un correo electrónico válido.':'Introduce tu correo electrónico.'):value?'El correo debe tener el formato nombre@dominio.es.':'Introduce el correo electrónico.'
 if(name==='password')return form.elements.confirm?passwordRequirements:'Introduce tu contraseña.'
 if(name==='confirm')return value?'Las contraseñas no coinciden.':'Repite la contraseña.'
 if(name==='dni')return !value?'Introduce el DNI.':!/^\d{8}[A-Z]$/i.test(value)?'El DNI debe contener 8 cifras y una letra.':'La letra no corresponde al número del DNI.'
 if(name==='first_surname'&&!value)return 'Introduce el primer apellido.'
 if(['first_surname','second_surname'].includes(name))return 'El apellido solo admite letras, espacios, guiones y apóstrofos.'
 if(name==='weekly')return value?'Las sesiones semanales deben ser un número entero entre 1 y 40.':'Introduce las sesiones semanales.'
 if(['initial_group','initial_turn'].includes(name))return !value?(name==='initial_group'?'Introduce el nombre del grupo.':'Introduce el nombre del turno.'):name==='initial_group'?'Escribe solo el nombre del grupo, por ejemplo, A.':'Escribe solo el nombre del turno, por ejemplo, Mañana.'
 if(name==='name'&&value&&form.querySelector('[name=first_surname]'))return 'El nombre solo admite letras, espacios, guiones y apóstrofos.'
 if(name==='name')return form.querySelector('.cycle-form')?'Introduce el nombre del ciclo.':form.querySelector('.module-form')?'Introduce el nombre del módulo.':fieldMessages.name
 return fieldMessages[name]||'Revisa este campo.'
}
function validate(el,form){
 if(el.dataset.serverError)return
 let message='';const v=el.value.trim()
 if(el.name==='email'&&v&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v))message='email'
 if(el.name==='password'&&form.elements.confirm&&(Array.from(el.value).length<8||Array.from(el.value).length>128||!/\p{Lu}/u.test(el.value)||!/[0-9]/.test(el.value)))message='password'
 if(el.name==='confirm'&&el.value!==form.elements.password?.value)message='confirm'
 if(el.name==='name'&&form.querySelector('[name=first_surname]')&&v&&(Array.from(v.normalize('NFC')).length>120||!/^\p{L}[\p{L}\p{M}]*(?:[ '’-]+\p{L}[\p{L}\p{M}]*)*$/u.test(v.normalize('NFC'))))message='name'
 if(['first_surname','second_surname'].includes(el.name)&&v&&!/^[\p{L} '’-]+$/u.test(v))message='surname'
 if(['initial_group','initial_turn'].includes(el.name)&&(v.includes('·')||(el.name==='initial_group'&&/^grupo\s*$/i.test(v))))message='structure'
 if(el.name==='dni'&&/^\d{8}[A-Z]$/i.test(v)&&'TRWAGMYFPDXBNJZSQVHLCKE'[Number(v.slice(0,8))%23]!==v.slice(-1).toUpperCase())message='dni'
 if(el.required&&(el.type==='text'||el.tagName==='TEXTAREA')&&!v)message='required'
 el.setCustomValidity(message?validationMessage(el,form):'')
}
export const stateIcon=(bad)=>'<svg viewBox="0 0 18 18" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+(bad?'M5 5l8 8M13 5l-8 8':'M4 9l3.2 3.2L14 5.5')+'"/></svg>'
export function syncFields(form){
 if(!form)return
 const rules=form.querySelector('.password-rules');
 if(rules){const v=form.elements.password?.value||'',ok={length:Array.from(v).length>=8&&Array.from(v).length<=128,upper:/\p{Lu}/u.test(v),number:/[0-9]/.test(v)};for(const item of rules.querySelectorAll('[data-rule]')){const valid=ok[item.dataset.rule];item.classList.toggle('met',valid);item.querySelector('.rule-mark').innerHTML=valid?stateIcon(false):'';item.setAttribute('aria-label',item.textContent.trim()+(valid?' · Cumplido':' · Pendiente'))}}
 for(const el of $$('input.form-control,select.form-select,textarea.form-control',form)){
  const field=el.closest('.field');if(!field||el.type==='color'||el.readOnly||el.closest('.rgb-fields,.recess-duration')||el.name==='hex')continue
  validate(el,form)
  const filled=!!el.value.trim(),disabled=el.matches(':disabled'),bad=!disabled&&el.classList.contains('touched')&&!el.validity.valid,ok=!disabled&&filled&&el.validity.valid
  field.classList.toggle('has-error',bad);field.classList.toggle('has-ok',ok);field.classList.toggle('is-disabled',disabled);field.classList.toggle('is-empty',!filled);field.classList.add('validated-field')
  let control=el.parentElement
  if(!control.classList.contains('field-control')){control=document.createElement('div');control.className='field-control';el.before(control);control.append(el);const icon=document.createElement('span');icon.className='field-state';icon.setAttribute('aria-hidden','true');control.append(icon)}
  control.querySelector('.field-state').innerHTML=bad||ok?stateIcon(bad):''
  if(bad)el.setAttribute('aria-invalid','true');else el.removeAttribute('aria-invalid')
  let msg=field.querySelector('.field-message');if(!msg){msg=document.createElement('small');msg.className='field-message';msg.id=el.id+'-error';msg.setAttribute('aria-live','polite');field.append(msg)}
  const passwordRule=el.name==='password'&&!!form.elements.confirm&&!el.dataset.serverError;
  msg.textContent=bad&&!passwordRule?validationMessage(el,form):'';msg.hidden=!bad||passwordRule;
  if(bad&&!passwordRule)el.setAttribute('aria-describedby',msg.id);else el.removeAttribute('aria-describedby')
  if(el.name==='password'&&rules)el.setAttribute('aria-describedby','password-rule-note'+(bad&&!passwordRule?' '+msg.id:''));
 }
}
export function syncDialog(){
 const form=$('#dialog form');if(!form)return
 const submit=form.querySelector('button[type=submit]'),moduleFields=form.querySelector('#module-fields'),hasCycles=form.querySelector('input[name=cycles]:checked')
 if(moduleFields)moduleFields.disabled=!hasCycles
 const moduleName=form.querySelector('#f-name');if(moduleFields&&moduleName)moduleName.disabled=!hasCycles
 for(const picker of $$('.association-picker',form)){
  const selected=$$('input:checked',picker),summary=picker.querySelector('.association-summary'),tags=picker.querySelector('.association-tags'),isCycles=['cycles','student-cycles'].includes(picker.dataset.kind);
  if(isCycles)summary.innerHTML=selected.length?selected.map(i=>{const year=picker.dataset.kind==='student-cycles'?form.elements['student-year-'+i.value]?.value:i.closest('.association-year-row')?.querySelector('.association-year')?.value;return '<span class="chip" title="'+h(i.dataset.full+(year?' · '+year+'º curso':''))+'">'+h(i.dataset.short)+'</span>'}).join(''):'<span class="placeholder-text">Selecciona uno o varios ciclos</span>'
  if(tags)tags.innerHTML=selected.map(i=>badge(i.dataset.short+' · '+(i.closest('.association-year-row')?.querySelector('.association-year')?.value||'1')+'º')).join('')
  picker.classList.toggle('has-selection',selected.length>0)
 }
 const removal=form.querySelector('.teacher-removal-warning');
 if(removal){const losing=$$('input[name="teacher-module"][data-original="1"]',form).some(x=>!x.checked);const confirm=removal.querySelector('input');removal.hidden=!losing;confirm.disabled=!losing;confirm.required=losing;if(!losing)confirm.checked=false;}
 syncFields(form)
 for(const field of $$('input[name^="recess-"]',form)){const value=field.valueAsNumber;for(const b of $$('button[data-step]',field.closest('.numeric-control')||field)){b.disabled=field.disabled||!Number.isFinite(value)||(Number(b.dataset.step)<0?value<=Number(field.min):value>=Number(field.max));}}
 if(submit)submit.disabled=submit.hasAttribute('data-request-busy')||!form.checkValidity()||!!(moduleFields&&!hasCycles)||!!(form.querySelector('.student-cycle-picker')&&(!form.querySelector('input[name=student-cycle]:checked')||$$('.student-membership',form).some(s=>!s.querySelector('input[type=hidden][name^=student-group-]')?.value)))||!!(form.querySelector('.cycle-modalities')&&!form.querySelector('[name=modalities]:checked'))||!!(form.querySelector('.session-slot-multi')&&!form.querySelector('[name=slots]:checked'))
}
// Compare final form values, not just whether a control was touched.
export function formSnapshot(form){return JSON.stringify([...new FormData(form).entries()].map(([key,val])=>[key,typeof val==='string'?(['color','hex','code','dni','abbr'].includes(key)?val.trim().toUpperCase():key==='email'?val.trim().toLowerCase():val.trim()):val]).sort(([a,x],[b,y])=>a.localeCompare(b)||String(x).localeCompare(String(y))))}
export function modal(title,body,save,label='Guardar',skipUnchanged=title.startsWith('Editar ')){
 const d=$('#dialog');d.classList.remove('result-dialog','confirm-dialog','student-result','compact-result','teacher-form-dialog','recess-dialog');d.innerHTML='<header><div>'+(modalLabels[title]?'<span class="eyebrow">'+modalLabels[title]+'</span>':'')+'<h2 id="dialog-title">'+h(title)+'</h2></div>'+button('<span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span>','close','btn-light','aria-label="Cerrar"')+'</header><form><div class="feedback" aria-live="polite"></div>'+body+(save?'<div class="actions mt-3">'+'<button class="btn btn-primary" type="submit">'+h(/^(Crear|Añadir) /.test(label)?'＋ '+label:label)+'</button></div>':'')+'</form>';const intro=d.querySelector('.cycle-intro,.form-intro,.student-fields,.session-intro');if(intro){const feedback=d.querySelector('.feedback');if(intro.matches('.student-fields'))intro.before(feedback);else intro.after(feedback)}ctx.modal=save;d.setAttribute('aria-labelledby','dialog-title');syncDialog();if(save&&skipUnchanged){const initial=formSnapshot(d.querySelector('form'));ctx.modal=async f=>{if(formSnapshot(f)===initial){close();return}return save(f)}}if(!d.open)d.showModal()
}
export function resultBox(title,description,kind='',eyebrow=''){
 const d=$('#dialog');ctx.modal=null;d.classList.remove('confirm-dialog','teacher-form-dialog','recess-dialog');d.classList.add('result-dialog');d.classList.toggle('student-result',kind==='student'||title.startsWith('Alumno'));d.classList.toggle('compact-result',kind==='cycle'||kind==='schedule');
 d.innerHTML='<header><div>'+(eyebrow?'<span class="eyebrow">'+h(eyebrow)+'</span>':'')+'<h2 id="dialog-title">'+h(title)+'</h2></div><span class="result-tick" aria-hidden="true">'+stateIcon(false)+'</span></header><div class="result-content"><p>'+h(description)+'</p></div><div class="actions result-actions">'+button('Entendido','close','btn-primary')+'</div>';d.setAttribute('aria-labelledby','dialog-title');if(!d.open)d.showModal()
}
const errorBanners={
 'Ya existe un ciclo con ese nombre.':['Ciclo ya existente','Ya existe un ciclo con ese nombre. Revisa los datos.'],
 'Este módulo ya existe en el ciclo seleccionado.':['Módulo ya registrado','Ya existe un módulo con este nombre en ese ciclo.'],
 'Ya existe un profesor con ese DNI.':['DNI ya registrado','Ya existe un profesor con este DNI.'],
 'Este DNI ya está registrado.':['DNI ya registrado','Ya existe un alumno con este DNI.'],
 'Este correo ya está registrado.':['Alumno ya registrado','Ya existe un alumno con ese correo electrónico.']
}
// Timetable errors appear next to the grid: the page banner may be scrolled out of view.
function plannerError(msg){const n=$('.break-feedback');if(!n||$('#dialog').open)return false;n.innerHTML='<span role="alert">'+h(msg)+'</span><span class="inline-status" aria-hidden="true">'+stateIcon(true)+'</span>';n.classList.add('invalid');n.hidden=false;n.scrollIntoView({block:'center',behavior:'smooth'});return true}
export function error(msg){if(plannerError(msg))return;const area=$('#dialog[open] .feedback')||$('.feedback');if(area){const banner=errorBanners[msg];area.innerHTML='<div class="msg error" role="alert"><div>'+(banner?'<strong>'+h(banner[0])+'</strong><small>'+h(banner[1])+'</small>':'<span>'+h(msg)+'</span>')+'</div><span class="error-icon" aria-hidden="true">'+stateIcon(true)+'</span></div>';area.classList.remove('cleared');}else {const d=$('#dialog');modal('No se pudo completar la operación','<div class="msg error" role="alert">'+h(msg)+'</div><div class="actions">'+button('Entendido','close','btn-primary')+'</div>');}}
export async function api(action,payload){
 const started=performance.now(),finish=beginLoading(action,{initial:!ctx.state.stage&&action==='state'}),finishButton=payload===undefined?()=>{}:loadingTrigger();
 try{
 const r=await fetch('/api/'+action,payload===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':ctx.state.csrf},body:JSON.stringify(payload)})
 const j=await r.json();if(j.csrf)ctx.state=j
 if(r.status===419){if($('#dialog').open)$('#dialog').close();ctx.state=await (await fetch('/api/state')).json();window.dispatchEvent(new Event('session-changed'));throw Error(j.error)}
 if(!r.ok)throw Error(j.error||'No se pudo completar la operación.')
 await holdVisible(started)
 return j
 }catch(err){await holdVisible(started);throw err}finally{finishButton();finish()}
}
export const formData=f=>Object.fromEntries(new FormData(f))
export function close(){if($('#dialog').open)$('#dialog').close();$('#dialog').classList.remove('result-dialog','confirm-dialog','student-result','compact-result','teacher-form-dialog','recess-dialog');ctx.modal=null}
const dangerIcon='<svg viewBox="0 0 28 28" width="28" height="28" aria-hidden="true"><circle cx="14" cy="14" r="13" fill="#c12838"/><path d="M14 7.5v7" stroke="white" stroke-width="2.3" stroke-linecap="round"/><circle cx="14" cy="20" r="1.35" fill="white"/></svg>';
export function confirmBox(title,description,fn,label='Confirmar',danger=/^(Eliminar|Restablecer contraseña)/.test(title)){
 const d=$('#dialog');
 if(d.open&&title==='Restablecer contraseña'){
  const nested=document.createElement('dialog');nested.className='reset-confirm-dialog';nested.setAttribute('aria-labelledby','reset-confirm-title');nested.innerHTML='<header><span class="danger-tick" aria-hidden="true">'+dangerIcon+'</span><h2 id="reset-confirm-title">¿Restablecer contraseña?</h2><button type="button" class="btn btn-light reset-dismiss" aria-label="Cerrar"><span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span></button></header><form><p>'+h(description)+'</p><div class="feedback" aria-live="polite"></div><div class="actions"><button type="submit" class="btn btn-danger">'+h(label)+'</button></div></form>';
  document.body.append(nested);nested.addEventListener('close',()=>nested.remove(),{once:true});nested.querySelector('.reset-dismiss').addEventListener('click',()=>nested.close());nested.querySelector('form').addEventListener('submit',async e=>{e.preventDefault();e.stopPropagation();const b=nested.querySelector('[type=submit]');if(b.disabled)return;const finish=beginButtonLoading(b,'Restableciendo…');try{await fn();nested.close()}catch(err){nested.querySelector('.feedback').textContent=err.message}finally{finish()}});nested.showModal();return;
 }
 modal(title,(Array.isArray(description)?description:[description]).map(p=>typeof p==='string'?'<p>'+h(p)+'</p>':'<p class="confirm-warning">'+h(p.warn)+'</p>').join(''),fn,label);d.classList.add('confirm-dialog');
 if(danger){d.querySelector('h2').textContent='¿'+title.replace(/[¿?]/g,'')+'?';const closeButton=d.querySelector('header>button');const symbol=document.createElement('span');symbol.className='result-tick danger-tick';symbol.innerHTML=dangerIcon;d.querySelector('header').prepend(symbol);const b=d.querySelector('[type=submit]');b.className='btn btn-danger';b.textContent=label==='Confirmar'?title:label;}

}

export const badge=(txt)=>'<span class="chip">'+h(txt)+'</span>'
export const groupName=id=>{const g=get('cohorts',id);return (get('cycles',g.cycle).abbr||get('cycles',g.cycle).code||'')+' · '+g.year+'º · '+(g.group_name?'Grupo '+g.group_name+' · '+g.turn_name+' · '+g.modality:g.name)}
export const names={students:'Alumnos',teachers:'Profesores',cycles:'Ciclos formativos',modules:'Módulos',plans:'Horarios',mine:'Mis módulos',week:'Mi horario'}

