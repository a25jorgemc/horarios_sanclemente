"""Shared pager in the table view, pending modules option and slot picker tick."""
import os
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
from db import initialize
from tests.support import Fixture

def main():
    with Fixture() as f,sync_playwright() as pw:
        with patch.dict(os.environ,{'DEMO_DATA':'1'}):initialize()
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(7000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        shot=lambda name,target=None:(target or page).screenshot(path=os.path.join(os.environ['SHOT_DIR'],name+'.png')) if os.getenv('SHOT_DIR') else None
        page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        expect(page.get_by_role('heading',name='Gestión de alumnos')).to_be_visible(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        pager=page.locator('.pager');rows=page.locator('.tablebox tbody tr');size=page.locator('#page-size')
        labels=lambda:[x.strip() for x in pager.locator('.pager-actions button:not(.pager-all)').all_inner_texts()]
        total=int(pager.locator('.pager-summary small').first.inner_text().split(' de ')[1]);last=-(-total//6)
        assert last>=4 and labels()==['1','…',str(last),'Siguiente'],labels()
        shot('first');pager.locator('[data-action=next]').click();assert labels()==['Anterior','1','2','…',str(last),'Siguiente'],labels()
        pager.locator('.pager-ellipsis').click();jump=pager.locator('.pager-jump');jump.fill('3');jump.press('Enter')
        assert labels()==['Anterior','1','…','3','…',str(last),'Siguiente'] or last==4,labels();shot('middle')
        expect(pager.locator('.pager-summary')).to_contain_text('13–18 de')
        # Sorting goes back to the first page and the pager follows.
        page.locator('.table-sort[data-key=email]').click();expect(pager.locator('[aria-current=page]')).to_have_text('1');assert labels()==['1','…',str(last),'Siguiente'],labels();expect(rows).to_have_count(6)
        pager.locator('[data-number="'+str(last)+'"]').click();assert labels()==['Anterior','1','…',str(last)],labels()
        pager.locator('[data-action=all]').click();expect(rows).to_have_count(total);pager.locator('[data-action=all]').click()
        # Records per page: whole numbers from 1 to the number of records.
        size.fill(str(total+1));expect(page.locator('#page-size-error')).to_contain_text('del 1 al '+str(total));shot('invalid');size.press('Enter');expect(size).to_have_value('6')
        expect(page.locator('#page-size-error')).to_be_hidden()
        for value in ('0',''):size.fill(value);size.press('Enter');expect(size).to_have_value('6')
        size.fill('');size.press_sequentially('-4');expect(size).to_have_value('4');size.press('Enter');expect(rows).to_have_count(4)
        size.fill(str(total));size.press('Enter');expect(rows).to_have_count(total);expect(page.get_by_role('button',name='Aumentar registros por página')).to_be_disabled()
        # Pending modules: text centred with its checkbox and a raised help mark next to it.
        page.locator('#query').fill('lucia@centro.test');page.locator('[data-action=edit]:visible').first.click()
        option=page.locator('#dialog .repeat-settings').first;expect(option).to_contain_text('Tiene módulos pendientes');assert 'repetido' not in page.locator('#dialog').inner_text()
        option.scroll_into_view_if_needed();shot('pending',option)
        box=lambda s:option.locator(s).bounding_box();check,text,mark=box('input'),box('label span'),box('.help-glyph')
        middle=lambda b:b['y']+b['height']/2
        assert abs(middle(check)-middle(text))<1.5,(check,text)
        assert 0<=mark['x']-text['x']-text['width']<=8 and middle(mark)<middle(text)-2,(text,mark)
        page.locator('#dialog').screenshot(path=os.path.join(os.environ['SHOT_DIR'],'student.png')) if os.getenv('SHOT_DIR') else None
        tick=page.locator('#dialog .student-cycle-picker .association-tick');reference=(tick.locator('svg').inner_html(),tick.bounding_box()['width'])
        page.locator('#dialog header [data-action=close]').click()
        # The slot picker uses the same tick as the other selectors.
        nav('plans')
        page.get_by_role('button',name='Añadir sesión',exact=False).first.click()
        d=page.locator('#dialog');d.locator('#f-module').wait_for()
        d.locator('#f-module').click();menu=d.locator('#select-options');menu.locator('button:enabled').first.click()
        d.locator('.slot-details summary').click();d.locator('input[name=slots]:enabled').first.check()
        tick=d.locator('.session-slot-multi .association-tick');expect(tick).to_be_visible()
        assert (tick.locator('svg').inner_html(),tick.bounding_box()['width'])==reference
        shot('slots')
        assert not errors,errors
        browser.close();print('v43: pager, page size, pending modules option and slot tick OK')

if __name__=='__main__':main()
