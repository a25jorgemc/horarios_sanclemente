"""Run with python -m tests.browser after installing Playwright and Chromium."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from tests.support import Fixture

def check_page(page):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(page.url,page.viewport_size)
    assert page.locator('h1').last.is_visible()

def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':900})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(f.url)
        def screenshot(name):
            if os.getenv('SHOT_DIR'):
                path=Path(os.environ['SHOT_DIR']);path.mkdir(exist_ok=True,parents=True)
                page.screenshot(path=str(path/(name+'.png')))
        widths=(390,768,1024,1440,1920)
        for width in widths:
            page.set_viewport_size({'width':width,'height':900})
            page.get_by_label('Correo electrónico').wait_for()
            check_page(page)
            if width==1440: screenshot('login')
        def login(email,password):
            page.get_by_label('Correo electrónico').fill(email)
            page.get_by_label('Contraseña',exact=True).fill(password)
            page.get_by_role('button',name='Iniciar sesión').click()
        login('admin@centro.test','AdminPrueba2026')
        page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        for width in widths:
            page.set_viewport_size({'width':width,'height':900})
            for name in ('Alumnos','Ciclos formativos','Módulos','Horarios'):
                page.get_by_role('navigation').get_by_role('button',name=('Ciclos' if name=='Ciclos formativos' and width<992 else name),exact=True).click()
                check_page(page)
                if width in (390,1440) and name in ('Alumnos','Horarios'):screenshot(name+str(width))
                dialogs={'Alumnos':('add','Crear alumno'),'Ciclos formativos':('groups','Grupos de'),
                         'Módulos':('add','Crear módulo'),'Horarios':('settings','Configurar horario')}
                action,title=dialogs[name]
                page.locator('[data-action="'+action+'"]:visible').first.click()
                dialog=page.get_by_role('dialog')
                assert dialog.is_visible() and title in dialog.get_by_role('heading').first.inner_text()
                assert dialog.evaluate('(d) => d.getBoundingClientRect().right <= innerWidth')
                dialog.get_by_role('button',name='Cerrar',exact=True).click()
        page.get_by_role('navigation').get_by_role('button',name='Alumnos').click()
        page.get_by_role('button',name='Crear alumno').filter(visible=True).click()
        page.get_by_role('dialog').get_by_label('Nombre',exact=True).fill('Prueba')
        page.get_by_role('dialog').get_by_label('Primer apellido').fill('Navegador')
        page.get_by_role('dialog').get_by_label('DNI').fill('00000001R')
        page.get_by_role('dialog').get_by_label('Correo electrónico').fill('navegador@centro.test')
        page.get_by_role('dialog').get_by_label('Ciclo formativo',exact=True).select_option('1')
        dialog=page.get_by_role('dialog')
        course=dialog.get_by_label('Curso',exact=True)
        course.click()
        dropdown=dialog.get_by_role('listbox',name='Curso')
        assert dropdown.bounding_box()['y'] >= course.bounding_box()['y']+course.bounding_box()['height']-1
        dropdown.get_by_role('option',name='1º curso',exact=True).click()
        assert dialog.get_by_label('Programación · MP0485').is_visible()
        course.select_option('2')
        assert dialog.get_by_label('Desarrollo web en entorno cliente · MP0612').is_visible()
        assert not dialog.get_by_label('Programación · MP0485').count()
        dialog.locator('[name=repeating-1]').check()
        dialog.get_by_label('Programación · MP0485').check()
        assert not dialog.locator('.enroll-group').count()
        assert not dialog.get_by_label('Desarrollo de interfaces · MP0488').count()
        page.get_by_role('dialog').get_by_role('button',name='Crear alumno',exact=True).click()
        page.get_by_role('heading',name='Alumno creado correctamente').wait_for()
        page.get_by_role('button',name='Entendido').click()
        page.get_by_text('navegador@centro.test',exact=True).wait_for()
        page.locator('button[data-action=account]').click()
        page.get_by_role('button',name='Cerrar sesión').click()
        login('lucia@centro.test','AlumnoPrueba2026')
        page.get_by_label('Nueva contraseña').fill('MiNuevaClave2026')
        page.get_by_label('Repetir contraseña').fill('MiNuevaClave2026')
        page.get_by_role('button',name='Confirmar contraseña').click()
        page.get_by_role('button',name='Crear mi horario').click()
        page.get_by_role('heading',name='Mis módulos').wait_for()
        for width in widths:
            page.set_viewport_size({'width':width,'height':900})
            for label in ('Mis módulos','Mi horario'):
                page.get_by_role('navigation').get_by_role('button',name=label,exact=True).click()
                check_page(page)
            if width in (390,1440):screenshot('alumno'+str(width))
        page.get_by_role('link',name='Exportar a PDF').click()
        page.get_by_label('Nombre del archivo').fill('mi-horario.pdf')
        with page.expect_download() as downloading:page.get_by_role('button',name='Descargar PDF').click()
        assert downloading.value.suggested_filename=='mi-horario.pdf'
        page.get_by_role('button',name='Entendido').click()
        page.get_by_role('button',name='Cambiar módulos').click()
        page.get_by_role('button',name='Deseleccionar todos').click()
        page.get_by_text('0 de 4 seleccionados').wait_for()
        page.reload()
        page.get_by_text('0 de 4 seleccionados').wait_for()
        assert not errors,errors
        print('Acceso, acceso directo, primer acceso, alta de alumno, preferencias, PDF y seis vistas en cinco anchuras: OK')
        browser.close()

if __name__=='__main__':main()
