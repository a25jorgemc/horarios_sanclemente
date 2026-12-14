"""V7 layout and search regressions with the real local test API."""
import base64
import math
import http.cookiejar
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from tests.field_states_browser import bundle, ROOT
from tests.support import Fixture
from db import initialize, transaction


def run():
    with Fixture() as f,sync_playwright() as pw:
        with patch.dict(os.environ, {'DEMO_DATA':'1'}): initialize()
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.set_default_timeout(5000)
        errors=[];posts=[];page.on('pageerror',lambda e:errors.append(str(e)))
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def bridge(source,path,opts):
            if opts.get('method')=='POST': posts.append(path)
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
        page.get_by_label('Correo electrónico').fill('admin@centro.test');page.get_by_label('Contraseña',exact=True).fill('AdminPrueba2026');page.get_by_role('button',name='Iniciar sesión').click();page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        nav=page.get_by_role('navigation');dialog=page.locator('#dialog');pager=page.locator('.pager')
        # Desktop student action lives outside the panel, below the metrics.
        student_button=page.locator('.student-create-row');assert student_button.is_visible()
        assert student_button.bounding_box()['y']>=page.locator('.metrics').bounding_box()['y']+page.locator('.metrics').bounding_box()['height']
        assert student_button.bounding_box()['y']+student_button.bounding_box()['height']<=page.locator('.catalog>.panel').bounding_box()['y']
        # Create a shared module, choosing a distinct year in each association.
        nav.get_by_role('button',name='Módulos',exact=True).click()
        page.locator('[data-action=add]:visible').click()
        dialog.locator('.association-details summary').click()
        dialog.locator('input[name=cycles][value="1"]').check()
        dialog.locator('[name=association-year-1]').select_option('1')
        dialog.locator('input[name=cycles][value="2"]').check()
        dialog.locator('[name=association-year-2]').select_option('2')
        assert dialog.locator('.association-summary .chip').count()==2
        assert dialog.locator('.association-tags').count()==0
        assert dialog.locator('[name=association-year-1]').bounding_box()['height']<=32
        dialog.locator('.association-details summary').click()
        dialog.locator('#f-name').fill('Módulo compartido V8')
        dialog.locator('#f-code').fill('TEST-V8')
        dialog.locator('#f-weekly').fill('2')
        dialog.locator('#f-teacher_name').fill('Docente V9')
        dialog.locator('[type=submit]').click()
        dialog.get_by_text('Módulo creado correctamente').wait_for()
        dialog.get_by_role('button',name='Entendido').click()
        with transaction() as d:
            mid=d.one('SELECT id FROM modules WHERE code=?',('TEST-V8',))['id']
            assert d.one('SELECT t.name FROM teachers t JOIN modules m ON m.teacher=t.id WHERE m.id=?',(mid,))['name']=='Docente V9'
            assert d.rows('SELECT cycle,year FROM module_cycles WHERE module=? ORDER BY cycle',(mid,))==[{'cycle':1,'year':1},{'cycle':2,'year':2}]
        # Modify a course in the cycle dialog and verify the DB association.
        nav.get_by_role('button',name='Ciclos formativos',exact=True).click()
        create=page.locator('.catalog-cycles > .bar [data-action=add]');assert create.is_visible()
        assert create.bounding_box()['y']<page.locator('.tools').bounding_box()['y']
        assert create.bounding_box()['y']<page.locator('.cards').bounding_box()['y']
        card=page.locator('.cycle-card').filter(has_text='Desarrollo de Aplicaciones Web')
        assert card.locator('[data-action=groups] img').evaluate('el=>getComputedStyle(el).filter')=='brightness(0)'
        card.locator('[data-action=edit]').click()
        # Colour popover is outside the dialog on wide screens, and draft changes do not resize it.
        page.set_viewport_size({'width':1680,'height':1000})
        trigger=dialog.locator('#cycle-color-trigger');pop=dialog.locator('#cycle-color-pop')
        old=dialog.locator('#f-color').input_value();before=dialog.bounding_box()
        trigger.click();pop.wait_for(state='visible');assert pop.bounding_box()['x']>=before['x']+before['width']
        pop.locator('#draft-hex').fill('6D28D9');assert dialog.locator('#f-color').input_value()==old
        assert abs(dialog.bounding_box()['height']-before['height'])<1
        pop.get_by_role('button',name='Aplicar',exact=True).click();assert dialog.locator('#f-color').input_value()=='#6D28D9';assert not pop.is_visible()
        trigger.click();pop.get_by_role('button',name='Restablecer azul').click();assert pop.locator('#draft-hex').input_value()=='007BC4'
        pop.get_by_role('button',name='Aplicar',exact=True).click();assert dialog.locator('#f-color').input_value()=='#007BC4'
        trigger.click();pop.locator('#draft-hex').fill('6D28D9');pop.get_by_role('button',name='Aplicar',exact=True).click()
        page.set_viewport_size({'width':390,'height':844});trigger.click();pop.wait_for(state='visible');bounds=pop.bounding_box();assert bounds['x']>=0 and bounds['x']+bounds['width']<=390 and bounds['y']+bounds['height']<=844
        pop.get_by_role('button',name='Aplicar',exact=True).click();page.set_viewport_size({'width':1440,'height':1000})
        dialog.locator('.association-details summary').click()
        dialog.locator('[name=association-year-'+str(mid)+']').select_option('2')
        dialog.locator('.association-details summary').click()
        dialog.locator('[type=submit]').click()
        dialog.get_by_text('Cambios guardados correctamente').wait_for()
        dialog.get_by_role('button',name='Entendido').click()
        with transaction() as d:
            assert d.one('SELECT year FROM module_cycles WHERE cycle=1 AND module=?',(mid,))['year']==2
            assert d.one('SELECT color FROM cycles WHERE id=1')['color']=='#6D28D9'
        assert not errors,errors
        browser.close()
        print('V9: year per association, typed teacher, create button, color picker (desktop/mobile): OK')

if __name__=='__main__':run()
