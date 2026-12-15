"""Chromium: page jump, cancellation, destructive confirmation and student navigation."""
import base64, http.cookiejar, os, re, urllib.request, urllib.error
from unittest.mock import patch
from tests.field_states_browser import bundle, ROOT
from playwright.sync_api import sync_playwright
from tests.support import Client, Fixture
from db import initialize, transaction


def main():
    with Fixture() as f,sync_playwright() as pw:
        with patch.dict(os.environ, {'DEMO_DATA':'1'}): initialize()
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900});page.set_default_timeout(5000)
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
        html=html.replace('</head>','<style>'+css+'</style></head>');page.set_content(html)
        page.evaluate("()=>{window.fetch=async (path,opts={})=>{const r=await httpBridge(path,opts);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>JSON.parse(r.body)}}}")
        page.evaluate(bundle())
        def login(email,password):
            page.get_by_label('Correo electrónico').fill(email);page.get_by_label('Contraseña',exact=True).fill(password);page.get_by_role('button',name='Iniciar sesión').click()
        login('admin@centro.test','AdminPrueba2026');page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        nav=page.get_by_role('navigation');dialog=page.locator('#dialog');pager=page.locator('.pager')
        for name,max_page in [('Alumnos',5),('Módulos',10)]:
            nav.get_by_role('button',name=name,exact=True).click()
            for width in (1440,390):
                page.set_viewport_size({'width':width,'height':900})
                page.locator('[data-action=cards]:visible').click()
                ell=pager.locator('.pager-ellipsis').first;assert ell.evaluate('e=>getComputedStyle(e).cursor')=='text';ell.click();field=pager.locator('.pager-jump');assert field.evaluate('e=>e===document.activeElement');field.fill(str(max_page+1));field.press('Enter');assert pager.locator('[aria-current=page]').inner_text()=='1';assert not field.count()
                ell.click();field.fill('3');field.press('Enter');assert pager.locator('[aria-current=page]').inner_text()=='3'
                pager.locator('[data-number="1"]').click();ell.click();field.fill('2');field.press('Escape');assert pager.locator('[aria-current=page]').inner_text()=='1'
        page.set_viewport_size({'width':1440,'height':900})
        nav.get_by_role('button',name='Ciclos formativos',exact=True).click();page.locator('[data-action=table]:visible').click();row=page.locator('tbody tr').filter(has_text='Desarrollo de Aplicaciones Web');row.get_by_role('button',name='Eliminar').click();assert 'módulos exclusivos' in dialog.inner_text() and 'conservarán su cuenta' in dialog.inner_text();dialog.get_by_role('button',name='Cancelar').click();assert row.count()==1
        row.get_by_role('button',name='Eliminar').click();dialog.get_by_role('button',name='Eliminar ciclo').click();dialog.get_by_role('heading',name='Ciclo eliminado correctamente').wait_for();dialog.get_by_role('button',name='Entendido').click();assert not row.count()
        with transaction() as d:
            assert not d.one('SELECT id FROM cycles WHERE id=1');assert d.one('SELECT cohort FROM users WHERE id=2')['cohort']==7
        page.locator('[data-action=account]').click();page.get_by_role('button',name='Cerrar sesión').click()
        login('lucia@centro.test','AlumnoPrueba2026');page.get_by_label('Nueva contraseña').fill('MiNuevaClave2026');page.get_by_label('Repetir contraseña').fill('MiNuevaClave2026');page.get_by_role('button',name='Confirmar contraseña').click();page.get_by_role('button',name='Crear mi horario').click()
        assert page.get_by_role('button',name='Ver mi horario',exact=True).count()==1
        # A second admin session removes a module while the pupil has the app open.
        admin=Client(f);admin.login();admin.call('modules',{'id':4,'delete':True})
        cta=page.get_by_role('button',name='Ver mi horario',exact=True)
        if cta.is_enabled():cta.click()
        page.get_by_role('heading',name='Mis módulos',exact=True).wait_for();assert cta.is_disabled()
        page.get_by_role('navigation').get_by_role('button',name='Mi horario',exact=True).click();page.get_by_role('heading',name='Mi horario',exact=True).wait_for();assert not page.locator('.event').count()
        assert not errors,errors
        browser.close();print('V13: page jump desktop/mobile, delete/cancel, one student button, updated personal schedule OK')

if __name__=='__main__':main()
