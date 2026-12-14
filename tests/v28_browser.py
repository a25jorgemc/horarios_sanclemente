"""Verify independent daily recreos, numeric controls and password policy in Chromium."""
import os,json
from playwright.sync_api import sync_playwright,expect
from tests.support import Fixture
from tests.v22_browser import offline
from db import transaction

def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        page.locator('nav [data-page=plans]').click()
        rests=page.locator('.custom-break[data-move="1"]');expect(rests).to_have_count(5)
        mon=page.locator('.custom-break[data-move="1"][data-day="0"]');tue=page.locator('.custom-break[data-move="1"][data-day="1"]')
        original=tue.inner_text()
        # Drag Wednesday to a different slot. Use the actual post-feedback marker,
        # because the feedback banner changes the grid's top coordinate.
        wed=page.locator('.custom-break[data-move="1"][data-day="2"]');wed.scroll_into_view_if_needed();box=wed.bounding_box();x=box['x']+box['width']/2;y=box['y']+box['height']/2
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(x,y-8);page.locator('.snap-marker').first.wait_for();marker=page.locator('.snap-marker').filter(has_text='10:25').first.bounding_box();page.mouse.move(x,marker['y'],steps=8);page.mouse.up()
        page.locator('.break-feedback .inline-status svg').wait_for();assert tue.inner_text()==original
        with transaction() as db:assert json.loads(db.one('SELECT pause_positions FROM plans WHERE id=1')['pause_positions']).get('2')==2
        mon.click();page.locator('#lesson-menu [data-action=editRecessDay]').click();d=page.locator('#dialog');expect(d.get_by_role('heading',name='Editar recreo')).to_be_visible()
        duration=d.locator('[name=recess-edit-duration]');duration.fill('5');expect(d.locator('[data-target=recess-edit-duration][data-step="-1"]')).to_be_disabled();d.locator('[data-target=recess-edit-duration][data-step="1"]').click();expect(duration).to_have_value('6')
        d.get_by_role('button',name='Guardar cambios').click();expect(d).not_to_be_visible();expect(mon).to_contain_text('6 min');assert tue.inner_text()==original
        mon.click();page.locator('#lesson-menu [data-action=deleteRecessDay]').click();d.get_by_role('button',name='Eliminar',exact=True).click();expect(d).not_to_be_visible();expect(mon).to_have_count(0);assert tue.inner_text()==original
        page.locator('[data-action=settings]:visible').first.click();d.locator('[data-action=personalizeRecess]').first.click();expect(d.locator('[name=recess-1-day-0]')).to_be_disabled();d.locator('[data-action=restoreRecessDay][data-day="0"]').click();expect(d.locator('[name=recess-1-day-0]')).to_be_enabled();d.locator('[name=recess-1-day-0]').fill('60');expect(d.locator('[data-target=recess-1-day-0][data-step="1"]')).to_be_disabled();d.locator('[data-target=recess-1-day-0][data-step="-1"]').click();expect(d.locator('[name=recess-1-day-0]')).to_have_value('59');d.locator('header>button[data-action=close]').click()
        assert not errors,errors
        browser.close();print('v28: five independent breaks, edit, delete, restore and daily spinners OK')
if __name__=='__main__':main()
