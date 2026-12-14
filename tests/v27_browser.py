"""Password and module-selection regression in the real frontend."""
import os
from playwright.sync_api import sync_playwright, expect
from tests.support import Fixture
from tests.v22_browser import offline


def main():
    with Fixture() as f, sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('lucia@centro.test');page.locator('#f-password').fill('AlumnoPrueba2026');page.locator('#auth [type=submit]').click()
        p=page.locator('#f-password');c=page.locator('#f-confirm');submit=page.locator('#auth [type=submit]')
        c.wait_for();assert not page.locator('#password-requirements').count();p.fill('abcdefg');c.fill('abcdefg');expect(submit).to_be_disabled()
        p.fill('abcdefgh');c.fill('abcdefgh');expect(submit).to_be_disabled();p.fill('Abcdefg1');c.fill('Abcdefg1');expect(submit).to_be_enabled();submit.click()
        page.get_by_role('button',name='Crear mi horario').click();page.get_by_role('heading',name='Mis módulos',exact=True).wait_for()
        trigger=page.locator('.student-module .overlap-trigger').first;trigger.hover();tip=trigger.locator('.overlap-tooltip');expect(tip).to_be_visible();assert tip.evaluate('e=>e.matches(":popover-open")');assert tip.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(255, 255, 255)';assert tip.locator('.overlap-group').count()>0;page.mouse.move(2,2);expect(tip).not_to_be_visible()
        cta=page.get_by_role('button',name='Ver mi horario',exact=True);clear=page.get_by_role('button',name='Deseleccionar todos');reset=page.get_by_role('button',name='Restablecer colores');select=page.get_by_role('button',name='Seleccionar todos',exact=True)
        expect(cta).to_be_enabled();clear.click();expect(cta).to_be_disabled();page.wait_for_function("!document.querySelector('.student-module input:checked')")
        first=page.locator('.student-module input[type=checkbox]').first;first.check();expect(cta).to_be_enabled();first.uncheck();expect(cta).to_be_disabled();page.wait_for_function("!document.querySelector('.student-module input:checked')")
        reset.click();expect(cta).to_be_disabled();select.click();expect(cta).to_be_enabled();page.wait_for_function("Array.from(document.querySelectorAll('.student-module input')).every(e=>e.checked)")
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1000});page.wait_for_timeout(200)
            assert reset.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgba(0, 0, 0, 0)'
            assert reset.locator('svg').count()==1
            assert clear.evaluate('e=>e.parentElement.classList.contains("student-selection-actions")')
            r=reset.bounding_box();a=clear.bounding_box();assert r['x']>=0 and r['x']+r['width']<=width+1,(r,width)
            assert min(r['x']+r['width'],a['x']+a['width'])<=max(r['x'],a['x']) or min(r['y']+r['height'],a['y']+a['height'])<=max(r['y'],a['y'])
        cta.click();page.get_by_role('heading',name='Mi horario',exact=True).wait_for()
        assert not errors,errors
        browser.close();print('v27: minimum 8 characters, CTA toggles with selection, separated colour reset at 1440 and 390 px: OK')

if __name__=='__main__':main()
