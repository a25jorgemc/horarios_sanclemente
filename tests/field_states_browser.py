"""DOM regression tests, using real API fixtures and Chromium without browser HTTP navigation.
The Python bridge transports fetch to the same test server, useful in restricted CI.
"""
import base64
import http.cookiejar
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.support import Fixture

ROOT=Path(__file__).resolve().parents[1]/'static'

def bundle():
    chunks=[]
    for module in ('ui','catalog','planner','select-menu','main'):
        src=(ROOT/(module+'.js')).read_text()
        names=re.findall(r'^export (?:async )?(?:const|function) ([\w$]+)',src,re.M)
        src=re.sub(r'^import \{([^}]+)\} from [\'\"]\./([\w-]+)\.js[\'\"]',lambda m:'const {'+m[1]+'}=modules['+json.dumps(m[2])+']',src,flags=re.M)
        src=re.sub(r'^import [\'\"]\./[\w-]+\.js[\'\"]\s*','',src,flags=re.M)
        src=re.sub(r'^export ','',src,flags=re.M)
        chunks.append('modules['+json.dumps(module)+']=await (async()=>{\n'+src+'\nreturn {'+','.join(names)+'}\n})();')
    return 'async()=>{const modules={};'+ '\n'.join(chunks)+'}'

def run():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def bridge(source,path,opts):
            req=urllib.request.Request(f.url+path,data=opts.get('body','').encode() if opts.get('method')=='POST' else None,headers=opts.get('headers',{}),method=opts.get('method','GET'))
            try:r=opener.open(req)
            except urllib.error.HTTPError as e:r=e
            return {'status':r.status,'body':r.read().decode()}
        page.expose_binding('httpBridge',bridge)
        html=(ROOT/'index.html').read_text();html=re.sub(r'<link rel="stylesheet"[^>]+>','',html);html=re.sub(r'<script[^>]+></script>','',html)
        css=(ROOT/'bootstrap.min.css').read_text()+(ROOT/'style.css').read_text()
        css=css.replace('/static/inter.woff2','data:font/woff2;base64,'+base64.b64encode((ROOT/'inter.woff2').read_bytes()).decode())
        html=html.replace('</head>','<style>'+css+'</style></head>')
        page.set_content(html)
        page.evaluate("()=>{window.fetch=async (path,opts={})=>{const r=await httpBridge(path,opts);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>JSON.parse(r.body)}}}")
        page.evaluate(bundle())
        def pos(locator):
            return locator.bounding_box()
        def icon_center(field):
            icon=pos(field.locator('xpath=..').locator('.field-state'));rect=pos(field)
            assert abs(icon['y']+icon['height']/2-rect['y']-rect['height']/2)<1,(icon,rect)
        def state(field):return field.locator('xpath=../..')
        email=page.get_by_label('Correo electrónico');password=page.get_by_label('Contraseña',exact=True)
        for width in (1440,390,1024,768):
            page.set_viewport_size({'width':width,'height':900});email.fill('');password.fill('');email.focus();password.focus()
            assert state(email).locator('.field-message').inner_text()=='Introduce tu correo electrónico.'
            password.blur();assert state(password).locator('.field-message').inner_text()=='Introduce tu contraseña.'
            icon_center(email);icon_center(password)
            before=pos(password);x=pos(email)['x'];email.fill('admin@centro.test');assert abs(pos(password)['y']-before['y'])<1 and abs(pos(email)['x']-x)<1
            email.fill('incorrecto');assert state(email).locator('.field-message').inner_text()=='Introduce un correo electrónico válido.'
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size({'width':1440,'height':900})
        email.fill('admin@centro.test');password.fill('AdminPrueba2026')
        def white(field):assert field.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(255, 255, 255)'
        white(email);white(password)
        submit=page.get_by_role('button',name='Iniciar sesión');submit.hover();page.wait_for_timeout(200)
        assert submit.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(0, 91, 145)'
        submit.click()
        page.get_by_role('heading',name='¡Sesión iniciada!').wait_for()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        assert not f.smtp.messages,'Login must not send email'
        assert not page.locator('#sort').count();assert page.locator('th .table-sort').count()==6
        page.locator('th .table-sort').first.click();assert page.locator('th[aria-sort=descending]').count()==1
        page.locator('[data-action=add]:visible').click();dialog=page.locator('#dialog')
        second=dialog.get_by_label('Segundo apellido (opcional)');second.focus();second.blur();assert not state(second).evaluate("el=>el.classList.contains('has-ok')");assert not state(second).locator('svg').count()
        name=dialog.get_by_label('Nombre',exact=True);name.focus();name.blur();assert state(name).locator('.field-message').inner_text()=='Introduce el nombre.';icon_center(name)
        before=pos(second);name.fill('Ana');assert abs(pos(second)['y']-before['y'])<1
        dialog.locator('.student-cycle-picker summary').click();dialog.locator('[name=student-cycle][value="1"]').check();dialog.locator('.student-cycle-picker summary').click();select=dialog.get_by_label('Curso',exact=True);icon_center(select)
        ir=pos(select.locator('xpath=..').locator('.field-state'));sr=pos(select);assert sr['x']+sr['width']-(ir['x']+ir['width'])>=39
        white(name);white(select)
        # Real student creation and centered confirmation at desktop and mobile widths.
        dialog.get_by_label('DNI').fill('00000001R')
        dialog.get_by_label('Primer apellido').fill('Prueba')
        dialog.get_by_label('Correo electrónico').fill('ui-prueba@centro.test')
        dialog.get_by_label('Curso',exact=True).select_option('2')
        dialog.get_by_role('button',name='Crear alumno',exact=True).click()
        dialog.get_by_role('heading',name='Alumno creado correctamente').wait_for()
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':900});r=dialog.bounding_box()
            assert abs((r['x']+r['width']/2)-width/2)<20 and abs((r['y']+r['height']/2)-450)<2,(width,r)
            assert not page.locator('.notice').count()
        page.set_viewport_size({'width':1440,'height':900})
        dialog.get_by_role('button',name='Entendido').click()
        row=page.locator('tr').filter(has_text='ui-prueba@centro.test')
        row.get_by_role('button',name='Editar').click()
        dialog.get_by_label('Segundo apellido (opcional)').fill('Lago')
        dialog.get_by_role('button',name='Guardar cambios').click()
        dialog.get_by_role('heading',name='Cambios guardados correctamente').wait_for()
        dialog.get_by_role('button',name='Entendido').click()
        row=page.locator('tr').filter(has_text='ui-prueba@centro.test')
        row.get_by_role('button',name='Eliminar').click()
        danger=dialog.get_by_role('button',name='Eliminar alumno');danger.hover();page.wait_for_timeout(200)
        assert danger.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgb(169, 34, 46)'
        danger.click();dialog.get_by_role('heading',name='Alumno eliminado correctamente').wait_for()
        dialog.get_by_role('button',name='Entendido').click()
        assert not page.locator('tr').filter(has_text='ui-prueba@centro.test').count()
        for tab in ('Ciclos formativos','Módulos'):
            page.get_by_role('navigation').get_by_role('button',name=tab,exact=True).click()
            page.locator('[data-action=table]:visible').click();assert not page.locator('#sort').count()
            page.locator('[data-action=add]:visible').click()
            if tab=='Módulos':
                dialog.locator('.association-details summary').click();dialog.locator('input[name=cycles]').first.check();dialog.locator('.association-details summary').click()
            field=dialog.get_by_label('Nombre',exact=True);code=dialog.get_by_label('Código *',exact=True)
            field.focus();field.blur();assert state(field).locator('.field-message').inner_text()==('Introduce el nombre del ciclo.' if tab=='Ciclos formativos' else 'Introduce el nombre del módulo.')
            icon_center(field);code.focus();code.blur();assert state(code).locator('.field-message').inner_text()=='Introduce el código.'
            before=pos(code);field.fill('Prueba');white(field);assert abs(pos(code)['y']-before['y'])<1
            code.fill('TESTUI'+('C' if tab=='Ciclos formativos' else 'M'))
            if tab=='Ciclos formativos':
                dialog.get_by_label('Descripción').fill('Ciclo de prueba visual')
                dialog.get_by_label('Duración').select_option('2')
                dialog.get_by_label('Categoría *').select_option('Grado superior')
                title='Ciclo creado correctamente';kind='ciclo'
            else:
                dialog.get_by_label('Sesiones semanales').fill('2')
                dialog.get_by_label('Profesor asignado').fill('Docente de pruebas')
                title='Módulo creado correctamente';kind='módulo'
            dialog.get_by_role('button',name='Crear '+kind,exact=True).click()
            dialog.get_by_role('heading',name=title).wait_for()
            assert dialog.evaluate('d=>d.classList.contains("result-dialog")')
            dialog.get_by_role('button',name='Entendido').click()
            # Search avoids pagination and tests editing and deleting the record.
            page.locator('#query').fill('TESTUI'+('C' if tab=='Ciclos formativos' else 'M'))
            row=page.locator('tr').filter(has_text='TESTUI'+('C' if tab=='Ciclos formativos' else 'M'))
            row.get_by_role('button',name='Editar').click()
            dialog.get_by_label('Nombre',exact=True).fill('Prueba editada '+kind)
            dialog.get_by_role('button',name='Guardar cambios').click()
            dialog.get_by_role('heading',name='Cambios guardados correctamente').wait_for()
            dialog.get_by_role('button',name='Entendido').click()
            row=page.locator('tr').filter(has_text='TESTUI'+('C' if tab=='Ciclos formativos' else 'M'))
            row.get_by_role('button',name='Eliminar').click()
            dialog.get_by_role('button',name='Eliminar '+kind,exact=True).click()
            dialog.get_by_role('heading',name=kind.capitalize()+' eliminado correctamente').wait_for()
            dialog.get_by_role('button',name='Entendido').click()
        # Regression: pagination and module badges match the reference geometry.
        page.locator('#query').fill('')
        page.locator('[data-action=cards]:visible').click()
        pager=page.locator('.pager')
        assert pager.locator('[data-action=page][aria-current=page]').inner_text()=='1'
        assert not pager.locator('[data-action=prev]').count()
        assert pager.locator('[data-action=page]').first.bounding_box()['width']==28
        assert pager.locator('[data-action=next]').count()
        assert pager.locator('[data-action=next]').bounding_box()['x']>pager.locator('[data-action=page]').last.bounding_box()['x']
        pager.locator('[data-action=next]').click()
        assert pager.locator('[data-action=prev]').count()
        assert not pager.locator('[data-action=next]').count()
        pager.locator('[data-action=all]').click();assert not pager.locator('[data-action=page]').count()
        assert 'Ver por páginas' in pager.inner_text()
        pager.locator('[data-action=all]').click()
        page.locator('[data-action=table]:visible').click()
        badge=page.locator('.table-cycle-line .cycle-abbr').first
        offsets=badge.evaluate("el=>{const r=el.getBoundingClientRect(),t=document.createRange();t.selectNodeContents(el);const b=t.getBoundingClientRect();return [Math.abs(r.x+r.width/2-b.x-b.width/2),Math.abs(r.y+r.height/2-b.y-b.height/2)]}")
        assert max(offsets)<2,offsets
        page.locator('tr').first.locator('th').first.wait_for()
        page.locator('tbody tr').first.get_by_role('button',name='Editar').click()
        assert 'Configuración académica' not in dialog.inner_text()
        summary=dialog.locator('.association-details summary')
        def aligned_indicators():
            tick=summary.locator('.association-tick').bounding_box();arrow=summary.locator('.association-arrow').bounding_box()
            assert tick and arrow and tick['x']+tick['width']<arrow['x'] and abs((tick['y']+tick['height']/2)-(arrow['y']+arrow['height']/2))<4,(tick,arrow)
        aligned_indicators();summary.click();aligned_indicators();summary.click()
        dialog.get_by_role('button',name='Cancelar').click()
        # Regression: existing cycle with an empty legacy description can still add a module.
        page.get_by_role('navigation').get_by_role('button',name='Ciclos formativos',exact=True).click()
        page.locator('[data-action=table]:visible').click()
        row=page.locator('tr').filter(has_text='D3IFC000300')
        row.locator('[data-action=linked]').first.click()
        page.locator('#associated-popup').get_by_role('button',name='＋ Añadir módulo').click()
        assert not dialog.get_by_label('Descripción').input_value()
        dialog.locator('.association-details summary').click()
        unchecked=dialog.locator('input[name=modules]:not(:checked)').first
        mid=int(unchecked.get_attribute('value'));unchecked.check()
        assert dialog.get_by_role('button',name='Guardar cambios').is_enabled()
        dialog.locator('.association-details summary').click()
        dialog.get_by_role('button',name='Guardar cambios').click()
        dialog.get_by_role('heading',name='Cambios guardados correctamente').wait_for()
        from db import transaction
        with transaction() as d:
            assert d.one('SELECT 1 FROM module_cycles WHERE cycle=? AND module=?',(1,mid))
        dialog.get_by_role('button',name='Entendido').click()
        page.get_by_role('navigation').get_by_role('button',name='Alumnos',exact=True).click()
        page.locator('tbody tr').first.get_by_role('button',name='Editar').click()
        item=dialog.locator('#module-grid .enrollment-options label:has(input:checked)').first
        assert item.evaluate('el=>getComputedStyle(el).backgroundColor')=='rgba(0, 0, 0, 0)'
        assert item.evaluate('el=>getComputedStyle(el).borderTopWidth')=='0px'
        dialog.get_by_role('button',name='Cancelar').click()
        page.get_by_role('button',name='Administración').click();page.get_by_role('button',name='Mi perfil').click()
        assert page.locator('.profile-value').count()==6
        assert not page.locator('.profile-layout input,.profile-layout select,.profile-layout textarea').count()
        page.locator('.profile-value').first.click();assert not page.locator('.profile-value:focus').count()
        page.get_by_role('button',name='Administración').click();page.get_by_role('button',name='Cerrar sesión').click()
        page.get_by_label('Correo electrónico').fill('lucia@centro.test');page.get_by_label('Contraseña',exact=True).fill('AlumnoPrueba2026');page.get_by_role('button',name='Iniciar sesión').click()
        new=page.get_by_label('Nueva contraseña');new.fill('abc');assert 'Al menos 8 caracteres' in state(new).locator('.field-message').inner_text();icon_center(new)
        repeat=page.get_by_label('Repetir contraseña');new.fill('NuevaClave2026');repeat.fill('incorrecta');assert state(repeat).locator('.field-message').inner_text()=='Las contraseñas no coinciden.'
        repeat.fill('NuevaClave2026');page.get_by_role('button',name='Confirmar contraseña').click();page.get_by_role('button',name='Crear mi horario').click();page.get_by_role('heading',name='Mis módulos').wait_for()
        assert not errors,errors
        print('Chromium: acceso directo sin correo, campos blancos, hover primario/peligro, confirmaciones centradas, alta/edición/baja, validación, estabilidad, iconos, tablas, select, primer acceso, perfil estático, asociación desde popup, paginación, centrado de siglas y API real: OK')
        browser.close()

if __name__=='__main__':run()
