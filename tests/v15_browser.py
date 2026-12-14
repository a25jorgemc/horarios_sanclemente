"""New empty states, resource management and responsive layouts against real API."""
import base64,http.cookiejar,os,re,urllib.request,urllib.error
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.field_states_browser import bundle,ROOT
from tests.support import Fixture
from db import transaction


def run():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.set_default_timeout(5000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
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
        nav=page.get_by_role('navigation');dialog=page.locator('#dialog')
        def go(k):nav.locator('[data-page='+k+']').click()
        for width in (1440,390,320,768):
            page.set_viewport_size({'width':width,'height':844 if width<992 else 1000})
            for k,expected in [('students','alumnos'),('cycles','ciclos formativos'),('modules','módulos')]:
                go(k);page.locator('#query').fill('xyzzmissing')
                assert page.locator('.catalog-empty h3').inner_text()=='No se han encontrado '+expected
                assert page.locator('.catalog-empty .create').count()==0
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(width,k,'horizontal overflow')
                if k=='students' and width==1440:assert page.locator('thead').count()==1
                if k=='students' and width in (1440,390):page.screenshot(path='/tmp/v15-search-'+str(width)+'.png')
                page.locator('#query').fill('')
        page.set_viewport_size({'width':390,'height':844});go('cycles')
        page.locator('[data-action=groups]').first.click();dialog.get_by_role('button',name='Añadir grupo').click();dialog.locator('#f-name').fill('Z · Tarde');dialog.locator('[type=submit]').click();dialog.get_by_text('Z · Tarde',exact=True).wait_for();dialog.get_by_role('button',name='Editar grupo Z · Tarde').click();dialog.locator('#f-name').fill('Y · Tarde');dialog.locator('[type=submit]').click();dialog.get_by_text('Y · Tarde',exact=True).wait_for();dialog.get_by_role('button',name='Eliminar grupo Y · Tarde').click();dialog.locator('[type=submit]').click();dialog.get_by_text('Grupos de',exact=False).first.wait_for();assert not dialog.get_by_text('Y · Tarde',exact=True).count();dialog.locator('[data-action=close]').click()
        go('plans');assert page.locator('[data-action=roomCatalog] img.list-icon').count()==1;page.locator('[data-action=roomCatalog]').click();dialog.locator('[data-action=newRoom]').click();dialog.locator('#new-room-name').fill('Aula 9.9');dialog.locator('[data-action=addRoom]').click();dialog.get_by_text('Aula 9.9',exact=True).wait_for();dialog.get_by_role('button',name='Editar Aula 9.9').click();dialog.locator('#new-room-name').fill('Aula 9.8');dialog.locator('[data-action=addRoom]').click();dialog.get_by_text('Aula 9.8',exact=True).wait_for();dialog.get_by_role('button',name='Eliminar Aula 9.8').click();dialog.locator('[data-action=addRoom]').click();dialog.get_by_text('Aula 9.8',exact=True).wait_for(state='detached');dialog.get_by_role('button',name='Eliminar Aula 2.3').click();dialog.locator('[data-action=addRoom]').click();dialog.get_by_text('El aula tiene sesiones asignadas.',exact=False).wait_for();dialog.locator('[data-action=close]').click()
        # Empty DB states: remove students, lessons, groups/cycles/modules while keeping admin.
        with transaction() as d:
            d.run("DELETE FROM users WHERE role='student'");d.run('DELETE FROM lessons');d.run('DELETE FROM plans');d.run('DELETE FROM modules');d.run('DELETE FROM cycles')
        # Refresh via login, keeping the real HTTP bridge.
        page.locator('[data-action=account]').click();page.locator('[data-action=logout]').click();page.get_by_label('Correo electrónico').fill('admin@centro.test');page.get_by_label('Contraseña',exact=True).fill('AdminPrueba2026');page.get_by_role('button',name='Iniciar sesión').click();page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':894 if width==390 else 1000})
            for k,expected in [('students','alumnos'),('cycles','ciclos formativos'),('modules','módulos')]:
                go(k);assert page.locator('.catalog-empty h3').inner_text()=='Todavía no hay '+expected
                assert page.locator('.catalog-empty .create').count()==1
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                if width==390:
                    box=page.locator('.catalog-mobile-create .create').bounding_box();bottom=nav.bounding_box();assert box['y']+box['height']<=bottom['y']+1,(box,bottom)
                page.screenshot(path=f'/tmp/v15-empty-{k}-{width}.png')
        assert not errors,errors
        browser.close();print('V15: responsive empty and no-result screens, group and room CRUD, protected deletes, mobile navigation OK')

if __name__=='__main__':run()
