"""Desktop/mobile browser smoke tests for v20. CHROMIUM_PATH is optional."""
import os
from playwright.sync_api import sync_playwright
from tests.support import Fixture

def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(f.url)
        page.locator('.help-trigger').first.click();assert page.locator('.context-toggle').is_visible();page.keyboard.press('Escape')
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':900})
            for k,count in [('students',4),('teachers',3),('cycles',2),('modules',2)]:
                page.locator('nav [data-page='+k+']').click()
                page.locator('.catalog-filter summary').click();assert page.locator('.filter-options fieldset').count()==count
                page.locator('.filter-options input').first.check();page.locator('[data-action=applyFilters]').click();assert page.locator('.filter-active').is_visible()
                page.locator('.catalog-filter summary').click();page.locator('[data-action=clearFilters]').click()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(k,width)
            page.locator('nav [data-page=students]').click();page.locator('[data-action=edit]:visible').first.click()
            d=page.locator('#dialog');assert d.locator('.student-membership').count()>=2
            assert d.locator('.student-fields input').first.get_attribute('name')=='dni'
            assert d.locator('select[name^=student-turn-]').count()>=2
            d.locator('.help-trigger').first.click();assert page.locator('.context-toggle').is_visible();page.keyboard.press('Escape')
            d.locator('[data-action=close]').click()
            page.locator('nav [data-page=teachers]').click();page.locator('[data-action=add]:visible').first.click();assert d.locator('.teacher-module-list').is_visible();d.locator('[data-action=close]').click()
            page.locator('nav [data-page=cycles]').click();page.locator('[data-action=groups]:visible').first.click();assert d.locator('.structure-panel').count()==2;d.locator('[data-action=close]').click()
            page.locator('nav [data-page=plans]').click();assert page.locator('[name=pt]').count()==1;assert page.locator('[name=pm]').count()==1
            page.locator('[data-action=settings]:visible').first.click();assert d.locator('[name=pause2]').count()==1;d.locator('[data-action=close]').click()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),('plans',width)
        assert not errors,errors
        browser.close();print('v20: navegador 1440/390 px: filtros, ayuda, matrículas, profesorado, grupos/turnos y dos recreos OK')
if __name__=='__main__':main()
