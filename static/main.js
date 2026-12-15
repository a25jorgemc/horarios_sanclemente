import {initialSkeleton,beginButtonLoading} from './loading.js'
import "./select-menu.js"
import {$,$$,h,button,input,ctx,modal,close,api,error,syncDialog,syncFields,names,formData,stateIcon} from './ui.js'
import {catalogPage,catalogClick,filterEvent,pageSizeInput,resetList,colorEvent,homeChange,dismissLinked} from './catalog.js'
import {mountTable} from './tables.js'
import {plansPage,studentPage,planChange,plannerClick,dragStart,showGroup,dismissLessonMenu} from './planner.js'
let screen='login',sending=false,recoveryDone=false,authResult='',accessTimer=null
let token=new URLSearchParams(location.search).get('reset')
if(token)screen='reset'
function clearToken(){token=null;if(location.search)history.replaceState(null,'','/')}
const logo='<img src="/static/ies.png" alt="IES San Clemente · FP Informática">'
const xunta='<img class="xunta" src="/static/xunta.png" alt="Xunta de Galicia">'
const titles={login:'Bienvenido de nuevo',recover:'Recupera tu contraseña',reset:'Nueva contraseña',first:'Cambia tu contraseña',expired:'Enlace caducado'}
const instructions={login:'Inicia sesión para consultar tus clases.',recover:'Introduce tu correo electrónico y te enviaremos las instrucciones para restablecerla.',reset:'Elige una contraseña segura para tu cuenta.',first:'Por seguridad, cambia tu contraseña temporal antes de acceder a tu horario.'}
function stage(){if(token&&['reset','expired'].includes(screen))return screen;return ctx.state.stage==='first'?'first':screen}
function authPage(){
 const s=stage(),isPassword=s==='login'||s==='first'||s==='reset'
 let fields=''
 if(s==='login'||s==='recover')fields+=input('email','Correo electrónico','','email','autocomplete="username" placeholder="Ej. nombre@centro.gal"')
 if(isPassword){
 fields+=input('password',s==='login'?'Contraseña':'Nueva contraseña','','password','maxlength="128" autocomplete="'+(s==='login'?'current':'new')+'-password" placeholder="'+(s==='login'?'Introduce tu contraseña':'Introduce la nueva contraseña')+'"')
 if(s!=='login')fields+='<ul class="password-rules" id="password-rule-note" aria-label="Requisitos de la contraseña"><li data-rule="length"><span aria-hidden="true" class="rule-mark"></span>Entre 8 y 128 caracteres</li><li data-rule="upper"><span aria-hidden="true" class="rule-mark"></span>Al menos una mayúscula</li><li data-rule="number"><span aria-hidden="true" class="rule-mark"></span>Al menos un número</li></ul>';
 if(s!=='login')fields+=input('confirm',s==='reset'?'Confirmar contraseña':'Repetir contraseña','','password','autocomplete="new-password" maxlength="128" placeholder="Repite la contraseña"')
 fields+='<label><input id="show" type="checkbox" class="form-check-input"> Mostrar contraseña'+(s==='login'?'':'s')+'</label>'
 }
 const links=s==='login'?'<div class="text-end my-3">'+button('¿Has olvidado tu contraseña?','recover','link')+'</div>':''
 const submit={login:'Iniciar sesión',first:'Confirmar contraseña',reset:'Restablecer contraseña',recover:'Enviar instrucciones'}[s]
 const eyebrow={first:'Primer acceso · Alumnado',recover:'Recuperar acceso',reset:'Seguridad de la cuenta'}[s]||'Acceso a horarios'
 const role=ctx.state.user?.role==='admin'?'Administrador':'Alumno'
 const accessBox='<div class="auth-result"><span class="eyebrow">Acceso confirmado</span><span class="auth-result-tick" aria-hidden="true">'+stateIcon(false)+'</span><h1>¡Sesión iniciada!</h1><p>Tu sesión está lista. '+(role==='Alumno'?'Te llevamos a tu horario personal.':'Te llevamos al panel de administración.')+'</p><div class="access-role"><div><small>ACCESO COMO</small><strong>'+role+'</strong></div><span>Conectado</span></div><div class="access-progress" role="status">Accediendo...</div></div>'
 const passwordBox=(first)=>'<div class="auth-result"><span class="eyebrow">'+(first?'Primer acceso completado':'Contraseña actualizada')+'</span><span class="auth-result-tick" aria-hidden="true">'+stateIcon(false)+'</span><h1>Contraseña actualizada</h1><p>'+(first?'Selecciona tus módulos para crear tu horario personal.':'Ya puedes acceder con tu nueva contraseña.')+'</p><div class="auth-result-action">'+button((first?'Crear mi horario':'Volver al inicio de sesión')+' →',first?'enterSchedule':'login','btn-primary w-100')+'</div></div>'
 const box=authResult==='access'?accessBox:authResult==='first'?passwordBox(true):authResult==='reset'?passwordBox(false):s==='expired'?'<div class="auth-result"><span class="eyebrow">Enlace no disponible</span><span class="auth-result-tick danger-tick" aria-hidden="true">×</span><h1>Este enlace ya no es válido</h1><p>Puede haber caducado o haberse utilizado. Solicita uno nuevo para continuar.</p><div class="auth-result-action">'+button('Solicitar otro enlace →','recover','btn-primary w-100')+'</div><div class="auth-result-action text-center">'+button('Volver al inicio de sesión','login','link')+'</div></div>':recoveryDone?'<div class="auth-result"><span class="eyebrow">Solicitud enviada</span><span class="auth-result-tick" aria-hidden="true">'+stateIcon(false)+'</span><h1>Revisa tu correo</h1><p>Si existe una cuenta asociada a ese correo, recibirás las instrucciones para recuperar tu contraseña.</p><div class="auth-result-action text-center">'+button('Volver al inicio de sesión','login','link')+'</div></div>':'<span class="eyebrow">'+eyebrow+'</span><h1>'+titles[s]+'</h1><p>'+instructions[s]+'</p><form id="auth"><div class="feedback" aria-live="polite"></div>'+fields+links+'<button type="submit" class="btn btn-primary w-100 my-2" disabled>'+submit+'</button></form>'+(s!=='login'?'<div class="auth-back-link">'+button('Volver al inicio de sesión','login','link')+'</div>':'<div class="hint mt-2 auth-first-note"><span class="context-info" aria-hidden="true">i</span><span><strong>¿Primer acceso?</strong> Usa el correo y la contraseña temporal que te ha facilitado el centro. Deberás cambiarla antes de acceder.</span></div>')
 return '<section class="auth"><aside class="intro"><div><strong>IES SAN CLEMENTE</strong><small class="d-block mt-2">FORMACIÓN PROFESIONAL · INFORMÁTICA</small></div><div><span class="eyebrow">Plataforma de horarios</span><h1>Todo empieza<br>con un buen horario.</h1><p>Accede al espacio de tu ciclo formativo.</p></div><footer><small>IES San Clemente · Santiago</small><small>FP INFORMÁTICA</small></footer></aside><div class="auth-side"><div class="logos">'+logo+xunta+'</div><div class="panel loginbox">'+box+'</div></div></section>'
}
function nav(k){const icon={mine:'modules',week:'plans'}[k]||k;return '<button data-action="navigate" data-page="'+k+'" class="'+(ctx.page===k?'on':'')+'" '+(ctx.page===k?'aria-current="page"':'')+'><i aria-hidden="true" class="nav-icon" style="--icon:url(/static/'+icon+'.svg)"></i>'+(k==='cycles'?'<span class="desktoponly">Ciclos formativos</span><span class="mobileonly">Ciclos</span>':names[k])+'</button>'}
function accountMenu(u,admin){
 const initials=admin?'AD':(u.name[0]+(u.surname[0]||''))
 return '<div class="account-wrap"><button type="button" class="btn account" data-action="account" aria-expanded="false"><span>'+h(initials)+'</span><span class="account-name">'+h(admin?'Administración':u.name)+'</span></button><div class="account-menu" hidden>'+button('<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="7.5" r="3.5"/><path d="M5 20v-1a7 7 0 0 1 14 0v1"/></svg>Mi perfil','navigate','btn-light','data-page="profile"')+button('<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10 4H5v16h5M9 12h11m-4-4 4 4-4 4"/></svg>Cerrar sesión','logout','danger')+'</div></div>'
}
function setMenu(open){const menu=$('.account-menu');if(menu){menu.hidden=!open;$('.account').setAttribute('aria-expanded',String(open))}}
function profilePage(u,admin){
 const role=admin?'Administración':'Alumno'
 const values=[['Nombre',u.name],['Apellidos',u.surname],['País',u.country],['Ciudad',u.city],['Correo electrónico',u.email],['Rol',role]]
 return '<span class="eyebrow">Cuenta</span><h1>Mi perfil</h1><p>Consulta los datos personales asociados a tu cuenta.</p><div class="profile-layout"><aside class="panel"><span class="avatar">'+h(admin?'AD':u.name[0]+u.surname[0])+'</span><h2>'+h(u.name+' '+u.surname)+'</h2><p>'+role+'</p><hr><span class="eyebrow">Correo electrónico</span>'+h(u.email)+'<span class="eyebrow mt-3">Centro</span>IES San Clemente · FP Informática</aside><section class="panel"><h2>Datos personales</h2><p>Información básica asociada a tu cuenta.</p><div class="two">'+values.map(([k,v])=>'<div class="profile-field"><span class="profile-label">'+h(k)+'</span><div class="profile-value">'+h(v||'Sin indicar')+'</div></div>').join('')+'</div><div class="text-end mt-3">'+button('Volver al listado','navigate','soft','data-page="'+(admin?'students':'mine')+'"')+'</div></section></div>'
}
document.addEventListener('pointerover',e=>{if(e.pointerType==='mouse'&&e.target.closest('.account-wrap'))setMenu(true)})
document.addEventListener('pointerout',e=>{if(e.pointerType==='mouse'&&e.target.closest('.account-wrap')&&!e.relatedTarget?.closest?.('.account-wrap'))setMenu(false)})
document.addEventListener('pointerdown',e=>{if(!e.target.closest('.account-wrap'))setMenu(false);if(!e.target.closest('.catalog-filter'))document.querySelector('.catalog-filter[open]')?.removeAttribute('open')})
document.addEventListener('keydown',e=>{if(e.key==='Escape'){setMenu(false);document.querySelector('.catalog-filter[open]')?.removeAttribute('open')}})
function render(){
 dismissLinked();dismissLessonMenu();const floatingColor=$('.student-color-pop');if(floatingColor?.matches(':popover-open'))floatingColor.hidePopover();floatingColor?.remove();
 if(authResult||ctx.state.stage!=='ready'||(token&&['reset','expired'].includes(screen))){$('#root').innerHTML=authPage();syncFields($('#auth'));return}
 const u=ctx.state.user,admin=u.role==='admin',pages=admin?['students','teachers','cycles','modules','plans']:['mine','week']
 if(ctx.page!=='profile'&&!pages.includes(ctx.page))ctx.page=pages[0]
 const body=ctx.page==='profile'?profilePage(u,admin):admin?(ctx.page==='plans'?plansPage():catalogPage()):studentPage()
 $('#root').innerHTML='<div class="shell"><header class="top">'+logo+'<div class="identity"><span class="eyebrow mb-0">'+(admin?'Administración':'Alumnado')+'</span>'+(admin?'Gestión académica':'Área personal')+'</div>'+xunta+accountMenu(u,admin)+'</header><nav class="panel navbox" aria-label="Navegación principal">'+pages.map(nav).join('')+'</nav><div class="feedback"></div>'+body+'</div>'
 $$('[data-action=linked]').forEach(el=>el.setAttribute('aria-expanded','false'))
 mountTable()
}
// A correction makes the previous form error obsolete.
function clearDialogError(el){if(el.closest('#dialog'))$('#dialog .feedback')?.classList.add('cleared')}
function navigate(page){dismissLinked();close();ctx.page=page;resetList();render();window.scrollTo(0,0)}
document.addEventListener('click',async e=>{
 const el=e.target.closest('[data-action]');if(!el||el.disabled||sending||e.target.closest('.overlap-trigger'))return
 const action=el.dataset.action
 const loadingButton=['suggest','selectAll','clearAll','resetColors','addRoom'].includes(action)||(['navigate','mine','week'].includes(action)&&ctx.state.user?.role==='student'&&['mine','week'].includes(el.dataset.page||action));
 const finish=loadingButton?beginButtonLoading(el,action==='suggest'||['navigate','mine','week'].includes(action)?'Cargando…':undefined):()=>{};
 if(action==='exportPDF')e.preventDefault()
 try{
 if(action==='close'){close();return}
 if(action==='goCreateCycle'){navigate('cycles');catalogClick('add',el,render);return}
 if(action==='goCycleStructure'||action==='goEditCycle'){navigate('cycles');await catalogClick(action==='goCycleStructure'?'groups':'edit',el,render);return}
 if(action==='account'){setMenu(e.detail&&matchMedia('(hover:hover)').matches?true:$('.account-menu').hidden);return}
 if(action==='enterSchedule'){authResult='';ctx.page='mine';render();return}
 if(action==='logout'||action==='login'){authResult='';clearTimeout(accessTimer);if(ctx.state.stage!=='guest')await api('logout',{});close();ctx.page='';screen='login';clearToken();recoveryDone=false;render();return}
 if(action==='recover'){authResult='';if(token&&ctx.state.stage==='ready')await api('logout',{});clearToken();screen='recover';recoveryDone=false;render();return}
 if(action==='cycleSchedule'){showGroup(el.dataset.group);navigate('plans');return}
 if(action==='navigate'||['mine','week'].includes(action)){const target=el.dataset.page||action;if(ctx.state.user?.role==='student'&&['mine','week'].includes(target)){await api('state');if(action==='week'&&!ctx.state.data.modules.some(m=>m.selected)){render();return}}navigate(target);return}
 if(['students','teachers','cycles','modules'].includes(ctx.page))await catalogClick(action,el,render)
 else await plannerClick(action,el,render)
 }catch(err){error(err.message)}finally{finish()}
})
document.addEventListener('input',e=>{
 const el=e.target
 if(el.dataset.serverError){el.setCustomValidity('');delete el.dataset.serverError;el.form?.querySelector('.feedback')?.classList.add('cleared')}
 if(el.id==='query'){filterEvent(el,render);return}
 if(el.id==='page-size'){pageSizeInput(el);return}
 if(el.closest('#auth')){const f=$('#auth')
 if(el.matches('.form-control'))el.classList.add('touched')
 syncFields(f);f.querySelector('[type=submit]').disabled=sending||!f.checkValidity()}
 colorEvent(el)
 if(el.closest('#dialog')){clearDialogError(el);syncDialog()}
})
document.addEventListener('change',async e=>{
 const el=e.target
 homeChange(el)
 if(el.closest('#dialog')){clearDialogError(el);syncDialog()}
 if(el.id==='show'){$$('[name=password],[name=confirm]').forEach(i=>i.type=el.checked?'text':'password');return}
 if(['sort','filter','page-size'].includes(el.id)){filterEvent(el,render);return}
 if(ctx.state.stage==='ready')try{await planChange(el,render)}catch(err){render();error(err.message)}
})
document.addEventListener('submit',async e=>{
 e.preventDefault();if(sending)return
 const f=e.target,b=f.querySelector('button[type=submit]');if(!b)return
 sending=true;const finish=beginButtonLoading(b)
 try{
 if(f.id==='auth'){const s=stage();await api(s,{...formData(f),token});if(s==='recover')recoveryDone=true;if(s==='reset'){screen='login';clearToken();authResult='reset'}if(s==='first'){authResult='first';ctx.page='mine'}if(s==='login'&&ctx.state.stage==='ready'){authResult='access';ctx.page=ctx.state.user.role==='admin'?'students':'week';clearTimeout(accessTimer);accessTimer=setTimeout(()=>{if(authResult==='access'){authResult='';render()}},900)}render()}
 else if(ctx.modal)await ctx.modal(f)
 }catch(err){
 const msg=err.message;let field
 if(f.id==='auth'&&stage()==='reset'&&/enlace ha caducado/i.test(msg)){screen='expired';render();return}
 if(f.id==='auth'&&/correo no (es )?válido/i.test(msg))field=f.elements.email
 else if(/DNI/i.test(msg))field=f.elements.dni
 else if(/segundo apellido|déjalo vacío/i.test(msg))field=f.elements.second_surname
 else if(/apellidos|primer apellido|apellido válido/i.test(msg))field=f.elements.first_surname
 else if(/correo/i.test(msg)&&f.id!=='auth')field=f.elements.email
 else if(/nombre del grupo/i.test(msg)&&f.elements.initial_group)field=f.elements.initial_group
 else if(/nombre del turno/i.test(msg)&&f.elements.initial_turn)field=f.elements.initial_turn
 else if(/nombre|módulo ya existe/i.test(msg)&&f.elements.name)field=f.elements.name
 else if(/código/i.test(msg)&&f.elements.code)field=f.elements.code
 else if(/contraseña distinta/i.test(msg))field=f.elements.password
 if(field?.setCustomValidity){field.dataset.serverError=msg;field.setCustomValidity(msg);field.classList.add('touched');syncFields(f)}
 error(f.id==='auth'&&/correo o contraseña incorrectos/i.test(msg)?'El correo o la contraseña no son correctos.':msg)
 }finally{sending=false;finish();if(b.isConnected){if(f.id==='auth')b.disabled=!f.checkValidity();else syncDialog()}}
})
document.addEventListener('pointerdown',e=>dragStart(e,render))
document.addEventListener('keydown',e=>{if(e.target.id==='page-size'&&['-','+','.',',','e','E'].includes(e.key))e.preventDefault();if(e.target.id==='page-size'&&e.key==='Enter'){e.preventDefault();filterEvent(e.target,render)}})
document.addEventListener('keydown',e=>{if(e.target.matches('[data-move]')&&['Enter',' '].includes(e.key)){e.preventDefault();plannerClick('recessSelected',e.target,render)}})
matchMedia('(max-width:991.98px)').addEventListener('change',()=>{if(ctx.state.stage==='ready')render()})
// Renew only while the user is actively interacting, without replacing form DOM/state.
let lastTouch=0,touchPending=false;
async function touchSession(){if(ctx.state.stage!=='ready'||document.visibilityState==='hidden'||touchPending||Date.now()-lastTouch<60000)return;lastTouch=Date.now();touchPending=true;const csrf=ctx.state.csrf;try{const r=await fetch('/api/touch',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:'{}'});if(r.status===419&&ctx.state.csrf===csrf){if($('#dialog').open)close();ctx.state=await (await fetch('/api/state')).json();window.dispatchEvent(new Event('session-changed'))}}catch{}finally{touchPending=false}}
for(const type of ['pointerdown','keydown','input','wheel','touchstart'])document.addEventListener(type,touchSession,{passive:true});
const finishInitial=initialSkeleton($('#root'));
try{await api('state');if(token){try{await api('checkReset',{token})}catch(err){screen='expired'}}render()}catch(err){$('#root').textContent=err.message}finally{finishInitial()}

document.addEventListener('focusout',e=>{const el=e.target;if(el.form&&el.matches('form .form-control,form .form-select')&&el.getAttribute('aria-expanded')!=='true'){el.classList.add('touched');syncFields(el.form);if(el.form.id==='auth')el.form.querySelector('[type=submit]').disabled=sending||!el.form.checkValidity();else if(el.closest('#dialog'))syncDialog()}})
document.addEventListener('change',e=>{const el=e.target;if(el.form&&el.matches('form .form-control,form .form-select')){el.classList.add('touched');syncFields(el.form);if(el.form.id==='auth')el.form.querySelector('[type=submit]').disabled=sending||!el.form.checkValidity();else if(el.closest('#dialog'))syncDialog()}})
document.addEventListener('pointerdown',e=>{if(!e.target.closest('#associated-popup,[data-action=linked]'))dismissLinked()})
document.addEventListener('keydown',e=>{if(e.key==='Escape')dismissLinked()})

window.addEventListener('session-changed',()=>{authResult='';clearTimeout(accessTimer);screen='login';ctx.page='';render()})
