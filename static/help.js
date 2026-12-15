// Contextual help shared by forms, catalogue headers and timetable controls.
// A single top-layer popover avoids clipping inside a scrollable dialog/table.
const escapeHTML=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const messages={
 'Ver mi horario':'Consulta el horario de los módulos marcados.',
 'Coincidencia horaria':'Dos o más módulos tienen sesiones a la misma hora.',
 'Mis módulos':'Selecciona los módulos que quieres incluir en tu horario personal.',
 'Mi horario':'Consulta las sesiones publicadas de tus módulos seleccionados.',
 'Restablecer colores':'Recupera los colores originales de los módulos.',
 'Exportar a PDF':'Descarga tu horario personal en un documento PDF.',
 'Seleccionar módulos':'Marca o desmarca los módulos para personalizar tu horario.', 
 'DNI':'Introduce 8 cifras y la letra del DNI, sin espacios ni guiones.',
 'Nombre':'Introduce el nombre del registro tal como debe aparecer en el sistema.',
 'Primer apellido':'Primer apellido tal como figura en el documento de identidad.',
 'Segundo apellido':'Segundo apellido. Déjalo vacío si no tiene.',
 'Apellidos':'Apellidos registrados del alumno o profesor.',
 'Correo electrónico':'Correo asociado a la cuenta. Se utiliza para acceder y recibir comunicaciones.',
 'Contraseña':'Introduce la contraseña de tu cuenta. Puedes mostrarla temporalmente con el control de visibilidad.',
 'Nueva contraseña':'Usa entre 8 y 128 caracteres, con al menos una mayúscula y un número.',
 'Confirmar contraseña':'Repite exactamente la nueva contraseña.',
 'Repetir contraseña':'Repite exactamente la nueva contraseña.',
 'Ciclos formativos':'Selecciona uno o varios ciclos formativos. Configura los datos de cada asociación o matrícula por separado.',
 'Ciclo formativo':'Ciclo formativo al que corresponde el registro.',
 'Ciclo y grupo':'Ciclos y grupos de matrícula.',
 'Curso':'Curso académico del ciclo formativo.',
 'Grupo':'Grupo del ciclo al que pertenece la matrícula o el horario.',
 'Modalidad':'Modalidad de enseñanza: presencial o a distancia, según la oferta del ciclo.',
 'Turno':'Turno de asistencia, por ejemplo, mañana o tarde.',
 'Módulos matriculados':'Selecciona los módulos de la matrícula para el ciclo y curso correspondientes.',
 'Módulos pendientes de 1º':'Selecciona los módulos de primero que el alumno todavía debe superar.',
 'Módulos pendientes':'Activa esta opción si el alumno ha repetido y tiene módulos pendientes de primero.',
 'Módulos que imparte':'Selecciona los módulos del profesor. Cada módulo admite un único docente; los asignados a otros profesores no están disponibles.',
 'Módulos asociados':'Módulos profesionales vinculados al ciclo formativo.',
 'Código':'Código identificativo oficial del ciclo o módulo. Puedes consultarlo en el anexo de la Xunta.',
 'Descripción':'Descripción breve del contenido y las características del ciclo.',
 'Duración':'Duración total del ciclo en cursos académicos.',
 'Categoría':'Tipo de ciclo formativo: grado básico, medio, superior o curso de especialización.',
 'Color':'Color de identificación visual. No modifica la asignación del elemento.',
 'Sesiones semanales':'Número de sesiones lectivas que deben asignarse a este módulo cada semana.',
 'Profesor asignado':'Profesorado asociado al módulo desde Gestión de profesores.',
 'Profesor':'Selecciona un profesor asociado al módulo. Se comprueba su disponibilidad para la franja.',
 'Módulo':'Módulo profesional al que se asignará la sesión.',
 'Día':'Día de la semana en que se impartirá la sesión.',
 'Día de la semana':'Selecciona el día del horario que quieres consultar.',
 'Franja horaria':'Intervalo lectivo en el que se impartirá la sesión.',
 'Franjas horarias':'Selecciona una o varias franjas lectivas disponibles.',
 'Aula':'Aula en que se impartirá la sesión. Debe estar libre en todas las franjas elegidas.',
 'Hora de inicio':'Hora de comienzo de la primera franja lectiva.',
 'Duración de franja':'Duración en minutos de cada franja lectiva.',
 'Duración de la franja (min)':'Duración en minutos de cada franja lectiva.',
 'Duración del recreo':'Duración del descanso entre franjas, de 5 a 60 minutos.',
 'Duración del recreo (min)':'Duración del primer descanso, de 5 a 60 minutos.',
 'Duración del segundo recreo (min)':'Duración del segundo descanso, de 5 a 60 minutos.',
 'Recreo después de la franja':'Posición del primer recreo, tras la franja seleccionada.',
 'Segundo recreo después de la franja':'Posición del segundo recreo, distinta de la primera si ambos están activos.',
 'Franjas al día':'Número de sesiones que caben en cada jornada lectiva.',
 'Nueva aula':'Nombre identificativo del aula, por ejemplo, Aula 2.5.',
 'Editar aula':'Nombre identificativo del aula.',
 'Nombre del grupo':'Nombre independiente del turno y del curso, por ejemplo, C.',
 'Nombre del turno':'Nombre del turno de asistencia, por ejemplo, Noche.',
 'Nombre del archivo':'Nombre con el que se descargará el PDF.',
 'Acciones':'Operaciones disponibles para este registro, como editar o eliminar.',
 'HEX':'Código de color hexadecimal de seis dígitos.',
 'R':'Intensidad del rojo, entre 0 y 255.','G':'Intensidad del verde, entre 0 y 255.','B':'Intensidad del azul, entre 0 y 255.'
};
// The hover stays short. The click explains validation, relationships and effects.
const details={
 'Ver mi horario':'Debes seleccionar al menos un módulo. El horario muestra las sesiones de la última publicación del centro, incluidas las aulas y los recreos. Puedes cambiar la selección en cualquier momento.',
 'Coincidencia horaria':'Las coincidencias se calculan con las horas reales de los módulos seleccionados. Puedes consultar los intervalos en el aviso de cada módulo; no se elimina ninguna matrícula ni se modifica el horario del centro.',
 'Mis módulos':'Solo aparecen los módulos de tus matrículas, incluidos los pendientes. Seleccionar o deseleccionar cambia tu horario personal, no tu matrícula ni el horario del centro. Si hay coincidencias, puedes consultar los módulos y las horas afectadas.',
 'Mi horario':'Se muestran las sesiones de los módulos seleccionados que el centro ha publicado. Si un horario vuelve a borrador, sus sesiones dejan de estar disponibles hasta que se publique de nuevo. Puedes cambiar los colores sin modificar el horario del centro.',
 'Restablecer colores':'Elimina únicamente tus colores personalizados y recupera los colores del catálogo. No cambia la selección de módulos ni las sesiones.',
 'Exportar a PDF':'Descarga las sesiones publicadas de tus módulos seleccionados, con sus colores, horas y aulas. La exportación no cambia ningún dato.',
 'Seleccionar módulos':'La selección se guarda en tu cuenta y se utiliza para generar el horario personal. Debes seleccionar al menos un módulo para acceder al horario desde esta pantalla.', 
 'DNI':'El sistema comprueba el formato y la letra de control. El DNI identifica a la persona y no puede repetirse entre alumnos, ni entre profesores de su propio catálogo.',
 'Nombre':'Se guarda como dato de identificación y aparece en los listados. Cambiarlo no crea otro registro ni modifica sus asociaciones; en ciclos y módulos se utiliza la denominación oficial.',
 'Primer apellido':'Se guarda por separado para poder buscar y ordenar los registros. No admite números ni caracteres ajenos al nombre.',
 'Segundo apellido':'Es opcional. Si no existe, se guarda vacío; no es necesario introducir un guion. Se conserva por separado del primer apellido.',
 'Apellidos':'Se muestran a partir de los apellidos registrados. Editarlos no altera el identificador de la persona ni sus relaciones.',
 'Correo electrónico':'Debe ser válido y único en las cuentas de acceso. Es el usuario del alumno y el destino del correo de alta o restablecimiento. Cambiar el correo de un alumno invalida su acceso anterior y envía nuevas credenciales al nuevo correo.',
 'Contraseña':'Las contraseñas se verifican mediante un hash con sal (scrypt), no se almacenan en texto claro. El administrador no puede consultarlas desde la aplicación; solo reiniciar las de los alumnos.',
 'Nueva contraseña':'Debe tener entre 8 y 128 caracteres, al menos una letra mayúscula y un número. No puede coincidir con la anterior. Al cambiarla se invalidan las sesiones y enlaces de recuperación previos.',
 'Confirmar contraseña':'Debe coincidir exactamente con la nueva contraseña, incluidas las mayúsculas. Solo se usa para comprobar la escritura; no se guarda por separado.',
 'Repetir contraseña':'Debe coincidir exactamente con la nueva contraseña. No se guarda por separado.',
 'Ciclos formativos':'En alumnos, cada ciclo tiene una matrícula con curso, grupo, turno, modalidad y módulos propios. En módulos, cada asociación establece el curso dentro del ciclo. Al retirar una asociación, se eliminan las matrículas de módulo y sesiones que ya no resulten compatibles; los otros ciclos se conservan.',
 'Ciclo y grupo':'Muestra el ciclo y el grupo de cada matrícula. El turno y la modalidad se conservan y pueden consultarse en Ver alumno. No se modifican las relaciones ni los horarios.',
 'Ciclo formativo':'Es la unidad de oferta académica. Sus grupos, turnos y módulos determinan las matrículas y horarios disponibles. Eliminar un ciclo elimina sus horarios y asociaciones; los módulos compartidos y las cuentas con otras matrículas se conservan.',
 'Curso':'El curso debe estar dentro de la duración del ciclo. Los módulos disponibles se determinan por su asociación al ciclo y curso, no únicamente por el curso indicado en el catálogo del módulo.',
 'Grupo':'Los grupos se definen en cada ciclo y se combinan con curso, turno y modalidad. Si hay alumnado matriculado, debes cambiar su matrícula antes de borrar el grupo; sin alumnado se eliminan sus horarios dependientes.',
 'Modalidad':'Se define en el ciclo y se guarda en cada matrícula. Presencial y a distancia comparten horario si coinciden ciclo, curso, grupo y turno. No puedes retirar una modalidad con alumnos matriculados sin cambiar primero sus matrículas.',
 'Turno':'El turno es independiente del grupo. Si se elimina un turno sin alumnado, desaparecen sus horarios dependientes; si tiene matrículas, hay que reasignarlas primero.',
 'Módulos matriculados':'Solo puedes seleccionar módulos vinculados al ciclo y curso de la matrícula. Los cambios eliminan las asociaciones de matrícula retiradas, pero no borran módulos del catálogo ni sesiones del horario compartido.',
 'Módulos pendientes de 1º':'Permite incluir módulos del primer curso que pertenecen al mismo ciclo, grupo, turno y modalidad. El alumno de segundo puede consultarlos junto a su matrícula habitual.',
 'Módulos pendientes':'Activa esta opción en una matrícula de segundo para habilitar módulos pendientes de primero. Al desactivarla se retiran esas matrículas de módulo, sin borrar los módulos del catálogo.',
 'Módulos que imparte':'Un profesor puede impartir varios módulos, pero un módulo solo admite un docente. La base de datos impide duplicar la asignación. Cambiar profesor conserva las sesiones y la publicación si no hay conflictos. Desvincular sin sustituto elimina las sesiones y retira los horarios publicados afectados; las matrículas se conservan.',
 'Módulos asociados':'Un módulo puede pertenecer a varios ciclos y tener un curso distinto en cada uno. Desvincularlo elimina las sesiones y matrículas de módulo incompatibles de ese ciclo, sin borrar el módulo ni sus otros vínculos.',
 'Código':'El código oficial debe ser único dentro del catálogo correspondiente. Las relaciones internas se mantienen mediante identificadores, de modo que corregir un código no obliga a recrear matrículas ni horarios.',
 'Descripción':'Texto informativo del ciclo, hasta 500 caracteres. Se puede actualizar sin modificar los módulos asociados ni los horarios.',
 'Duración':'Admite uno o dos cursos. Para reducir la duración se comprueba que no haya alumnos matriculados en los cursos que desaparecen; se retiran las estructuras y horarios que dejan de existir.',
 'Categoría':'Clasifica el ciclo y permite filtrarlo junto con su modalidad. Cambiar la categoría no altera automáticamente sus grupos, módulos ni horarios.',
 'Color':'Se usa para identificar visualmente ciclos y módulos. Cambiarlo no altera sus asociaciones ni horarios. El alumnado puede personalizar el color de sus propios módulos.',
 'Sesiones semanales':'Define el número de sesiones que necesita el módulo en cada horario. No se pueden superar al asignar sesiones. Para reducir el número por debajo de las ya asignadas, elimina primero las sobrantes; el sistema no decide cuáles borrar.',
 'Profesor asignado':'La asignación es exclusiva por módulo. Cambiar profesor conserva las sesiones y las publicaciones si el nuevo docente está disponible. Retirarla sin sustituto elimina las sesiones y puede retirar la publicación completa; se mantienen el módulo y las matrículas.',
 'Profesor':'Solo aparece el docente asociado al módulo. Al guardar se comprueba que no tenga otra sesión coincidente en ningún horario, aunque sea de otro ciclo.',
 'Módulo':'Debe estar asociado al ciclo y curso del horario y tener docente asignado. El servidor comprueba el máximo de sesiones semanales antes de guardar. Eliminar un módulo también retira sus sesiones y matrículas de módulo.',
 'Día':'El horario se organiza de lunes a viernes. Las horas efectivas dependen de la duración de la franja y de los recreos personalizados del día.',
 'Día de la semana':'En pantallas pequeñas permite consultar un día del horario. No modifica la configuración semanal.',
 'Franja horaria':'La hora depende de los recreos de ese día. No se permite ocupar una franja con otra sesión del mismo grupo ni solapar al profesor o al aula. Al modificar una sesión, el horario pasa a borrador.',
 'Franjas horarias':'Puedes asignar varias franjas libres sin superar el número semanal del módulo. El servidor valida cada franja, el aula y el profesor antes de guardar el conjunto.',
 'Aula':'Es un recurso compartido por los horarios. Se comprueba su disponibilidad por hora real, no solo por número de franja. Eliminar un aula elimina también las sesiones que la utilizan.',
 'Hora de inicio':'Modificarla recalcula las horas de todas las sesiones del grupo y turno. El cambio se rechaza si provoca conflictos de aula o profesor o si supera los límites del día.',
 'Duración de franja':'Afecta a todas las franjas lectivas del horario. Se comprueba que no queden sesiones fuera del día ni aparezcan conflictos con otros horarios.',
 'Duración del recreo':'Entre 5 y 60 minutos. Cada día puede heredar la duración general o tener un valor propio. Cambiarla recalcula las horas posteriores y comprueba la disponibilidad de aulas y profesores.',
 'Duración del recreo (min)':'Entre 5 y 60 minutos cuando está activo. Eliminar el recreo desde su menú conserva las sesiones y recalcula sus horas.',
 'Duración del segundo recreo (min)':'Entre 5 y 60 minutos cuando está activo. Puedes configurar otros recreos si quedan posiciones disponibles.',
 'Recreo después de la franja':'La posición se guarda por día. Mover el recreo recalcula las horas posteriores sin cambiar las asignaciones de módulos, aulas o docentes.',
 'Segundo recreo después de la franja':'No puede coincidir con otro recreo del mismo día. Las duraciones personalizadas se conservan al moverlo.',
 'Franjas al día':'Determina el número de intervalos lectivos disponibles. No se puede reducir si quedan sesiones asignadas fuera del nuevo horario.',
 'Nueva aula':'El nombre debe ser único y admite hasta 80 caracteres. Las sesiones referencian el aula por su identificador, no por el texto del nombre.',
 'Editar aula':'Cambiar el nombre mantiene las sesiones que hacen referencia al aula. Eliminarla elimina las sesiones dependientes.',
 'Nombre del grupo':'Debe ser único dentro del ciclo e independiente del turno. Se crean las combinaciones necesarias de curso, turno y modalidad para matricular alumnado.',
 'Nombre del turno':'Debe ser único dentro del ciclo. Se combina con los grupos y cursos existentes; al renombrarlo se conservan las matrículas y horarios.',
 'Nombre del archivo':'Se utiliza al descargar el PDF del horario personal. La exportación recoge las sesiones publicadas de los módulos seleccionados y no modifica los datos.',
 'Acciones':'Editar conserva la identidad del registro; eliminar puede retirar relaciones dependientes. El cuadro de confirmación indica las consecuencias de la operación concreta.',
 'HEX':'Seis dígitos hexadecimales precedidos de #. Solo cambia el color; en el horario personal se evita asignar el mismo color a dos módulos matriculados.',
 'R':'Componente rojo del color RGB, entre 0 y 255. Se combina con verde y azul para generar el código HEX.',
 'G':'Componente verde del color RGB, entre 0 y 255. Se combina con rojo y azul para generar el código HEX.',
 'B':'Componente azul del color RGB, entre 0 y 255. Se combina con rojo y verde para generar el código HEX.'
};
const long=new Set(['DNI','Correo electrónico','Contraseña','Nueva contraseña','Ciclos formativos','Módulos matriculados','Módulos pendientes de 1º','Módulos pendientes','Módulos que imparte','Módulos asociados','Código','Profesor']);
export function help(title,message,kind){const key=title.replace(/\s*\*$/,'').replace(/ \(opcional\)$/,'').trim();const text=message||messages[key];if(!text)return '';return '<button type="button" class="help-trigger" data-help="'+escapeHTML(text)+'" data-help-detail="'+escapeHTML(details[key]||text)+'" data-help-title="'+escapeHTML(key)+'" data-help-kind="'+(kind||(long.has(key)?'toggle':'tip'))+'" aria-label="Información: '+escapeHTML(key)+'" aria-expanded="false"><svg class="help-glyph" aria-hidden="true" viewBox="0 0 20 20" width="17" height="17" fill="none"><circle cx="10" cy="10" r="8" stroke="currentColor" stroke-width="1.25"/><path d="M7.5 7.5a2.5 2.5 0 1 1 3.75 2.165C10.4 10.15 10 10.7 10 11.6" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/><circle cx="10" cy="14.2" r=".8" fill="currentColor"/></svg></button>'}
export function helpLabel(title,id='',message,kind){return '<span class="help-label"><label'+(id?' for="'+escapeHTML(id)+'"':'')+'>'+escapeHTML(title)+'</label>'+help(title,message,kind)+'</span>'}
let current=null,serial=0,restoring=false;
function dismiss(restore=false){if(!current)return;const {trigger,panel}=current;current=null;if(trigger.classList.contains('help-trigger'))trigger.setAttribute('aria-expanded','false');trigger.removeAttribute('aria-describedby');trigger.removeAttribute('aria-controls');panel.remove();if(restore&&trigger.isConnected){restoring=true;trigger.focus({preventScroll:true});restoring=false}}
function place(){if(!current)return;const {trigger,panel}=current;if(!trigger.isConnected||!trigger.getClientRects().length){dismiss();return}const r=(trigger.querySelector('.help-glyph')||trigger).getBoundingClientRect(),width=panel.offsetWidth,height=panel.offsetHeight;const gap=10,below=r.bottom+gap,above=r.top-height-gap;const top=below+height<=innerHeight-8?below:Math.max(8,Math.min(above,innerHeight-height-8));Object.assign(panel.style,{left:Math.max(8,Math.min(r.left+r.width/2-width/2,innerWidth-width-8))+'px',top:top+'px'})}
function show(trigger,toggle){if(current?.trigger===trigger){if(toggle&&current.toggle)dismiss();else if(toggle&&!current.toggle){dismiss();show(trigger,true)}return}dismiss();const panel=document.createElement('section');panel.id='help-'+(++serial);panel.className='context-help '+(toggle?'context-toggle':'context-tip');panel.setAttribute('popover','manual');panel.setAttribute('role',toggle?'dialog':'tooltip');panel.setAttribute('aria-label',trigger.dataset.helpTitle||'Información');const icon='<span class="context-info" aria-hidden="true">i</span>';if(toggle)panel.innerHTML='<header>'+icon+'<strong>'+escapeHTML(trigger.dataset.helpTitle)+'</strong><button class="help-close" type="button" aria-label="Cerrar ayuda"><span class="close-symbol" aria-hidden="true"><svg viewBox="0 0 20 20" width="20" height="20" fill="none"><path d="M6 6l8 8m0-8-8 8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg></span></button></header><p>'+escapeHTML(trigger.dataset.helpDetail||trigger.dataset.help)+'</p>';else panel.innerHTML=icon+'<span>'+escapeHTML(trigger.dataset.help||trigger.dataset.hoverHint)+'</span>';const host=trigger.closest('dialog')||document.body;host.append(panel);current={trigger,panel,toggle};if(trigger.classList.contains('help-trigger'))trigger.setAttribute('aria-expanded','true');trigger.setAttribute(toggle?'aria-controls':'aria-describedby',panel.id);if(typeof panel.showPopover==='function')panel.showPopover();place();panel.querySelector('.help-close')?.addEventListener('click',()=>dismiss(true))}
if(typeof document!=='undefined'){
 document.addEventListener('pointerover',e=>{const t=e.target.closest('.help-trigger,[data-hover-hint]');if(t&&e.pointerType==='mouse'&&matchMedia('(hover:hover)').matches&&!current?.toggle)show(t,false)});
 document.addEventListener('pointerout',e=>{const t=e.target.closest('.help-trigger,[data-hover-hint]');if(t&&current?.trigger===t&&!current.toggle&&!t.contains(e.relatedTarget))dismiss()});
 document.addEventListener('pointerdown',()=>{if(current?.trigger.hasAttribute('data-hover-hint'))dismiss()},true);
 document.addEventListener('focusin',e=>{const t=e.target.closest('.help-trigger');if(t&&!restoring&&!current?.toggle)show(t,false)});
 document.addEventListener('focusout',e=>{if(current?.trigger===e.target&&!current.toggle)dismiss()});
 document.addEventListener('click',e=>{const t=e.target.closest('.help-trigger');if(t){e.preventDefault();e.stopPropagation();show(t,true)}else if(current&&!current.panel.contains(e.target))dismiss()},true);
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&current){e.preventDefault();e.stopImmediatePropagation();dismiss(true)}},true);
 document.addEventListener('scroll',place,true);window.addEventListener('resize',place);document.addEventListener('close',()=>dismiss(),true);
 // The application rerenders whole screens; discard a detached anchor immediately.
 new MutationObserver(()=>{if(current&&!current.trigger.isConnected)dismiss()}).observe(document.body,{childList:true,subtree:true});
}
