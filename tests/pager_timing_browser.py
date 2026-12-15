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
        # Check all catalog pagers, including empty and one-page searches.
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':900})
            for name in ('Alumnos','Ciclos formativos','Módulos'):
                nav.locator('[data-page='+{'Alumnos':'students','Ciclos formativos':'cycles','Módulos':'modules'}[name]+']').click()
                page.locator('[data-action=cards]:visible').click()
                q=page.locator('#query')
                if name!='Ciclos formativos':
                    assert pager.locator('[data-action=all]').count()==1
                    pager.locator('[data-action=all]').click()
                else:
                    assert not pager.locator('[data-action=all]').count()
                q.fill('Lucía' if name=='Alumnos' else 'Desarrollo de Aplicaciones Web' if name=='Ciclos formativos' else 'MP0612')
                assert not pager.locator('[data-action=all]').count()
                assert pager.locator('[aria-current=page]').inner_text()=='1'
                q.fill('zzzznonexistent');assert not pager.locator('[data-action=all]').count()
                q.fill('');assert pager.locator('[data-action=all]').count()==(name!='Ciclos formativos')
            nav.get_by_role('button',name='Horarios',exact=True).click()
            for control in page.locator('.numeric-control').all():
                boxes=control.evaluate("e=>{let i=e.querySelector('input'),s=e.querySelector('span:not(.spinner)');return [i,s].map(x=>({y:x.getBoundingClientRect().y,h:x.getBoundingClientRect().height,line:getComputedStyle(x).lineHeight}))}")
                assert abs(boxes[0]['y']-boxes[1]['y'])<0.6 and boxes[0]['h']==boxes[1]['h'] and boxes[0]['line']==boxes[1]['line'],boxes
            assert page.locator('.numeric-control').count()==2
            if width==1440: page.locator('.plan-timing').screenshot(path='/tmp/v14-timing.png')
        assert not errors,errors
        browser.close();print('V14: one/zero page and multi-page pagers, reset all state, desktop/mobile timing alignment OK')

if __name__=='__main__':run()
