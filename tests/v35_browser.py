"""Visual and interaction regressions for review comments (v35)."""
import os
from playwright.sync_api import sync_playwright,expect
from tests.support import Client,Fixture
from tests.v22_browser import offline

def main():
    with Fixture() as f,sync_playwright() as pw:
        admin=Client(f);data=admin.login()['data']
        lesson=next(l for l in data['lessons'] if l['plan']==1)
        admin.call('removeLesson',{'plan':1,'id':lesson['id']})
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        def page_at(width):
            page=browser.new_page(viewport={'width':width,'height':1000});page.set_default_timeout(6000)
            if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
            else:page.goto(f.url)
            return page
        def login(page,student=False):
            page.locator('#f-email').fill('lucia@centro.test' if student else 'admin@centro.test')
            page.locator('#f-password').fill('AlumnoPrueba2026' if student else 'AdminPrueba2026')
            page.locator('#auth [type=submit]').click()
        p=page_at(390);login(p);expect(p.locator('.record').first).to_be_visible()
        p.locator('[data-action=table]').click();expect(p.locator('.tablebox')).to_be_visible()
        assert p.locator('thead th').first.get_attribute('data-col')=='dni'
        assert p.locator('thead [data-help-title="Acciones"]').count()==0
        p.close();p=page_at(1440);login(p);expect(p.locator('.tablebox')).to_be_visible()
        p.locator('[data-action=edit]').first.click();expect(p.locator('.student-edit-actions')).to_be_visible()
        bs=p.locator('.student-edit-actions>button').all();assert len(bs)==2
        boxes=[b.bounding_box() for b in bs];assert abs(boxes[0]['width']-boxes[1]['width'])<1 and abs(boxes[0]['height']-boxes[1]['height'])<1,boxes
        p.locator('#dialog header [data-action=close]').click();p.locator('nav [data-page=plans]').click()
        expect(p.locator('.slot-axis').first).to_be_visible();expect(p.locator('.planner-info').last).to_contain_text('horario publicado')
        expect(p.locator('.custom-break').first).to_contain_text('Recreo')
        # Default selected plan is 2 DAW in the fixture.
        expect(p.locator('.publication-pending')).to_contain_text('Publicado · cambios pendientes')
        expect(p.locator('[data-action=publish]')).to_be_disabled()
        p.close();p=page_at(390);login(p,True);expect(p.locator('.password-rules')).to_be_visible()
        for value,count in [('abcdef',0),('abcdefgh',1),('Abcdefgh',2),('Abcdefg1',3)]:
            p.locator('#f-password').fill(value);expect(p.locator('.password-rules li.met')).to_have_count(count)
        p.locator('#f-confirm').fill('Abcdefg1');p.locator('#auth [type=submit]').click()
        p.locator('[data-action=enterSchedule]').click();expect(p.locator('[data-help-title="Seleccionar módulos"]')).to_be_visible()
        expect(p.locator('[data-help-title="Color"]').first).to_be_visible();expect(p.locator('[data-help-title="Ver mi horario"]')).to_be_visible()
        p.locator('[data-action=week]').click();expect(p.locator('[data-help-title="Exportar a PDF"]')).to_be_visible()
        expect(p.locator('.legend')).to_contain_text('ses.');expect(p.locator('.legend')).to_contain_text('Aula')
        browser.close();print('v35 browser: mobile defaults, equal actions, publication, password checks and student help passed.')
if __name__=='__main__':main()
