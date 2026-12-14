"""UI regression for v33. Real JS/CSS and HTTP fixture, optional offline DOM adapter."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from tests.support import Client,Fixture
from tests.v22_browser import offline

def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        page.locator('[data-action=viewRecord]').first.click()
        expect(page.get_by_role('heading',name='Ver alumno')).to_be_visible()
        assert page.locator('#dialog input,#dialog select,#dialog textarea,#dialog [type=submit]').count()==0
        expect(page.locator('#dialog .readonly-membership').first).to_be_visible()
        page.locator('#dialog header [data-action=close]').click()
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        nav('modules');table=page.locator('.tablebox tbody')
        expect(page.locator('#page-size')).to_have_value('6')
        page.locator('#page-size').fill('12');page.locator('#page-size').press('Enter');expect(page.locator('#page-size')).to_have_value('12')
        assert table.locator('tr').count()>=6
        for k in ('cycles','teachers','modules'):
            nav(k)
            assert page.locator('.tablebox td .linked-more').filter(has_text='Ver ciclos').count()==0
            assert page.locator('.tablebox td .linked-more').filter(has_text='Ver módulos').count()==0
            for a in page.locator('.tablebox .associated').all():
                assert a.locator('.linked-chip').count()==1
                assert a.locator('.linked-more').count()<=1
        expect(page.locator('#page-size')).to_have_value('12')
        nav('plans');axis=page.locator('.slot-axis');expect(axis.first).to_contain_text('08:45');expect(axis.first).to_contain_text('09:35')
        assert axis.first.locator('b').text_content()=='08:45';assert axis.first.locator('span').text_content()=='09:35'
        page.set_viewport_size({'width':390,'height':844});nav('students')
        teacher=page.locator('nav [data-page=teachers]');expect(teacher).to_be_visible();assert teacher.evaluate('e=>getComputedStyle(e).whiteSpace')=='nowrap'
        assert page.locator('.tablebox').evaluate('e=>e.scrollWidth>e.clientWidth')
        email=page.locator('td[data-col=email]').first;assert email.evaluate('e=>getComputedStyle(e).textOverflow')!='ellipsis'
        nav('cycles');assert page.locator('td[data-col=description]').first.evaluate('e=>getComputedStyle(e).overflow')=='visible'
        # Student authentication with visible requirements and contextual help.
        page.locator('[data-action=account]').click();page.locator('[data-action=logout]').click()
        page.locator('#f-email').fill('lucia@centro.test');page.locator('#f-password').fill('AlumnoPrueba2026');page.locator('#auth [type=submit]').click()
        expect(page.locator('.password-rule-note')).to_contain_text('al menos una mayúscula y un número')
        page.locator('#f-password').fill('NuevaClave2026');page.locator('#f-confirm').fill('NuevaClave2026');page.locator('#auth [type=submit]').click()
        page.locator('[data-action=enterSchedule]').click();expect(page.locator('[data-help-title="Mis módulos"]')).to_be_visible();page.locator('[data-help-title="Mis módulos"]').click();expect(page.locator('.context-toggle')).to_contain_text('no tu matrícula')
        page.locator('.help-close').click();page.locator('[data-action=week]').click();expect(page.locator('[data-help-title="Mi horario"]')).to_be_visible()
        assert not errors,errors
        browser.close();print('v33 browser: read-only, page size, links, axis, mobile and student help passed.')
if __name__=='__main__':main()
