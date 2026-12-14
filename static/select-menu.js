// Display choices below their control, including inside the scrollable editor.
let openMenu
function dismiss(focus=false){
 if(!openMenu)return
 const {control,box}=openMenu
 openMenu=null
 control.removeAttribute('aria-controls')
 control.setAttribute('aria-expanded','false')
 box.remove()
 if(focus&&control.isConnected)control.focus()
}
function open(control){
 if(control.disabled)return
 if(openMenu?.control===control){dismiss(true);return}
 dismiss()
 const box=document.createElement('div')
 box.id='select-options'
 box.className='select-options'
 const roomMenu=control.name==='room'&&control.closest('.session-form');
 box.setAttribute('role',roomMenu?'group':'listbox');
 const list=roomMenu?document.createElement('div'):box;
 if(roomMenu){box.classList.add('room-select-options');const heading=document.createElement('div');heading.className='room-menu-heading';heading.textContent='Aulas disponibles';box.append(heading);list.className='room-choice-list';list.setAttribute('role','listbox');list.setAttribute('aria-label','Aulas');box.append(list);}
 box.setAttribute('aria-label',control.labels?.[0]?.textContent||control.getAttribute('aria-label')||'Opciones')
 for(const option of control.options){
  const btn=document.createElement('button')
  btn.type='button'
  btn.setAttribute('role','option')
  btn.setAttribute('aria-selected',String(option.selected))
  if(option.value===''&&control.required&&control.options.length>1)continue
  const text=document.createElement('span');text.className='option-text';text.textContent=option.textContent
  if(option.dataset.meta){const meta=document.createElement('small');meta.textContent=option.dataset.meta;text.append(meta)}
  if(option.dataset.short){const short=document.createElement('span');short.className='option-module-code';short.textContent=option.dataset.short;short.style.color=option.dataset.color||'#007bc4';btn.append(short);text.firstChild.textContent=option.textContent.slice(option.dataset.short.length+3)}
  btn.append(text)
  if(option.dataset.status){const status=document.createElement('span');status.className='option-status '+(option.dataset.tone||'neutral');status.textContent=option.dataset.status;btn.append(status)}
  btn.disabled=option.disabled
  btn.tabIndex=-1
  btn.onclick=()=>{
   const changed=control.value!==option.value
   control.value=option.value
   dismiss(true)
   if(changed)control.dispatchEvent(new Event('change',{bubbles:true}))
  }
  if(roomMenu){btn.classList.add('room-choice');if(option.value!==''&&!option.dataset.status){const status=document.createElement('span');status.className='option-status neutral';status.textContent='Selecciona una franja';btn.append(status)}}
  list.append(btn)
 }
 if(roomMenu){
  const actions=document.createElement('div');actions.className='room-menu-actions';const heading=document.createElement('div');heading.className='room-menu-heading';heading.textContent='Gestión de aulas';actions.append(heading);box.append(actions);
  const add=document.createElement('button');add.type='button';add.className='room-option-add';add.textContent='＋ Añadir aula';add.onclick=()=>{dismiss();const b=document.createElement('button');b.dataset.action='newRoom';document.body.append(b);b.click();b.remove()};actions.append(add);const manage=document.createElement('button');manage.type='button';manage.className='room-option-add';manage.textContent='Gestionar aulas';manage.onclick=()=>{dismiss();const b=document.createElement('button');b.dataset.action='manageRooms';document.body.append(b);b.click();b.remove()};actions.append(manage)
 }
 const host=control.closest('dialog')||document.body
 box.setAttribute('popover','manual')
 host.append(box)
 if(typeof box.showPopover==='function')box.showPopover()
 control.setAttribute('aria-controls',box.id)
 control.setAttribute('aria-expanded','true')
 openMenu={control,box}
 // The menu floats above the dialog content without moving the form.
 const rect=control.getBoundingClientRect(),below=innerHeight-rect.bottom-12,above=rect.top-12
 const max=Math.min(350,Math.max(below,above))
 const height=Math.min(box.scrollHeight,Math.max(72,max))
 const top=below>=height||below>=above?rect.bottom+5:rect.top-height-5
 Object.assign(box.style,{left:Math.max(8,Math.min(rect.left,innerWidth-Math.min(rect.width,innerWidth-16)-8))+'px',width:Math.min(rect.width,innerWidth-16)+'px',top:Math.max(8,top)+'px',maxHeight:Math.max(56,Math.min(350,below>=height||below>=above?below:above))+'px'})
 ;(box.querySelector('[aria-selected=true]:enabled')||box.querySelector('button:enabled'))?.focus({preventScroll:true})
}
document.addEventListener('pointerdown',e=>{
 const control=e.target.closest('select.form-select')
 if(control&&!control.multiple&&control.size<=1){
  e.preventDefault();control.focus();open(control)
 }else if(!e.target.closest('.select-options'))dismiss()
})
document.addEventListener('keydown',e=>{
 if(openMenu&&!openMenu.box.isConnected)dismiss()
 if(openMenu){
  if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();dismiss(true);return}
  if(e.key==='Tab'){dismiss(true);return}
  const keys=['ArrowDown','ArrowUp','Home','End']
  if(keys.includes(e.key)){
   e.preventDefault()
   const items=[...openMenu.box.querySelectorAll('button:enabled')]
   let i=items.indexOf(document.activeElement)
   i=e.key==='Home'?0:e.key==='End'?items.length-1:i+(e.key==='ArrowDown'?1:-1)
   items[Math.max(0,Math.min(i,items.length-1))]?.focus()
  }
 }else if(e.target.matches('select.form-select')&&['Enter',' ','ArrowDown','ArrowUp'].includes(e.key)){
  e.preventDefault();open(e.target)
 }
},true)
window.addEventListener('resize',()=>dismiss())
document.addEventListener('scroll',e=>{if(openMenu&&!openMenu.box.contains(e.target))dismiss()},true)
document.addEventListener('close',()=>dismiss(),true)
