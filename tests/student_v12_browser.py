"""Targeted Chromium smoke tests for personal timetable V11."""
import base64, http.cookiejar, re, urllib.request, urllib.error
from tests.field_states_browser import bundle, ROOT
from playwright.sync_api import sync_playwright
from tests.support import Fixture
from db import transaction

def main():
    with Fixture() as f,sync_playwright() as pw:
        with transaction() as d:
            plan=d.insert('plans',dict(cohort=1,start=525,duration=50,pause=30,slots=6,after_slot=3,published=1))
            d.insert('lessons',dict(plan=plan,module=8,room=2,day=0,slot=0))
            d.run('INSERT INTO enrollments (student,module,cohort,selected) VALUES (?,?,?,?)',(2,8,1,1))
            d.run('UPDATE lessons SET room=2 WHERE id=2')
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def bridge(source,path,opts):
            req=urllib.request.Request(f.url+path,data=opts.get('body','').encode() if opts.get('method')=='POST' else None,headers=opts.get('headers',{}),method=opts.get('method','GET'))
            try:r=opener.open(req)
            except urllib.error.HTTPError as e:r=e
            return {'status':r.status,'body':r.read().decode()}
        page.expose_binding('httpBridge',bridge)
        html=(ROOT/'index.html').read_text();html=re.sub(r'<link rel="stylesheet"[^>]+>','',html);html=re.sub(r'<script[^>]+></script>','',html)
        css=(ROOT/'bootstrap.min.css').read_text()+(ROOT/'style.css').read_text();css=css.replace('/static/inter.woff2','data:font/woff2;base64,'+base64.b64encode((ROOT/'inter.woff2').read_bytes()).decode())
        html=html.replace('</head>','<style>'+css+'</style></head>');page.set_content(html)
        page.evaluate("()=>{window.fetch=async (path,opts={})=>{const r=await httpBridge(path,opts);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>JSON.parse(r.body)}}}")
        page.evaluate(bundle())
        page.get_by_label('Correo electrónico').fill('admin@centro.test');page.get_by_label('Contraseña',exact=True).fill('AdminPrueba2026');page.get_by_role('button',name='Iniciar sesión').click();page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        row=page.locator('tr').filter(has_text='Lucía')
        row.get_by_role('button',name='Editar').click();dialog=page.locator('#dialog')
        assert dialog.locator('input[name=student-cycle]:checked').count()==2
        assert dialog.locator('.student-membership').count()==2
        dialog.locator('[name=repeating-1]').check();assert dialog.locator('[name=repeating-1]').is_checked()
        dialog.locator('[name=enroll-8-1]').check()
        # Toggle the second cycle independently; both cohorts have their own year/group.
        dialog.locator('[name=repeating-2]').check();assert dialog.locator('[name=repeating-1]').is_checked()
        dialog.locator('[name=repeating-2]').uncheck();assert dialog.locator('[name=repeating-1]').is_checked()
        dialog.get_by_role('button',name='Guardar cambios').click();dialog.get_by_role('heading',name='Cambios guardados correctamente').wait_for();dialog.get_by_role('button',name='Entendido').click()
        with transaction() as d:
            memberships=d.rows('SELECT * FROM student_cohorts WHERE student=2 ORDER BY cohort')
            assert [(m['cohort'],m['repeating']) for m in memberships]==[(3,1),(7,0)],memberships
            assert d.one('SELECT * FROM enrollments WHERE student=2 AND module=8 AND cohort=1')
        # Create with two cycles and independent years.
        page.locator('[data-action=add]:visible').click();dialog.get_by_label('Nombre',exact=True).fill('Ana');dialog.get_by_label('DNI').fill('00000001R');dialog.get_by_label('Primer apellido').fill('Vidal');dialog.get_by_label('Correo electrónico').fill('ana.multiple@centro.test');dialog.locator('.student-cycle-picker summary').click();dialog.locator('[name=student-cycle][value="1"]').check();dialog.locator('[name=student-cycle][value="2"]').check();dialog.locator('.student-cycle-picker summary').click();dialog.locator('[name=student-year-1]').select_option('2');dialog.locator('[name=student-year-2]').select_option('2');assert dialog.locator('[name=repeating-1]').count()==1 and dialog.locator('[name=repeating-2]').count()==1
        dialog.locator('[name=enroll-1-3]').check();dialog.locator('[name=enroll-4-7]').check();dialog.get_by_role('button',name='Crear alumno',exact=True).click();dialog.get_by_role('heading',name='Alumno creado correctamente').wait_for();dialog.get_by_role('button',name='Entendido').click()
        with transaction() as d:
            uid=d.one('SELECT id FROM users WHERE email=?',('ana.multiple@centro.test',))['id'];assert len(d.rows('SELECT * FROM student_cohorts WHERE student=?',(uid,)))==2
        page.locator('[data-action=account]').click();page.get_by_role('button',name='Cerrar sesión').click()
        page.get_by_label('Correo electrónico').fill('lucia@centro.test');page.get_by_label('Contraseña',exact=True).fill('AlumnoPrueba2026');page.get_by_role('button',name='Iniciar sesión').click()
        page.locator('.auth-back-link').wait_for();assert page.locator('.auth-back-link').evaluate("e=>getComputedStyle(e).justifyContent")=='center'
        page.get_by_label('Nueva contraseña').fill('MiNuevaClave2026');page.get_by_label('Repetir contraseña').fill('MiNuevaClave2026');page.get_by_role('button',name='Confirmar contraseña').click();page.get_by_role('button',name='Crear mi horario').click()
        pending=page.locator('.student-module').filter(has_text='Programación');pending.locator('.overlap-trigger').hover();tip=pending.locator('.overlap-tooltip');tip.wait_for();assert 'Lunes' in tip.inner_text();page.mouse.move(2,2);tip.wait_for(state='hidden')
        card=page.locator('.student-module').filter(has_text='Desarrollo web en entorno cliente');card.locator('[data-action=moduleColor]').click();page.locator('#cycle-color-pop:popover-open').wait_for();page.locator('#draft-hex').fill('123456');page.locator('#color-apply').click();page.locator('#cycle-color-pop').wait_for(state='detached');assert card.locator('.module-color-button .dot').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(18, 52, 86)'
        page.get_by_role('navigation').get_by_role('button',name='Mi horario',exact=True).click();page.locator('.personal-collision').first.wait_for();assert page.locator('.student-identity-cycles').inner_text().count('2º')==2;blocks=page.locator('.personal-event-slot').filter(has=page.locator('.event > strong',has_text='DWEC'));assert blocks.count()==1,blocks.count();assert '2 sesiones' in blocks.inner_text();page.locator('.personal-collision .overlap-trigger').first.hover();tip=page.locator('.overlap-tooltip:visible').first;tip.wait_for();assert 'DWEC' in tip.inner_text();page.screenshot(path='/tmp/v12-student-grid.png');page.mouse.move(2,2);tip.wait_for(state='hidden')
        page.get_by_role('button',name='Cambiar módulos').click();page.get_by_role('button',name='Deseleccionar todos').click();page.get_by_text('0 de 5 seleccionados').wait_for();page.get_by_role('navigation').get_by_role('button',name='Mi horario',exact=True).click();page.get_by_text('Todavía no has elegido tus módulos').wait_for();assert page.get_by_role('button',name='Exportar a PDF').is_disabled();assert page.locator('.week .day').count()==5;page.screenshot(path='/tmp/v12-student-empty.png')
        page.get_by_role('button',name='Elegir mis módulos').click();page.set_viewport_size({'width':390,'height':844});page.locator('.student-module').first.locator('[data-action=moduleColor]').click();pop=page.locator('#cycle-color-pop:popover-open');pop.wait_for();assert pop.evaluate('e=>e.getBoundingClientRect().right<=innerWidth && e.getBoundingClientRect().bottom<=innerHeight');page.screenshot(path='/tmp/v12-student-color.png');assert not errors,errors
        browser.close();print('V12: first access, pending overlap, colour, collision layout, empty week and mobile popover OK')
if __name__=='__main__':main()
