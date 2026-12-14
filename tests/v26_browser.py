"""Regression: wheel scrolling, anchored association state, small recesses and time labels."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.support import Fixture
from db import initialize
from unittest.mock import patch
from tests.v22_browser import offline


def main():
    with Fixture() as f, sync_playwright() as pw:
        with patch.dict(os.environ, {'DEMO_DATA':'1'}):initialize()
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        def shot(name):
            if os.getenv('SHOT_DIR'):
                path=Path(os.environ['SHOT_DIR']);path.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(path/(name+'.png')))
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        pop=page.locator('#associated-popup');rows=pop.locator('.linked-rows');d=page.locator('#dialog')
        nav('cycles');page.locator('[data-action=cards]').click();page.locator('#query').fill('Ciberseguridad')
        card=page.locator('.cycle-card').filter(has_text='Ciberseguridad').first
        anchor=card.locator('.cycle-modules button[data-action=linked]')
        assert anchor.count()==1
        page.evaluate('document.body.style.minHeight="2400px"')
        anchor.click();pop.wait_for();assert anchor.get_attribute('aria-expanded')=='true';assert anchor.get_attribute('aria-controls')=='associated-popup'
        assert pop.evaluate('e=>getComputedStyle(e).overflowY')=='hidden'
        assert rows.locator('.linked-row').count()==6
        assert rows.evaluate('e=>e.scrollHeight>e.clientHeight'),rows.evaluate('e=>[e.scrollHeight,e.clientHeight,e.children.length]')
        initial=pop.bounding_box();page_y=page.evaluate('scrollY');rows.hover();page.mouse.wheel(0,600)
        page.wait_for_function("document.querySelector('.linked-rows').scrollTop > 0")
        page.wait_for_timeout(200);assert page.evaluate('scrollY')==page_y
        assert abs(pop.bounding_box()['y']-initial['y'])<1
        assert rows.evaluate('e=>e.scrollTop+e.clientHeight>=e.scrollHeight-2');shot('association-bottom')
        # Outside the list, page scrolling should not reset its height or switch sides.
        height=pop.bounding_box()['height'];before=rows.evaluate('e=>e.scrollTop');page.mouse.move(12,300);previous=page.evaluate('scrollY');outer_moved=False
        for delta in [20,20,-20,20,-20]:
            page.mouse.wheel(0,delta);page.wait_for_timeout(110)
            current=page.evaluate('scrollY');outer_moved|=current!=previous;previous=current
            if not pop.count():break
            assert abs(pop.bounding_box()['height']-height)<1
            assert abs(rows.evaluate('e=>e.scrollTop')-before)<1
        assert outer_moved, 'outside wheel did not scroll the page'
        if pop.count():pop.locator('.popup-close').click()
        assert anchor.get_attribute('aria-expanded')=='false';assert not pop.count()
        # Repeat all association surfaces, including closing by Escape and navigation.
        for k,card_class in [('teachers','.teacher-record'),('modules','.module-record')]:
            nav(k);page.locator('[data-action=cards]').click();a=page.locator(card_class+' .cycle-modules button').first;a.click();pop.wait_for();assert a.get_attribute('aria-expanded')=='true';page.keyboard.press('Escape');assert a.get_attribute('aria-expanded')=='false';assert not pop.count()
        nav('plans');page.locator('[data-action=settings]:visible').first.click();add=d.locator('#add-recess');assert add.evaluate('e=>getComputedStyle(e).color')=='rgb(0, 123, 196)' if add.is_enabled() else True
        if add.is_enabled():assert add.evaluate('e=>getComputedStyle(e).borderColor')=='rgb(0, 123, 196)'
        d.locator('[data-action=personalizeRecess]').first.click();d.locator('[name=recess-1]').fill('25');d.locator('[name=recess-1-day-2]').fill('5');d.get_by_role('button',name='Guardar cambios').click();page.locator('.custom-week').wait_for()
        short=page.locator('.custom-break.short-break[data-day="2"]').first
        assert short.inner_text().endswith('5 min');assert short.bounding_box()['height']>=19,short.bounding_box();short.scroll_into_view_if_needed();shot('short-break-desktop')
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1000});page.wait_for_timeout(150)
            if width==390:
                # Wednesday is the customized day.
                day=page.locator('[name=viewday]');day.select_option('2');page.wait_for_timeout(100)
            free=page.locator('.week .slotadd').first;free.wait_for();b=free.bounding_box();t=free.locator('.free-slot-time').bounding_box();label=free.locator('.free-slot-label').bounding_box()
            assert b['y']<=t['y'] and t['y']+t['height']<=b['y']+b['height'],(b,t)
            assert label['y']+label['height']<=t['y']+1,(label,t)
            free.scroll_into_view_if_needed();shot('free-slot-'+str(width))
        assert not errors,errors
        browser.close();print('v26: wheel scroll, stable popup, active trigger, small break, free slot labels and recess button OK')
if __name__=='__main__':main()
