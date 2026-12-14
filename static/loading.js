// Real pending work only; never simulate progress or artificially delay a response.
const SHORT_WAIT=200,LONG_WAIT=1800,pending=new Set();
let notice=null;
const spinner='<span class="preventive-spinner" aria-hidden="true"></span>';
const titles={state:'Consultando datos…',checkReset:'Comprobando el enlace…',login:'Iniciando sesión…',logout:'Cerrando sesión…',recover:'Enviando instrucciones…',first:'Actualizando contraseña…',reset:'Actualizando contraseña…',suggest:'Consultando horarios…',publish:'Publicando horario…',pdf:'Preparando el PDF…',preferences:'Actualizando módulos…',settings:'Actualizando el horario…',moveLessons:'Moviendo sesiones…',resetStudent:'Enviando credenciales…'};
function refreshNotice(){
 const op=[...pending].sort((a,b)=>a.started-b.started)[0];
 const elapsed=op?performance.now()-op.started:0;
 const threshold=op?.initial?LONG_WAIT:document.querySelector('[data-request-busy]')?LONG_WAIT:SHORT_WAIT;
 if(!op||elapsed+1<threshold){notice?.remove();notice=null;return;}
 const host=[...document.querySelectorAll('dialog[open]')].at(-1)||document.body;
 if(!notice){notice=document.createElement('aside');notice.className='preventive-notice';notice.setAttribute('role','status');notice.setAttribute('aria-live','polite');notice.innerHTML=spinner+'<div class="preventive-notice-copy"><strong></strong><p>Estamos reuniendo la información. Puedes permanecer en esta pantalla.</p><span class="preventive-wait" hidden>La consulta está tardando más</span></div>';}
 const label=notice.querySelector('strong'),title=titles[op.action]||'Procesando la operación…';
 if(label.textContent!==title)label.textContent=title;
 notice.querySelector('.preventive-wait').hidden=elapsed+1<LONG_WAIT;
 if(notice.parentElement!==host)host.append(notice);
}
export function beginLoading(action,{initial=false}={}){
 const op={action,initial,started:performance.now()};pending.add(op);
 const timers=[setTimeout(refreshNotice,SHORT_WAIT+4),setTimeout(refreshNotice,LONG_WAIT+4)];
 return ()=>{if(!pending.delete(op))return;timers.forEach(clearTimeout);refreshNotice();};
}
export function initialSkeleton(root){
 const timer=setTimeout(()=>{
  if(!root||root.querySelector('.shell,.auth'))return;
  root.innerHTML='<section class="shell preventive-initial" role="status" aria-label="Preparando la vista"><div class="preventive-top" aria-hidden="true"><img src="/static/ies.png" alt=""><img src="/static/xunta.png" alt=""></div><span class="eyebrow">Gestión de horarios</span><h1>Preparando la vista…</h1><p>Estamos cargando la información.</p><div class="panel preventive-skeleton" aria-hidden="true"><div class="preventive-skeleton-head"><i></i><i></i><i></i></div>'+Array.from({length:4},()=>'<div class="preventive-skeleton-row"><span><i class="preventive-avatar"></i><i class="preventive-name"></i></span><i class="preventive-group"></i><i class="preventive-state"></i></div>').join('')+'</div></section>';
 },SHORT_WAIT);
 return ()=>clearTimeout(timer);
}
function busyLabel(label){
 if(/publicar/i.test(label))return 'Publicando…';
 if(/eliminar|borrar/i.test(label))return 'Eliminando…';
 if(/descargar|exportar/i.test(label))return 'Preparando…';
 if(/enviar|restablecer contraseña/i.test(label))return 'Enviando…';
 if(/iniciar sesión/i.test(label))return 'Accediendo…';
 if(/ver|consultar|alternativas/i.test(label))return 'Cargando…';
 return 'Guardando…';
}
export function beginButtonLoading(button,label=busyLabel(button?.textContent||'')){
 if(!button||button.hasAttribute('data-request-busy'))return ()=>{};
 const old={html:button.innerHTML,disabled:button.disabled,minWidth:button.style.minWidth,aria:button.getAttribute('aria-busy')};
 button.dataset.requestBusy='true';button.disabled=true;button.setAttribute('aria-busy','true');
 const width=button.getBoundingClientRect().width;
 const timer=setTimeout(()=>{if(!button.isConnected)return;if(width)button.style.minWidth=width+'px';button.classList.add('preventive-button');button.innerHTML=spinner+'<span></span>';button.lastElementChild.textContent=label;},SHORT_WAIT);
 return ()=>{clearTimeout(timer);button.innerHTML=old.html;button.style.minWidth=old.minWidth;button.classList.remove('preventive-button');delete button.dataset.requestBusy;button.disabled=old.disabled;if(old.aria===null)button.removeAttribute('aria-busy');else button.setAttribute('aria-busy',old.aria);};
}
