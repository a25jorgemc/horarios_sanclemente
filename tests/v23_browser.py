"""Chromium regression coverage for v23. OFFLINE_DOM=1 uses the v22 API adapter."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.support import Client,Fixture
from tests.v22_browser import offline


def main():
    with Fixture() as f,sync_playwright() as pw:
        admin=Client(f);admin.login()
        cid=admin.call('cycles',dict(name='Ciclo vacío de prueba',code='TEST23C',abbr='VAC',category='Grado medio',color='#112233',duration_years=2,modalities=['Presencial'],modules=[],initial_group='A',initial_turn='Mañana'))['id']
        group=next(g for g in admin.call('state')['data']['groups'] if g['cycle']==cid)
        admin.call('cycleStructure',dict(cycle=cid,kind='group',id=group['id'],delete=True))
        mid=admin.call('modules',dict(name='Módulo libre de prueba',code='TEST23M',color='#112233',year=1,weekly=1,cycles=[1,2,3]))['id']
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        d=page.locator('#dialog')
        def center(button):
            b=button.bounding_box();x=button.locator('.close-symbol svg').bounding_box();assert abs(b['x']+b['width']/2-x['x']-x['width']/2)<1 and abs(b['y']+b['height']/2-x['y']-x['height']/2)<1,(b,x)
            assert button.locator('.close-symbol').evaluate("e=>getComputedStyle(e,'::before').content")=='none'
        def shot(name):
            if os.getenv('SHOT_DIR'):
                path=Path(os.environ['SHOT_DIR']);path.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(path/(name+'.png')))
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':900});nav('students');page.locator('[data-action=add]:visible').first.click()
            center(d.locator('header>button[data-action=close]'))
            picker=d.locator('.student-cycle-picker summary');placeholder=picker.locator('.placeholder-text');a,b=picker.bounding_box(),placeholder.bounding_box()
            assert abs(a['y']+a['height']/2-b['y']-b['height']/2)<1,(a,b)
            below=d.locator('#module-grid');before=below.bounding_box();height=d.evaluate('e=>e.scrollHeight')
            picker.click();pop=d.locator('.student-cycle-picker .association-options:popover-open');pop.wait_for()
            after=below.bounding_box();assert abs(before['y']-after['y'])<1,(before,after);assert d.evaluate('e=>e.scrollHeight')==height
            bounds=pop.bounding_box();assert bounds['x']>=0 and bounds['x']+bounds['width']<=width+1 and bounds['y']>=0 and bounds['y']+bounds['height']<=901,bounds
            shot('student-overlay-'+str(width));pop.locator('input[name=student-cycle]').first.check();assert pop.locator('input[name=student-cycle]:checked').count()==1;page.keyboard.press('Escape');assert pop.count()==0 and d.is_visible();d.locator('header>button[data-action=close]').click()
        page.set_viewport_size({'width':1440,'height':1000});nav('teachers');page.locator('[data-action=add]:visible').first.click();d.locator('.teacher-cycle summary').first.click()
        available=d.locator('.teacher-module-option:has(input:enabled)').first
        # Open the section containing the fixture module, irrespective of alphabetical cycle order.
        free=d.locator(f'input[name=teacher-module][value="{mid}"]').first;free.evaluate('e=>e.closest("details").open=true');free.check();row=free.locator('xpath=..');code=row.locator('.teacher-module-code');name=row.locator('.teacher-module-name')
        a,b=name.bounding_box(),code.bounding_box();assert b['x']>=a['x']+a['width']-1 and abs(b['y']+b['height']/2-a['y']-a['height']/2)<1,(a,b)
        assert row.evaluate('e=>getComputedStyle(e).backgroundColor') in ('rgba(0, 0, 0, 0)','rgb(245, 249, 252)','rgb(255, 255, 255)')
        assert d.locator('input[name=teacher-module][value="1"]').first.is_disabled();assert d.locator('.teacher-module-owner').count()>0
        shot('teacher-modules');d.locator('header>button[data-action=close]').click();page.locator('[data-action=cards]').click();assert page.locator('.teacher-record .cycle-modules button').count()>0
        page.locator('.teacher-record .cycle-modules button').first.click();pop=page.locator('#associated-popup');center(pop.locator('.popup-close'));center(pop.locator('.linked-row .danger').first);shot('teacher-popup');pop.locator('.popup-close').click()
        nav('modules');page.locator('#query').fill('TEST23M');row=page.locator('tbody tr').first;assert row.locator('.linked-chip').count()==1;assert row.get_by_role('button',name='+2 más').count()==1
        row.get_by_role('button',name='+2 más').click();pop=page.locator('#associated-popup');assert pop.locator('.linked-row').count()==3;center(pop.locator('.popup-close'));center(pop.locator('.linked-row .danger').first);pop.locator('.popup-close').click()
        page.locator('[data-action=cards]').click();page.locator('.module-record .cycle-modules button').click();assert page.locator('#associated-popup .linked-row').count()==3;page.locator('#associated-popup .popup-close').click();shot('module-card')
        nav('plans');page.locator('#f-pc').click();page.locator('#select-options').get_by_role('option',name='VAC · Ciclo vacío de prueba',exact=False).click();page.locator('.unconfigured-plan .empty-plan').wait_for();assert page.locator('.unconfigured-plan .week').count()==1;assert page.locator('[data-action=roomCatalog]').count()==0;assert page.locator('[data-action=goCycleStructure]').count()==1;shot('empty-timetable')
        page.locator('[data-action=goCycleStructure]').click();assert d.get_by_role('heading',name='Grupos y turnos de VAC').is_visible();d.locator('header>button[data-action=close]').click();assert not errors,errors
        browser.close();print('v23: dropdown overlay, SVG centering, teacher checkbox layout/ownership, cards and cycle overflow, empty timetable verified')
if __name__=='__main__':main()
