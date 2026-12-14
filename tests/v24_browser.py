"""Visual geometry and interaction regression against the production JS/CSS."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.support import Client, Fixture
from tests.v22_browser import offline


def main():
    with Fixture() as f, sync_playwright() as pw:
        admin=Client(f);admin.login()
        v=dict(name='Ciclo vacío v24',code='TEST24C',abbr='VAC24',category='Grado medio',color='#112233',duration_years=2,modalities=['Presencial'],modules=[],initial_group='A',initial_turn='Mañana')
        cid=admin.call('cycles',v)['id']
        mid=admin.call('modules',dict(name='Módulo disponible v24',code='TEST24M',color='#112233',year=1,weekly=1,cycles=[1]))['id']
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        d=page.locator('#dialog')
        def close():d.locator('header>button[data-action=close]').click()
        def box(loc):return loc.bounding_box()
        def cy(b):return b['y']+b['height']/2
        def shot(name):
            if os.getenv('SHOT_DIR'):
                path=Path(os.environ['SHOT_DIR']);path.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(path/(name+'.png')))
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1000});nav('students');page.locator('[data-action=add]:visible').first.click()
            picker=d.locator('.student-cycle-picker summary');placeholder=picker.locator('.placeholder-text');a,b=box(picker),box(placeholder);assert abs(cy(a)-cy(b))<=.5,(a,b)
            email=d.locator('[name=email]');assert abs(box(email)['height']-a['height'])<=1,(box(email),a)
            if width>991:assert abs(box(email)['y']-a['y'])<=1,(box(email),a)
            for label in d.locator('.student-fields .help-label').all():
                assert abs(cy(box(label.locator('label')))-cy(box(label.locator('svg'))))<=.5
            help=d.locator('.student-cycle-picker .help-trigger');help.hover();page.locator('.context-tip').wait_for();help.click();page.locator('.context-toggle').wait_for();page.locator('.context-toggle .help-close').click()
            before=box(d.locator('#module-grid'));picker.click();pop=d.locator('.student-cycle-picker .association-options:popover-open');pop.wait_for();after=box(d.locator('#module-grid'));assert abs(before['y']-after['y'])<=1,(before,after)
            row=pop.locator('.student-cycle-option').first;assert abs(cy(box(row.locator('input')))-cy(box(row.locator(':scope>span'))))<=.5
            shot('student-picker-'+str(width));row.locator('input').check();page.keyboard.press('Escape');
            label=d.locator('.student-membership .help-label').first;shot('student-selected-'+str(width));assert abs(cy(box(label.locator('label')))-cy(box(label.locator('svg'))))<=.5,(label.evaluate('e=>e.outerHTML'),box(label.locator('label')),box(label.locator('svg')),label.evaluate('e=>[getComputedStyle(e).alignItems,...Array.from(e.children).map(c=>[getComputedStyle(c).marginTop,getComputedStyle(c).marginBottom,getComputedStyle(c).alignSelf])]'));close()
        page.set_viewport_size({'width':1440,'height':1000});nav('teachers');page.locator('[data-action=cards]').click();card=page.locator('.teacher-record').first
        def spacing(card):
            section=card.locator('.cycle-modules');r=box(section);a=box(section.locator('strong'));b=box(section.locator('button'))
            assert abs(cy(a)-cy(b))<=.5,(a,b)
            assert b['y']-r['y']>=12 and r['y']+r['height']-b['y']-b['height']>=12,(r,b)
            return r
        r=spacing(card);header=box(card.locator('.student-head'));assert r['y']>=header['y']+header['height']-.5;shot('teacher-card')
        page.locator('[data-action=add]:visible').first.click();free=d.locator(f'input[name=teacher-module][value="{mid}"]').first;free.evaluate('e=>e.closest("details").open=true');free.check();row=free.locator('xpath=..');a,b=box(row.locator('.teacher-module-name')),box(row.locator('.teacher-module-code'));assert abs(cy(a)-cy(b))<=.5 and b['x']>=a['x']+a['width'],(a,b)
        assert row.evaluate('e=>parseFloat(getComputedStyle(e).borderTopWidth)')==1
        assert row.locator('xpath=../..').locator('.teacher-cycle-count').inner_text().startswith('1 /');shot('teacher-selection');close()
        nav('modules');page.locator('[data-action=cards]').click();spacing(page.locator('.module-record').first);shot('module-card')
        nav('cycles');page.locator('[data-action=add]:visible').first.click();code=d.locator('.field:has(.xunta-link)');a,b,c=[box(code.locator(x)) for x in ('label','.help-trigger','.xunta-link')];assert a['x']+a['width']<=b['x'] and b['x']+b['width']<=c['x'],(a,b,c);assert abs(cy(a)-cy(b))<=1
        for name,val in [('name','Ciclo UI prueba'),('code','TEST24UI'),('description','Prueba de creación obligatoria')]:d.locator('[name='+name+']').fill(val)
        for name,val in [('duration_years','1'),('category','Grado medio')]:d.locator('[name='+name+']').select_option(val);d.locator('[name='+name+']').dispatch_event('change')
        submit=d.locator('[type=submit]');assert submit.is_disabled();d.locator('[name=initial_group]').fill('B');assert submit.is_disabled();d.locator('[name=initial_turn]').fill('Tarde');assert submit.is_enabled();shot('cycle-form');submit.click();d.get_by_role('heading',name='Ciclo creado correctamente').wait_for();d.get_by_role('button',name='Entendido').click()
        nav('plans');page.locator('#f-pc').click();page.locator('#select-options').get_by_role('option',name='VAC24 · Ciclo vacío v24',exact=False).click();page.get_by_role('heading',name='Este ciclo todavía no tiene módulos').wait_for();assert page.locator('[data-action=goEditCycle]').count()==1;assert page.locator('[data-action=goCycleStructure]').count()==0;assert page.locator('[data-action=lesson]').first.is_disabled();shot('missing-modules')
        assert not errors,errors
        browser.close();print('v24: placeholder, help alignment/hover/click, teacher and module cards, mandatory cycle structure, correct missing-module schedule state')
if __name__=='__main__':main()
