"""Verify card spacing, room picker and live drag conflict feedback."""
import os
from playwright.sync_api import sync_playwright,expect
from tests.support import Fixture
from tests.v22_browser import offline
from db import transaction

def main():
    with Fixture() as f,sync_playwright() as pw:
        with transaction() as d:
            sample=d.one('SELECT * FROM lessons WHERE plan=1 ORDER BY id LIMIT 1');other=d.one('SELECT * FROM lessons WHERE plan<>1 ORDER BY id LIMIT 1')
            d.run('DELETE FROM lessons');d.run('UPDATE plans SET start=525,duration=50,pause=0,pause2=0,slots=6')
            moving=d.insert('lessons',dict(plan=1,module=sample['module'],teacher=sample['teacher'],room=sample['room'],day=0,slot=0))
            d.insert('lessons',dict(plan=other['plan'],module=other['module'],teacher=other['teacher'],room=sample['room'],day=1,slot=0))
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(7000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        expect(page.get_by_role('heading',name='Gestión de alumnos')).to_be_visible(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        nav('modules');page.locator('[data-action=cards]').click()
        for width in (1440,1024,390):
            page.set_viewport_size({'width':width,'height':1000});expect(page.locator('.module-teacher-row').first).to_be_visible()
            geom=page.locator('.module-teacher-row').evaluate_all('''rows=>rows.map(r=>{const box=e=>e.getBoundingClientRect();const a=box(r),b=box(r.querySelector('button')),c=box(r.querySelector('.module-teacher-details'));return {gap:b.left-c.right,right:a.right-b.right,center:(b.top+b.bottom-c.top-c.bottom)/2,overflow:r.scrollWidth-r.clientWidth}})''')
            assert all(x['gap']>=8 and x['right']>=8 and abs(x['center'])<2 and x['overflow']<=1 for x in geom),(width,geom)
            if width==1440:page.screenshot(path='/tmp/v41-modules.png')
        nav('cycles');page.locator('[data-action=cards]').click()
        for width in (1440,1024,390):
            page.set_viewport_size({'width':width,'height':1000});expect(page.locator('.cycle-card').first).to_be_visible()
            geom=page.locator('.cycle-card .actions').evaluate_all('''rows=>rows.map(r=>{const box=e=>e.getBoundingClientRect();const a=box(r),b=box(r.querySelector('[data-action=edit]')),c=box(r.querySelector('[data-action=delete]'));return {row:b.top-c.top,right:a.right-c.right,gap:c.left-b.right,overflow:r.scrollWidth-r.clientWidth}})''')
            assert all(abs(x['row'])<1 and abs(x['right'])<1 and x['gap']>=7 and x['overflow']<=1 for x in geom),(width,geom)
            if width==1440:page.screenshot(path='/tmp/v41-cycles.png')
        page.set_viewport_size({'width':1440,'height':1000});page.locator('[data-action=table]').click()
        geom=page.locator('.catalog-cycles tbody .actions').evaluate_all('''rows=>rows.map(r=>({tops:[...r.children].map(c=>c.getBoundingClientRect().top),overflow:r.scrollWidth-r.clientWidth}))''');assert all(max(x['tops'])-min(x['tops'])<1 and x['overflow']<=1 for x in geom),geom
        assert page.locator('.catalog-cycles .tablebox').evaluate('e=>e.scrollWidth<=e.clientWidth+2')
        page.screenshot(path='/tmp/v41-cycle-table.png')
        nav('plans');slot=page.locator('.slotadd').first;expect(slot).to_be_visible();slot.scroll_into_view_if_needed()
        geom=slot.evaluate('''r=>{const a=r.getBoundingClientRect(),range=document.createRange();range.selectNodeContents(r.querySelector('.free-slot-label'));const t=range.getBoundingClientRect();return {x:(a.left+a.right-t.left-t.right)/2,y:(a.top+a.bottom-t.top-t.bottom)/2}}''');assert abs(geom['x'])<1 and abs(geom['y'])<2,geom
        slot.click();d=page.locator('#dialog');expect(d.locator('[name=room]')).to_be_visible();d.locator('[name=room]').click();menu=page.locator('.room-select-options');expect(menu).to_be_visible();expect(menu.locator('.room-choice-list')).to_be_visible();expect(menu.locator('.room-menu-actions button')).to_have_count(2)
        a,b=[menu.locator('.room-menu-actions button').nth(i).bounding_box() for i in range(2)];assert abs(a['height']-b['height'])<1 and abs(a['y']-b['y'])<1,(a,b);page.screenshot(path='/tmp/v41-rooms.png');page.keyboard.press('Escape');d.locator('header>button[data-action=close]').click()
        card=page.locator('.custom-week [data-action=lessonSelected]').first;card.scroll_into_view_if_needed();target=page.locator('.custom-slot-anchor[data-day="1"][data-slot="0"]');source=card.bounding_box();dest=target.bounding_box();x=source['x']+source['width']/2;y=source['y']+source['height']/2
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+8,y);page.mouse.move(dest['x']+dest['width']/2,dest['y']+dest['height']/2,steps=12);expect(page.locator('.lesson-drag-hint')).to_contain_text('El aula está ocupada por');page.screenshot(path='/tmp/v41-drag.png');page.mouse.up();expect(page.locator('.lesson-drag-hint')).to_have_count(0);expect(page.locator('.lesson-move-notice')).to_contain_text('El aula está ocupada por')
        with transaction() as d:assert d.one('SELECT day,slot FROM lessons WHERE id=?',(moving,))=={'day':0,'slot':0}
        assert not errors,errors;browser.close();print('v41: card alignment, cycle table, centered free slot, room menu, live conflict and rejected move OK')
if __name__=='__main__':main()
