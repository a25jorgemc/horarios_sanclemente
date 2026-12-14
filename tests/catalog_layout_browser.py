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
        # No loss of scroll position when a search has no matches.
        page.set_viewport_size({'width':1440,'height':650})
        page.locator('[data-action=cards]:visible').click()
        page.locator('[data-action=all]').click()
        page.evaluate('document.fonts.ready');page.locator('#query').focus()
        before=page.locator('#query').evaluate("el=>{window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'});const y=window.scrollY;el.value='zzzz-no-match';el.dispatchEvent(new Event('input',{bubbles:true}));return y}");assert before>300,before
        assert page.get_by_text('Sin resultados para esta búsqueda.').is_visible()
        after=page.evaluate('window.scrollY');assert abs(after-before)<2,(before,after)
        page.locator('#query').evaluate("el=>{el.value='';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        page.evaluate('window.scrollTo(0,0)')
        # Student card padding, toggle icon centers, account geometry and icon.
        card=page.locator('.record').first
        group=card.locator('.student-group>span:last-child').bounding_box();actions=card.locator('.actions').bounding_box()
        assert actions['y']-(group['y']+group['height'])>=15,(group,actions)
        for toggle in page.locator('.toggle').all():
            icon=toggle.locator('img').bounding_box();b=toggle.bounding_box();assert abs(icon['y']+icon['height']/2-b['y']-b['height']/2)<1
        account=page.locator('.account');initials=account.locator('span').first.bounding_box();name=account.locator('.account-name').bounding_box()
        assert abs(initials['y']+initials['height']/2-name['y']-name['height']/2)<1
        account.hover();assert page.locator('[data-action=logout] svg').is_visible()
        nav.get_by_role('button',name='Ciclos formativos',exact=True).click()
        # Three cycle cards across a row align separators and actions.
        cards=page.locator('.cycle-card');assert cards.count()==6
        for i in (0,3):
            sections=[cards.nth(j).locator('.cycle-modules').bounding_box()['y'] for j in range(i,i+3)]
            assert max(sections)-min(sections)<1,sections
            sections=[cards.nth(j).locator('.actions').bounding_box()['y'] for j in range(i,i+3)]
            assert max(sections)-min(sections)<1,sections
        cards.first.get_by_role('button',name='Grupos').click();assert dialog.get_by_role('button',name='Añadir grupo',exact=False).inner_text().startswith('＋');dialog.locator('[data-action=close]').first.click()
        for width in (1440,1024,1920):
            page.set_viewport_size({'width':width,'height':650})
            for section in ('Ciclos formativos','Alumnos','Módulos'):
                nav.get_by_role('button',name=section,exact=True).click();page.locator('[data-action=table]:visible').click()
                for row in page.locator('.table tbody tr').all():
                    centers=[x.bounding_box()['y']+x.bounding_box()['height']/2 for x in row.locator('.actions .btn').all()]
                    assert max(centers)-min(centers)<1,(section,width,centers)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(section,width)
        # A real protected association is rejected; the entire error stays visible.
        page.set_viewport_size({'width':1440,'height':500});nav.get_by_role('button',name='Ciclos formativos',exact=True).click();page.locator('[data-action=table]:visible').click()
        row=page.locator('.table tbody tr').filter(has_text='Desarrollo de Aplicaciones Web')
        row.locator('[data-action=linked]').first.click();pop=page.locator('#associated-popup')
        pop.locator('[data-module="1"]').click()
        feedback=pop.locator('.popup-feedback');feedback.wait_for(state='visible');assert 'sin ciclo compatible' in feedback.inner_text()
        box=pop.bounding_box();err=feedback.bounding_box();assert box['y']>=7 and box['y']+box['height']<=493,(box,err);assert err['y']+err['height']<=493
        page.locator('[data-action=dismissLinked]').click()
        nav.get_by_role('button',name='Horarios',exact=True).click()
        with transaction() as d: cib=d.one('SELECT id FROM cycles WHERE abbr=?',('CIB',))['id']
        page.locator('#f-pc').select_option(str(cib));assert page.locator('#f-pc').input_value()==str(cib)
        assert page.locator('#f-py option').count()==1 and page.locator('#f-py').input_value()=='1'
        assert not errors,errors
        browser.close()
        print('V7: scroll preservation, card spacing, aligned controls, account icon, groups, no wrapped table actions and visible unlink error: OK')

if __name__=='__main__':run()
