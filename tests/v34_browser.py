"""Regression: compact catalogue associations, student summaries and header help."""
import os,re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from tests.support import Client,Fixture
from tests.v22_browser import offline

def main():
    with Fixture() as f,sync_playwright() as pw:
        admin=Client(f);admin.login()
        admin.call('modules',dict(name='Módulo de tres ciclos',code='TEST34M',color='#112233',year=1,weekly=1,cycles=[1,2,3]))
        data=admin.call('state')['data']
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        if os.getenv('OFFLINE_DOM')=='1':offline(page,f)
        else:page.goto(f.url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        nav=lambda k:page.locator('nav [data-page='+k+']').click()
        def shot(name):
            if os.getenv('SHOT_DIR'):
                path=Path(os.environ['SHOT_DIR']);path.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(path/(name+'.png')))
        button=page.locator('[data-action=viewRecord]').first
        expect(button).to_have_text('Ver')
        assert button.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(226, 248, 239)'
        a,b=[page.locator('tbody tr').first.locator('[data-action='+k+']').bounding_box() for k in ('viewRecord','edit')];assert abs(a['height']-b['height'])<=1,(a,b)
        assert page.locator('td[data-col=cohort]').count()>0
        turns={g['turn_name'] for g in data['cohorts'] if g.get('turn_name')}
        for cell in page.locator('td[data-col=cohort]').all():
            assert all(t not in cell.inner_text().split(' · ')[1:] for t in turns),cell.inner_text()
        button.click();expect(page.get_by_role('heading',name='Ver alumno')).to_be_visible();expect(page.locator('#dialog .profile-label').filter(has_text='Turno').first).to_be_visible();assert page.locator('#dialog input,#dialog select,#dialog textarea,#dialog [type=submit]').count()==0
        page.locator('#dialog header [data-action=close]').click()
        shot('students')
        nav('teachers');head=page.locator('th[data-col=dni]');trigger=head.locator('.help-trigger');glyph=trigger.locator('.help-glyph');a,b,c=[x.bounding_box() for x in (head.locator('.table-sort span'),trigger,glyph)];assert c['x']>=a['x']+a['width']-1 and c['x']-(a['x']+a['width'])<=3,(a,b,c);assert c['y']<a['y'] and b['width']>=18 and b['height']>=24,(a,b,c)
        trigger.hover();expect(page.locator('.context-tip')).to_be_visible();trigger.click();expect(page.locator('.context-toggle')).to_be_visible();page.locator('.help-close').click();head.locator('.table-sort').click();assert head.get_attribute('aria-sort')!='none'
        for k in ('teachers','cycles','modules'):
            nav(k)
            if k=='modules':page.locator('#query').fill('TEST34M')
            for a in page.locator('.tablebox .associated').all():
                assert a.locator('.linked-chip').count()==1
                row=a.locator('xpath=ancestor::tr');rid=int(row.locator('[data-action=edit]').get_attribute('data-id'))
                total=len({l['module'] for l in data['teacher_modules'] if l['teacher']==rid}) if k=='teachers' else len([l for l in data['links'] if l['cycle' if k=='cycles' else 'module']==rid])
                more=a.locator('.linked-more');assert more.count()==(total>1),(k,rid,total)
                if total>1:expect(more).to_have_text(f'+{total-1} más')
            more=page.locator('.tablebox .linked-more').first
            if more.count():
                total=int(re.search(r'\d+',more.inner_text())[0])+1;more.click();expect(page.locator('#associated-popup .linked-row')).to_have_count(total);page.locator('#associated-popup .popup-close').click()
            shot(k)
        expect(page.locator('.tablebox .linked-more')).to_have_text('+2 más')
        page.set_viewport_size({'width':390,'height':844});nav('students');page.locator('[data-action=cards]').click();actions=page.locator('.record .actions').first
        assert actions.locator('button').count()==3
        b=[a.bounding_box() for a in actions.locator('button').all()];assert max(x['y'] for x in b)-min(x['y'] for x in b)<=1 and max(x['width'] for x in b)-min(x['width'] for x in b)<=1,b
        assert all(t not in page.locator('.record .student-group').first.inner_text() for t in turns)
        shot('mobile-students');assert not errors,errors
        browser.close();print('v34: exact overflow counts, full popup, summary without turn, green view, header help and responsive actions OK')
if __name__=='__main__':main()
