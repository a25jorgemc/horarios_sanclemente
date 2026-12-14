"""Targeted v22 Playwright regression test against the disposable HTTP fixture.
Set OFFLINE_DOM=1 to run the real JS/CSS in a blank Chromium document with an
HTTP test adapter (no browser navigation). The adapter is test-only; the
normal mode exercises actual browser navigation and storage.
"""
import base64
import functools
import json
import os
import re
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.support import Client, Fixture

ROOT=Path(__file__).resolve().parents[1]


def offline(page,fixture):
    client=Client(fixture)
    def request(path,payload=None):
        # Real test HTTP client, including the fixture's session cookie and CSRF.
        try:
            return {'status':200,'body':client.call(path,payload)}
        except AssertionError as error:
            # The regression suite performs only valid HTTP operations here.
            return {'status':422,'body':{'error':str(error)}}
    page.expose_function('fixtureRequest',request)
    page.set_content('<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><main id="root"></main><dialog id="dialog"></dialog>')
    for name in ('bootstrap.min.css','style.css'):
        page.add_style_tag(content=(ROOT/'static'/name).read_text())
    @functools.lru_cache(None)
    def module(name):
        text=(ROOT/'static'/name).read_text()
        text=re.sub(r'([\'\"])\./([\w-]+\.js)\1',lambda m:m[1]+module(m[2])+m[1],text)
        return 'data:text/javascript;base64,'+base64.b64encode(text.encode()).decode()
    page.evaluate('''() => {
      const storage=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,String(v))}});
      window.fetch=async (url,opts={})=>{const r=await window.fixtureRequest(url.replace('/api/',''),opts.body?JSON.parse(opts.body):null);return {ok:r.status<400,status:r.status,json:async()=>r.body};};
    }''')
    # Keep local artwork in the test document without requiring a browser HTTP connection.
    assets={'/static/'+p.name:'data:'+('image/svg+xml' if p.suffix=='.svg' else 'image/png')+';base64,'+base64.b64encode(p.read_bytes()).decode() for p in (ROOT/'static').iterdir() if p.suffix in ('.svg','.png')}
    page.evaluate('''assets=>{const load=()=>{for(const img of document.querySelectorAll('img[src]')){const src=img.getAttribute('src');if(assets[src])img.src=assets[src];}};new MutationObserver(load).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});load();}''',assets)
    page.evaluate('async url => {await import(url)}',module('main.js'))


def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        d=page.locator('#dialog')
        shot_dir=os.getenv('SHOT_DIR')
        def shot(name):
            if shot_dir:
                path=Path(shot_dir);path.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(path/(name+'.png')))
        def center(button):
            b=button.bounding_box();x=button.locator('.close-symbol').bounding_box();assert abs(b['x']+b['width']/2-x['x']-x['width']/2)<1 and abs(b['y']+b['height']/2-x['y']-x['height']/2)<1,(b,x)
        assert page.locator('thead th').first.get_attribute('data-col')=='dni'
        nav('modules');assert page.locator('.tablebox').count()==1
        page.locator('[data-action=cards]').click();assert page.locator('.cards').count()==1
        nav('students');assert page.locator('.tablebox').count()==1
        nav('modules');assert page.locator('.cards').count()==1
        page.locator('[data-action=table]').click();assert page.locator('.tablebox').count()==1
        nav('cycles');assert page.locator('.tablebox').count()==1
        page.locator('.catalog-filter summary').click();page.locator('.facet-category[data-facet=category]').click()
        for value in ('Grado medio','Grado superior'):
            page.locator('.facet-value[data-value="'+value+'"]').click()
        selected=page.locator('.facet-submenu:visible .facet-value.selected');assert selected.count()==2
        a,b=[selected.nth(i).bounding_box() for i in range(2)]
        assert b['y']-a['y']-a['height']>=5,(a,b);shot('filters')
        page.locator('[data-action=clearFilters]').click()
        nav('students');page.locator('[data-action=add]:visible').first.click()
        email=d.locator('[name=email]');picker=d.locator('.student-cycle-picker summary');a,b=email.bounding_box(),picker.bounding_box()
        assert abs(a['y']-b['y'])<=1 and abs(a['height']-b['height'])<=1,(a,b)
        center(d.locator('header>button[data-action=close]'));shot('student-create');d.locator('header>button[data-action=close]').click()
        page.locator('[data-action=edit]:visible').first.click()
        assert d.locator('#enrollments').evaluate('(e)=>getComputedStyle(e).borderBottomWidth')=='0px'
        d.locator('[data-action=resetStudent]').click();reset=page.locator('.reset-confirm-dialog');assert reset.is_visible()
        assert reset.locator('header>*').first.get_attribute('class')=='danger-tick'
        center(reset.locator('.reset-dismiss'));shot('reset');reset.locator('.reset-dismiss').click();d.locator('header>button[data-action=close]').click()
        nav('teachers');linked=page.locator('.teacher-linked .linked-chip');assert linked.count()>1
        pair=page.locator('.teacher-linked:has(.linked-more)').first
        a,b=pair.locator('.linked-chip').bounding_box(),pair.locator('.linked-more').bounding_box()
        assert b['y']>=a['y']+a['height'] and abs(a['x']-b['x'])<1,(a,b);shot('teachers')
        page.locator('[data-action=delete]:visible').first.click();assert d.locator('header>*').first.get_attribute('class').endswith('danger-tick');center(d.locator('header>button[data-action=close]'));d.locator('header>button[data-action=close]').click()
        nav('plans');assert page.locator('[name=pm]').count()==0
        page.locator('[data-action=settings]:visible').first.click();field=d.locator('.recess-duration input').first
        down=d.locator('.recess-duration button[data-step="-1"]').first;up=d.locator('.recess-duration button[data-step="1"]').first
        for value,lower,upper in [('5',False,True),('6',True,True),('59',True,True),('60',True,False)]:
            field.fill(value);assert down.is_enabled()==lower and up.is_enabled()==upper,(value,down.is_enabled(),up.is_enabled())
        down.click();assert field.input_value()=='59';up.click();assert field.input_value()=='60';assert up.is_disabled();shot('recess');d.locator('header>button[data-action=close]').click()
        for width in (390,768,1440):
            page.set_viewport_size({'width':width,'height':900})
            for k in ('students','teachers','cycles','modules'):
                nav(k);assert page.locator('.tablebox').count()==1
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(k,width,page.evaluate('document.documentElement.scrollWidth'))
            nav('modules');page.locator('[data-action=cards]').click();nav('students');nav('modules');assert page.locator('.cards').count()==1;page.locator('[data-action=table]').click()
        assert not errors,errors
        browser.close();print('v22: Chromium DOM/layout, preferences, filter spacing, alignment, danger, module stacking, recess limits and responsive widths OK')
if __name__=='__main__':main()
