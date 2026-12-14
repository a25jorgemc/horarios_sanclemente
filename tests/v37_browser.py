"""Read-only catalog views, uniform legend, raised help and real slot durations."""
import os
from playwright.sync_api import sync_playwright,expect
from tests.support import Client,Fixture
from tests.v22_browser import offline

def main():
    with Fixture() as f,sync_playwright() as pw:
        admin=Client(f);data=admin.login()['data']
        lesson=next(l for l in data['lessons'] if l['plan']==1 and l['module']==1)
        admin.call('removeLesson',dict(plan=1,id=lesson['id']))
        admin.call('lesson',dict(plan=1,module=lesson['module'],room=lesson['room'],teacher=lesson['teacher'] or 1,day=3,slots=[0],accept=True))
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        expect(page.get_by_role('heading',name='Gestión de alumnos')).to_be_visible(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        for k,title,section in [('teachers','Ver profesor','Módulos que imparte'),('cycles','Ver ciclo','Módulos asociados'),('modules','Ver módulo','Ciclos formativos')]:
            nav(k)
            for mode in ('table','cards'):
                page.locator('[data-action='+mode+']').click();page.locator('[data-action=viewRecord]').first.click()
                d=page.locator('#dialog');expect(d.get_by_role('heading',name=title,exact=True)).to_be_visible();expect(d).to_contain_text(section);expect(d).to_contain_text('solo lectura');assert d.locator('input,select,textarea,[data-action=edit],[data-action=delete]').count()==0
                d.get_by_role('button',name='Cerrar',exact=True).last.click();expect(d).not_to_be_visible()
        nav('plans');expect(page.locator('.publication-pending')).to_contain_text('cambios pendientes');expect(page.locator('.publication-info')).to_contain_text('El horario está completo');expect(page.locator('[data-action=publish]')).to_be_enabled()
        assert all('MP' in s for s in page.locator('.schedule-legend-item b').all_text_contents())
        rest=page.locator('.custom-break').first;rest.hover();tip=page.locator('.context-tip');expect(tip).to_contain_text('Arrástralo');assert tip.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(255, 255, 255)'
        rest.click();expect(page.locator('#lesson-menu')).to_be_visible();page.keyboard.press('Escape')
        slots=page.locator('.custom-slot-anchor').evaluate_all('es=>es.map(e=>[Number(e.dataset.start),Number(e.dataset.end)])');assert slots and all(b-a==50 for a,b in slots),slots
        page.set_viewport_size({'width':390,'height':844});nav('teachers');page.locator('[data-action=viewRecord]').first.click();expect(page.locator('#dialog')).to_contain_text('solo lectura');page.locator('#dialog').get_by_role('button',name='Cerrar',exact=True).last.click()
        assert not errors,errors
        browser.close();print('v37: catalog read-only actions, publication notice, all module codes, light recess hover and 50-minute slots OK')
if __name__=='__main__':main()
