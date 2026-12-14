"""Verify session color menus in both roles using Chromium and actual HTTP API."""
import base64,http.cookiejar,re,urllib.request,urllib.error
from tests.field_states_browser import bundle,ROOT
from tests.support import Fixture
from playwright.sync_api import sync_playwright
from db import transaction

def run():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(7000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def bridge(source,path,opts):
            req=urllib.request.Request(f.url+path,data=opts.get('body','').encode() if opts.get('method')=='POST' else None,headers=opts.get('headers',{}),method=opts.get('method','GET'))
            try:r=opener.open(req)
            except urllib.error.HTTPError as e:r=e
            return {'status':r.status,'body':r.read().decode()}
        page.expose_binding('httpBridge',bridge)
        html=(ROOT/'index.html').read_text();html=re.sub(r'<link rel="stylesheet"[^>]+>','',html);html=re.sub(r'<script[^>]+></script>','',html)
        css=(ROOT/'bootstrap.min.css').read_text()+(ROOT/'style.css').read_text();css=css.replace('/static/inter.woff2','data:font/woff2;base64,'+base64.b64encode((ROOT/'inter.woff2').read_bytes()).decode())
        # Serve local design assets via the bridge for real visual checks.
        html=html.replace('</head>','<style>'+css+'</style></head>');page.set_content(html)
        page.evaluate("()=>{window.fetch=async (path,opts={})=>{const r=await httpBridge(path,opts);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>JSON.parse(r.body)}}}")
        assets={f'/static/{p.name}':'data:'+('image/svg+xml' if p.suffix=='.svg' else 'image/png')+';base64,'+base64.b64encode(p.read_bytes()).decode() for p in ROOT.iterdir() if p.suffix in ('.svg','.png')}
        page.evaluate("assets=>{const sync=()=>{for(const n of document.images){const v=assets[n.getAttribute('src')];if(v)n.src=v}};new MutationObserver(sync).observe(document.body,{subtree:true,childList:true});sync()}",assets)
        page.evaluate(bundle());page.get_by_label('Correo electrónico').fill('admin@centro.test');page.get_by_label('Contraseña',exact=True).fill('AdminPrueba2026');page.get_by_role('button',name='Iniciar sesión').click();page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        page.locator('nav [data-page=plans]').click();page.locator('.event[data-action=lessonSelected]').first.click();menu=page.locator('#lesson-menu');assert menu.locator('[data-action=lesson]').count()>=1 and menu.locator('[data-action=removeLesson]').count()>=1
        mid=int(menu.locator('[data-action=lessonColor]').get_attribute('data-id'));menu.locator('[data-action=lessonColor]').click();pop=page.locator('#cycle-color-pop:popover-open');pop.wait_for();assert menu.is_visible();pop.locator('#draft-hex').fill('B82765');assert menu.is_visible();page.screenshot(path='/tmp/v18-admin.png');pop.locator('#color-apply').click();pop.wait_for(state='detached');assert not menu.count()
        with transaction() as d:assert d.one('SELECT color FROM modules WHERE id=?',(mid,))['color']=='#B82765'
        page.locator('[data-action=account]').click();page.locator('[data-action=logout]').click();page.get_by_label('Correo electrónico').fill('lucia@centro.test');page.get_by_label('Contraseña',exact=True).fill('AlumnoPrueba2026');page.get_by_role('button',name='Iniciar sesión').click();page.get_by_label('Nueva contraseña').fill('MiNuevaClave2026');page.get_by_label('Repetir contraseña').fill('MiNuevaClave2026');page.get_by_role('button',name='Confirmar contraseña').click();page.get_by_role('button',name='Crear mi horario').click();page.locator('nav [data-page=week]').click()
        event=page.locator('[data-session-color]').first;event.wait_for();mid=int(event.get_attribute('data-id'));gid=int(event.get_attribute('data-cohort'));selector=f'[data-session-color][data-id="{mid}"][data-cohort="{gid}"]';event=page.locator(selector).first
        event.locator('strong').click();pop.wait_for();pop.locator('#draft-hex').fill('123456');page.screenshot(path='/tmp/v18-student.png');pop.locator('#color-apply').click();pop.wait_for(state='detached');assert page.locator(selector).evaluate_all("es=>es.every(e=>e.style.getPropertyValue('--c')==='#123456')")
        with transaction() as d:assert d.one('SELECT color FROM enrollments WHERE student=2 AND module=? AND cohort=?',(mid,gid))['color']=='#123456'
        # Mobile event opens the same picker, entirely inside the viewport.
        page.set_viewport_size({'width':390,'height':844});event=page.locator(selector).first;event.locator('strong').click();pop.wait_for();assert pop.evaluate('e=>e.getBoundingClientRect().right<=innerWidth && e.getBoundingClientRect().bottom<=innerHeight');pop.locator('[data-action=resetColor]').click();pop.locator('#color-apply').click();pop.wait_for(state='detached')
        with transaction() as d:assert d.one('SELECT color FROM enrollments WHERE student=2 AND module=? AND cohort=?',(mid,gid))['color'] is None
        assert not errors,errors;browser.close();print('V18 session colours: administrator, student, mobile, persistence and reset OK')
if __name__=='__main__':run()
