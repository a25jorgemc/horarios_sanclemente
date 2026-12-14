"""Drag from the last slot of a merged event; invalid drops are non-destructive."""
import os
from playwright.sync_api import sync_playwright, expect
from tests.support import Fixture
from tests.v22_browser import offline
from db import transaction

def main():
    with Fixture() as f, sync_playwright() as pw:
        with transaction() as d:
            sample=d.one('SELECT * FROM lessons WHERE plan=1 ORDER BY id LIMIT 1')
            d.run('DELETE FROM lessons')
            d.run('UPDATE plans SET pause=0,pause2=0,slots=6 WHERE id=1')
            ids=[d.insert('lessons',dict(plan=1,module=sample['module'],teacher=sample['teacher'],room=sample['room'],day=0,slot=i)) for i in range(4)]
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        help_button=page.locator('thead .help-trigger').first
        assert help_button.get_attribute('data-help')!=help_button.get_attribute('data-help-detail')
        page.locator('nav [data-page=plans]').click()
        card=page.locator('.custom-week [data-action=lessonSelected]');expect(card).to_have_count(1)
        card.scroll_into_view_if_needed()
        def anchor(day,slot):return page.locator(f'.custom-slot-anchor[data-day="{day}"][data-slot="{slot}"]').bounding_box()
        def snapshot():
            with transaction() as d:return [(x['day'],x['slot']) for x in d.rows('SELECT * FROM lessons ORDER BY id')]
        def drag(day,slot):
            source=anchor(0,3);target=anchor(day,slot);r=card.bounding_box();x=r['x']+r['width']/2;y=source['y']+source['height']/2
            page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+8,y);expect(page.locator('.lesson-drag-ghost')).to_be_visible();page.mouse.move(target['x']+target['width']/2,target['y']+target['height']/2,steps=12);page.mouse.up();expect(page.locator('.lesson-drag-ghost')).to_have_count(0)
        drag(1,1);expect(page.locator('.lesson-move-notice')).to_be_visible();assert snapshot()==[(0,i) for i in range(4)]
        drag(1,5);page.wait_for_function("document.querySelector('.lesson-move-notice')?.textContent==='Sesiones movidas.'")
        assert snapshot()==[(1,i) for i in range(2,6)],snapshot()
        assert not errors,errors
        browser.close();print('v31: last-slot drag, invalid drop, atomic move and extended tooltip OK')

if __name__=='__main__':main()
