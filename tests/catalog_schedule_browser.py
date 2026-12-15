"""V6 regressions in Chromium with the real local test API."""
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
        # Every catalog uses six items per page and three columns on desktop.
        print("Testing catalog",flush=True)
        for name,count in [('Alumnos',25),('Ciclos formativos',6),('Módulos',58)]:
            nav.get_by_role('button',name=name,exact=True).click();page.locator('[data-action=cards]:visible').click()
            cards=page.locator('.catalog .cards .record');assert cards.count()==min(6,count),(name,cards.count())
            assert len(page.locator('.catalog .cards').evaluate('el=>getComputedStyle(el).gridTemplateColumns.split(" ")'))==3
            if count>6:
                last=math.ceil(count/6);assert [x.inner_text() for x in pager.locator('[data-action=page]').all()]==['1','2',str(last)]
                assert pager.locator('.pager-ellipsis').count()==1
                pager.locator(f'[data-number="{last}"]').click();assert cards.count()==count-(last-1)*6;assert not pager.locator('[data-action=next]').count()
                pager.locator('[data-number="1"]').click();assert cards.count()==6
            # No mutation or result box if save with no changes or after undo.
            print(name,"pagination OK",flush=True)
            cards.first.get_by_role('button',name='Editar',exact=True).click();before=len(posts)
            label=dialog.get_by_label('Nombre',exact=True);original=label.input_value();label.fill(original+' temporal');label.fill(original)
            dialog.get_by_role('button',name='Guardar cambios').click();dialog.wait_for(state='hidden');assert len(posts)==before,(name,posts[before:])
        nav.get_by_role('button',name='Horarios',exact=True).click()
        print("Testing schedules",flush=True)
        assert page.locator('.timetable-panel').get_by_role('button',name='Configurar',exact=True).count()==0
        assert page.locator('.merged-cell .event').count()>=1
        first=page.locator('.merged-cell .event').first;assert '2 sesiones' in first.inner_text();assert len(first.get_attribute('data-ids').split(','))==2
        assert first.locator('.event-code').inner_text().startswith('· MP')
        first.click();assert page.locator('#lesson-menu [data-action=lesson]').count()==2;page.locator('h1').click()
        assert page.locator('.schedule-legend-item b').count()>0
        assert not page.locator('.schedule-legend-item b').first.inner_text().startswith('MP')
        assert first.bounding_box()['height']>page.locator('.time[data-slot="0"]').bounding_box()['height']*1.7
        if os.getenv('V10_SCREENSHOTS'):page.screenshot(path='/tmp/horarios-v10-grid.png',full_page=True)
        for w in (1440,1920,1024,390):
            page.set_viewport_size({'width':w,'height':1000});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),w
            if w>=1440:
                widths=[page.locator('#f-'+n).bounding_box()['width'] for n in ('pc','py','pg')]
                assert all(abs(a-b)<2 for a,b in zip(widths,[360,200,200])),widths
                assert abs(page.locator('.segmented-time').bounding_box()['width']-200)<2
                assert abs(page.locator('.numeric-control').first.bounding_box()['width']-220)<2
        page.set_viewport_size({'width':1440,'height':1000})
        page.get_by_role('button',name='Añadir sesión',exact=False).first.click();dialog.get_by_role('heading',name='Añadir sesión').wait_for()
        assert abs(dialog.bounding_box()['width']-688)<2
        assert dialog.locator('#f-day').bounding_box()['y']==dialog.locator('.slot-details summary').bounding_box()['y']
        assert dialog.locator('input[name=slots]').count()==6
        assert not dialog.get_by_role('button',name='Guardar sesión').is_enabled()
        if os.getenv('V6_SCREENSHOTS'):
            page.screenshot(path='/tmp/horarios-v6-session.png');print('Session bounds',dialog.bounding_box(),flush=True)
        dialog.locator('#f-module').click();menu=dialog.locator('#select-options');assert menu.is_visible();assert menu.locator('button:disabled').count()>0
        menu.locator('button:enabled').first.click();dialog.locator('#f-day').select_option('4')
        dialog.locator('.slot-details summary').click();assert dialog.locator('.slot-details .option-status').count()==6;assert dialog.locator('input[name=slots]:disabled').count()>0
        dialog.locator('input[name=slots]:enabled').last.check()
        dialog.locator('#f-room').click();assert menu.is_visible();assert menu.locator('.option-status.ok').count()>0;menu.get_by_role('button',name='＋ Añadir aula',exact=True).click();dialog.locator('#new-room-name').fill('Aula 3.1');
        if os.getenv('V10_SCREENSHOTS'):page.screenshot(path='/tmp/horarios-v10-room.png')
        dialog.locator('[data-action=addRoom]').click();dialog.locator('.room-create-panel').wait_for(state='hidden');assert dialog.locator('#f-room option:checked').inner_text()=='Aula 3.1'
        assert dialog.get_by_role('button',name='Guardar sesión').is_enabled()
        with transaction() as d: before=d.rows('SELECT * FROM lessons ORDER BY id')
        dialog.get_by_role('button',name='Guardar sesión').click()
        if dialog.locator('#accept').count(): dialog.locator('#accept').check();dialog.get_by_role('button',name='Guardar sesión').click()
        dialog.wait_for(state='hidden');assert page.locator('.break-feedback').is_visible()
        with transaction() as d: after=d.rows('SELECT * FROM lessons ORDER BY id')
        assert len(after)==len(before)+1
        created=after[-1]
        # Editing an existing lesson without changes must not delete/recreate it or unpublish the plan.
        print("Created lesson",flush=True)
        event=page.locator('[data-action=lessonSelected][data-ids]').filter(has_text='Aula 3.1');event.click();page.locator('#lesson-menu [data-action=lesson][data-id="'+str(created['id'])+'"]').click()
        assert dialog.get_by_role('heading',name='Editar sesión').is_visible();before=len(posts)
        dialog.get_by_role('button',name='Guardar cambios').click();dialog.wait_for(state='hidden');assert len(posts)==before
        with transaction() as d: assert d.rows('SELECT * FROM lessons ORDER BY id')==after
        # Mobile multiple-franja selection is retained in a dropdown, per the mobile Figma.
        print("Testing mobile",flush=True)
        page.set_viewport_size({'width':390,'height':844});page.get_by_role('button',name='Añadir sesión',exact=False).first.click()
        assert dialog.locator('.session-slot-multi').count()==1
        dialog.locator('#f-module').select_option(dialog.locator('#f-module option:not(:disabled)').nth(1).get_attribute('value'))
        dialog.locator('#f-day').select_option('3');dialog.locator('.slot-details summary').click()
        available=dialog.locator('.session-slot-options input:not(:disabled)');assert available.count()>=2
        available.nth(0).check();available.nth(1).check();assert dialog.locator('input[name=slots]:checked').count()==2
        dialog.locator('.slot-details summary').click();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        dialog.get_by_role('button',name='Cancelar').click();assert not errors,errors
        browser.close()
        print('V6: 3 columnas/6 registros, última página y elipsis, guardado sin cambios sin POST, tamaños de filtros, franjas/aulas disponibles, alta de sesión y multiselección móvil: OK')

if __name__=='__main__':run()
