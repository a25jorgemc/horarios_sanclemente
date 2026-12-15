"""Regression: editable page size, aligned tooltip and independent catalog preferences."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from tests.support import Client,Fixture
from tests.v22_browser import offline


def main():
    with Fixture() as f,sync_playwright() as pw:
        admin=Client(f);data=admin.login()['data']
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        expect(page.get_by_role('heading',name='Gestión de alumnos')).to_be_visible(timeout=10000)
        trigger=page.locator('th[data-col=cohort] .help-trigger');glyph=trigger.locator('.help-glyph')
        expect(glyph).to_be_visible();assert glyph.evaluate('e=>getComputedStyle(e).opacity')=='1'
        trigger.hover();tip=page.locator('.context-tip');expect(tip).to_have_text('iCiclos y grupos de matrícula.')
        g,t,i,m=[el.bounding_box() for el in (glyph,tip,tip.locator('.context-info'),tip.locator('span').last)]
        assert abs(g['x']+g['width']/2-(t['x']+t['width']/2))<=1.5,(g,t)
        assert abs(i['y']+i['height']/2-(m['y']+m['height']/2))<=1,(i,m)
        assert t['y']>=g['y']+g['height']+8,(g,t)
        if os.getenv('SHOT_DIR'):
            path=Path(os.environ['SHOT_DIR']);path.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(path/'tooltip.png'))
        trigger.click();expect(page.locator('.context-toggle')).to_contain_text('turno y la modalidad');page.locator('.help-close').click()
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        nav('modules');page.locator('[data-action=cards]:visible').click();field=page.locator('#page-size');rows=page.locator('.catalog .record');total=len(data['modules'])
        assert field.get_attribute('type')=='number';expect(field).to_have_value('6')
        def set_value(value):
            field.fill(str(value));field.press('Enter')
        for n in (3,7,total,1):
            set_value(n);expect(field).to_have_value(str(n));expect(rows).to_have_count(min(n,total))
        expect(page.get_by_role('button',name='Reducir registros por página')).to_be_disabled()
        page.get_by_role('button',name='Aumentar registros por página').click();expect(field).to_have_value('2');expect(rows).to_have_count(2)
        page.get_by_role('button',name='Reducir registros por página').click();expect(field).to_have_value('1')
        for n in ('','0','-4','1.5','10000'):
            set_value(n);expect(field).to_have_value('1');expect(rows).to_have_count(1)
        set_value(7);nav('teachers');expect(field).to_have_value(str(min(6,len(data['teachers']))));nav('modules');expect(field).to_have_value('7');expect(rows).to_have_count(min(7,total))
        summary=page.locator('.pager-summary');assert summary.locator('small').count()==1 and summary.locator('#page-size').count()==1
        boxes=[summary.locator(x).bounding_box() for x in ('small','.pager-size','.pager-size-control')];assert max(b['y']+b['height']/2 for b in boxes)-min(b['y']+b['height']/2 for b in boxes)<1.5,boxes
        if os.getenv('SHOT_DIR'):page.screenshot(path=str(path/'pager.png'))
        page.set_viewport_size({'width':390,'height':844});nav('modules');expect(field).to_have_value('7');set_value(2);expect(page.locator('.record')).to_have_count(2)
        b=summary.bounding_box();assert b['x']>=0 and b['x']+b['width']<=390.5,b
        page.get_by_role('button',name='Aumentar registros por página').click();expect(field).to_have_value('3')
        assert not errors,errors
        browser.close();print('v36: centered tooltip, manual integer pagination, spinner, validation, preference and mobile OK')

if __name__=='__main__':main()
