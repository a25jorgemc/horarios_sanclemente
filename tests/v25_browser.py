"""Targeted visual and interaction checks using production JS/CSS."""
import os
from playwright.sync_api import sync_playwright
from tests.support import Fixture
from tests.v22_browser import offline


def main():
    with Fixture() as f, sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.locator('.auth-result-tick svg').wait_for();page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        d=page.locator('#dialog')
        nav('teachers');page.locator('[data-action=cards]').click();card=page.locator('.teacher-record').first
        # Provide enough scroll extent even if there are few teachers.
        page.evaluate('document.body.style.minHeight="2200px"')
        anchor=card.locator('.cycle-modules button');anchor.click();pop=page.locator('#associated-popup');pop.wait_for()
        a=anchor.bounding_box();p=pop.bounding_box();page.evaluate('window.scrollBy(0,40)');page.wait_for_timeout(100)
        b=anchor.bounding_box();q=pop.bounding_box();assert abs((q['y']-p['y'])-(b['y']-a['y']))<=1,(a,b,p,q)
        pop.locator('.popup-close').click();page.evaluate('window.scrollTo(0,0)')
        nav('cycles');page.locator('[data-action=add]:visible').first.click();help=d.locator('.field:has(.xunta-link) .help-trigger');help.hover();tip=page.locator('.context-tip');tip.wait_for();assert tip.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(255, 255, 255)';help.click();toggle=page.locator('.context-toggle');toggle.wait_for();assert toggle.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(255, 255, 255)';toggle.locator('.help-close').click();d.locator('header>button[data-action=close]').click()
        page.locator('[data-action=groups]:visible').first.click();row=d.locator('.structure-panel .resource-row').first
        label=row.locator(':scope>span').bounding_box();actions=row.locator('.actions').bounding_box();assert abs(label['y']+label['height']/2-actions['y']-actions['height']/2)<=.5,(label,actions)
        for btn in row.locator('.actions>.btn').all():
            b=btn.bounding_box();icon=btn.locator('.list-icon').bounding_box();assert b['height']==b['width'];assert abs(b['x']+(b['width']-icon['width'])/2-icon['x'])<=.5;assert abs(b['y']+(b['height']-icon['height'])/2-icon['y'])<=.5
        d.locator('header>button[data-action=close]').click()
        nav('modules');page.locator('[data-action=cards]').click();badges=page.locator('.module-record').first.locator('header>.chip');assert badges.count()==2;assert all(b.bounding_box()['height']>=32 for b in badges.all())
        nav('plans');page.locator('[data-action=settings]:visible').first.click();d.locator('[data-action=personalizeRecess]').first.click()
        general=d.locator('[name=recess-1]');tue=d.locator('[name=recess-1-day-1]');fri=d.locator('[name=recess-1-day-4]');mon=d.locator('[name=recess-1-day-0]')
        general.fill('15');tue.fill('20');fri.fill('10');general.fill('16');assert mon.input_value()=='16' and tue.input_value()=='20' and fri.input_value()=='10'
        assert tue.evaluate('e=>e.classList.contains("custom-duration")');assert not mon.evaluate('e=>e.classList.contains("custom-duration")')
        d.get_by_role('button',name='Guardar cambios').click();page.locator('.custom-week').wait_for();assert page.locator('.custom-break[data-day="1"]').first.inner_text().endswith('20 min');assert page.locator('.custom-break[data-day="4"]').first.inner_text().endswith('10 min')
        page.locator('[data-action=settings]:visible').first.click();d.locator('[data-action=personalizeRecess]').first.click();assert tue.input_value()=='20';d.locator('[data-action=resetRecessDays]').first.click();assert tue.input_value()=='16' and fri.input_value()=='16'
        d.get_by_role('button',name='Guardar cambios').click();page.locator('.custom-week').wait_for();assert page.locator('.custom-break[data-day="1"]').first.inner_text().endswith('16 min')
        assert not errors,errors
        browser.close();print('v25: shared SVG, scrolling associations, light help, daily overrides, persistence, reset and actual day labels OK')
if __name__=='__main__':main()
