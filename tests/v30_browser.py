"""Continuous preview motion, stable grid, cancellation and final snap."""
import os
from playwright.sync_api import sync_playwright,expect
from tests.support import Fixture
from tests.v22_browser import offline
from db import transaction
from scheduling import recess_intervals


def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(7000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        page.locator('nav [data-page=plans]').click()
        week=page.locator('.week.custom-week');ghost=page.locator('.break-ghost')
        def times():
            with transaction() as db:
                p=db.one('SELECT * FROM plans WHERE id=1')
                return [list(recess_intervals(p,i)) for i in range(5)]
        def begin(locator):
            locator.evaluate("e=>e.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'})");page.wait_for_timeout(100);box=locator.bounding_box();x=box['x']+box['width']/2;y=box['y']+box['height']/2
            assert locator.evaluate('(e)=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}'), (box,page.evaluate('([x,y])=>document.elementFromPoint(x,y)?.outerHTML.slice(0,200)',[x,y]))
            grid_y=week.bounding_box()['y'];page.mouse.move(x,y);page.mouse.down();page.mouse.move(x,y-8);expect(ghost).to_be_visible()
            page.wait_for_function("document.querySelector('.snap-marker.active') !== null")
            assert abs(week.bounding_box()['y']-grid_y)<1,'grid shifted on drag start'
            return x,y,box,grid_y
        def continuous(locator,delta):
            x,y,box,grid_y=begin(locator);candidate=page.locator('.snap-marker.active').inner_text();start=ghost.bounding_box()['y'];positions=[]
            for i in range(1,5):
                target=y-8+i*delta;page.mouse.move(x,target);page.wait_for_function('(args)=>Math.abs(document.querySelector(".break-ghost").getBoundingClientRect().top-args)<1.1',arg=target-box['height']/2)
                positions.append(ghost.bounding_box()['y']);assert page.locator('.snap-marker.active').inner_text()==candidate
            assert all(abs(b-a-delta)<1.1 for a,b in zip([start]+positions,positions)),positions
            assert abs(week.bounding_box()['y']-grid_y)<1
            return x,y
        original=times();mon=page.locator('.custom-break[data-move="1"][data-day="0"]')
        x,y=continuous(mon,-3);assert times()==original
        page.keyboard.press('Escape');expect(ghost).to_have_count(0);page.mouse.up();assert times()==original
        x,y=continuous(mon,-3);target=page.locator('.snap-marker').filter(has_text='10:25').first.bounding_box();page.mouse.move(x,target['y'],steps=12);page.mouse.up();page.locator('.break-feedback .inline-status svg').wait_for();expect(ghost).to_have_count(0)
        daily=times();assert daily[0][0][0]==625 and daily[1:]==original[1:],daily
        handle=page.locator('.recess-global-handle[data-move="1"]');x,y=continuous(handle,-3);assert times()==daily
        target=page.locator('.snap-marker').filter(has_text='09:35').first.bounding_box();page.mouse.move(x,target['y'],steps=12);page.mouse.up();page.locator('.break-feedback .inline-status svg').wait_for();expect(ghost).to_have_count(0)
        assert all(t[0][0]==575 for t in times()),times()
        page.set_viewport_size({'width':390,'height':844});expect(page.locator('.custom-break[data-move="1"]')).to_have_count(1);x,y,box,_=begin(mon);page.mouse.move(x,y+7);page.wait_for_function('(y)=>Math.abs(document.querySelector(".break-ghost").getBoundingClientRect().top-y)<1.1',arg=box['y']+7);page.keyboard.press('Escape');page.mouse.up();expect(ghost).to_have_count(0)
        assert not errors,errors
        browser.close();print('v30: continuous preview, stable grid, cancel, daily/global snap and mobile layout OK')

if __name__=='__main__':main()
