"""Name validation, compact teacher columns, centred help and empty student timetable."""
import os
from playwright.sync_api import sync_playwright,expect
from tests.support import Client,Fixture
from tests.v22_browser import offline
from db import transaction

def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        expect(page.get_by_role('heading',name='Gestión de alumnos')).to_be_visible(timeout=10000)
        for k in ('students','teachers'):
            page.locator('nav [data-page='+k+']').click()
            page.locator('[data-action=add]:visible').first.click();d=page.locator('#dialog');name=d.locator('[name=name]')
            for value in ('123 <b>x</b>','Ana3','---','-Ana'):
                name.fill(value);name.press('Tab');assert not name.evaluate('e=>e.checkValidity()'),value;expect(d).to_contain_text('El nombre solo admite letras')
            for value in ('Ana María','Xoán-Luís',"María O’Neil"):
                name.fill(value);name.press('Tab');assert name.evaluate('e=>e.checkValidity()'),value
            d.locator('header>button[data-action=close]').click()
        row=page.locator('.catalog-teachers tbody tr').first
        widths=row.locator('td').evaluate_all('es=>es.map(e=>e.getBoundingClientRect().width)');assert len(widths)==6 and widths[4]/sum(widths)<.25,widths
        assert row.locator('.actions').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        page.screenshot(path='/tmp/v38-teachers.png')
        with transaction() as d:
            d.run('DELETE FROM published_plans');d.run('UPDATE plans SET published=0')
        pupil=browser.new_page(viewport={'width':1440,'height':1000});pupil.set_default_timeout(6000);pupil.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(pupil,f)
        else:pupil.goto(f.url)
        pupil.locator('#f-email').fill('lucia@centro.test');pupil.locator('#f-password').fill('AlumnoPrueba2026');pupil.locator('#auth [type=submit]').click()
        expect(pupil.locator('#f-confirm')).to_be_visible()
        pupil.locator('#f-password').fill('NuevaClave2026');pupil.locator('#f-confirm').fill('NuevaClave2026');pupil.locator('#auth [type=submit]').click()
        pupil.get_by_role('button',name='Crear mi horario').click();expect(pupil.get_by_role('heading',name='Mis módulos')).to_be_visible(timeout=10000)
        pupil.locator('nav [data-page=week]').click()
        expect(pupil.locator('.student-empty')).to_contain_text('Todavía no hay un horario publicado')
        assert pupil.locator('.student-empty [data-action=mine]').count()==0
        expect(pupil.get_by_role('button',name='Exportar a PDF',exact=True)).to_be_disabled()
        help=pupil.locator('.export-help .help-glyph');expect(help).to_be_visible();geom=help.evaluate('e=>{const c=e.querySelector("circle"),p=e.querySelector("path"),dot=e.querySelectorAll("circle")[1];const b=p.getBBox();return {circle:[+c.getAttribute("cx"),+c.getAttribute("cy")],glyph:[(Math.min(b.x,+dot.getAttribute("cx")-+dot.getAttribute("r"))+Math.max(b.x+b.width,+dot.getAttribute("cx")+ +dot.getAttribute("r")))/2,(b.y+ +dot.getAttribute("cy")+ +dot.getAttribute("r"))/2]}}');assert abs(geom['circle'][0]-geom['glyph'][0])<.6 and abs(geom['circle'][1]-geom['glyph'][1])<.8,geom
        pupil.screenshot(path='/tmp/v38-unpublished.png')
        for width in (390,1440):
            pupil.set_viewport_size({'width':width,'height':900});expect(pupil.locator('.student-empty')).to_contain_text('Todavía no hay un horario publicado');assert pupil.locator('.student-empty [data-action=mine]').count()==0
        pupil.locator('nav [data-page=mine]').click();pupil.locator('[data-action=clearAll]').click();expect(pupil.locator('.student-summary [data-action=week]')).to_be_disabled();pupil.locator('nav [data-page=week]').click();expect(pupil.locator('.student-empty')).to_contain_text('Todavía no has elegido tus módulos');expect(pupil.locator('.student-empty [data-action=mine]')).to_be_visible()
        assert not errors,errors
        browser.close();print('v38: personal names, teacher table, centred question mark and both empty states OK')
if __name__=='__main__':main()
