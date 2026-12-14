"""Regression: recess action menu, time labels, weekly handles and three+ recesses."""
import os,re,json
from playwright.sync_api import sync_playwright,expect
from tests.support import Fixture
from tests.v22_browser import offline
from db import transaction
from scheduling import recess_records,recess_intervals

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
        mon=page.locator('.custom-break[data-move="1"][data-day="0"]');handle=page.locator('.recess-global-handle[data-move="1"]');d=page.locator('#dialog')
        expect(handle).to_be_visible();mon.click();menu=page.locator('#lesson-menu');expect(menu).to_be_visible();expect(d).not_to_be_visible()
        a,b=mon.bounding_box(),menu.bounding_box();assert b['x']>=a['x']+a['width']-1,(a,b)
        menu.get_by_role('button',name='Editar recreo').click();expect(d.get_by_role('heading',name='Editar recreo')).to_be_visible();expect(d.locator('[data-action=deleteRecessDay]')).to_have_count(0)
        opts=d.locator('[name=recess-position] option').all_text_contents();assert opts and all(re.fullmatch(r'\d\d:\d\d',v) for v in opts),opts
        d.locator('[name=recess-edit-duration]').fill('20');d.get_by_role('button',name='Guardar cambios').click();expect(d).not_to_be_visible()
        handle.scroll_into_view_if_needed();box=handle.bounding_box();x=box['x']+box['width']/2;y=box['y']+box['height']/2
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(x,y-8);page.locator('.snap-marker').first.wait_for();marker=page.locator('.snap-marker').filter(has_text='10:25').first.bounding_box();page.mouse.move(x,marker['y'],steps=8);page.mouse.up()
        page.locator('.break-feedback .inline-status svg').wait_for()
        with transaction() as db:
            p=db.one('SELECT * FROM plans WHERE id=1');assert all(list(recess_intervals(p,i))[0][0]==625 for i in range(5)),p
            assert list(recess_intervals(p,0))[0][1]==645
        page.locator('[data-action=settings]:visible').first.click();d.locator('[data-action=addRecess]').click();d.locator('[data-action=addRecess]').click();expect(d.locator('.recess-item')).to_have_count(3)
        d.locator('[data-action=personalizeRecess]').last.click();daily=d.locator('.recess-day-panel:visible .day-duration').first;field=daily.locator('input');arrows=daily.locator('.spinner');r,s,t=daily.bounding_box(),field.bounding_box(),arrows.bounding_box();assert abs(s['x']+s['width']-t['x'])<=3,(r,s,t)
        assert field.evaluate('(e)=>getComputedStyle(e).textAlign')=='center'
        d.get_by_role('button',name='Guardar cambios').click();expect(d).not_to_be_visible();expect(page.locator('.recess-global-handle')).to_have_count(3)
        with transaction() as db:assert len(recess_records(db.one('SELECT * FROM plans WHERE id=1')))==3
        page.set_viewport_size({'width':390,'height':844});expect(page.locator('.recess-global-handle')).to_have_count(3);assert not errors,errors
        browser.close();print('v29: mini-menu, actual hours, global drag, three recesses, daily alignment OK')
if __name__=='__main__':main()
