"""Browser test: direct server by default, optionally use an in-memory WSGI bridge.
The bridge serves only the local test application, with the disposable test DB.
"""
import os
import io
from wsgiref.util import setup_testing_defaults
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from tests.support import Fixture
from app import app


def bridge(route):
    req=route.request; url=urlsplit(req.url); body=req.post_data_buffer or b''
    env={};setup_testing_defaults(env)
    env.update(REQUEST_METHOD=req.method,PATH_INFO=url.path,QUERY_STRING=url.query,SERVER_NAME=url.hostname,HTTP_HOST=url.netloc,SERVER_PORT='80',CONTENT_LENGTH=str(len(body)),**{'wsgi.input':io.BytesIO(body)})
    for key,val in req.all_headers().items():
        if key.lower()=='content-type':env['CONTENT_TYPE']=val
        elif key.lower() not in ('content-length','host'):env['HTTP_'+key.upper().replace('-','_')]=val
    response={}
    def start(status,headers,exc_info=None):response.update(status=int(status.split()[0]),headers=dict(headers))
    result=app(env,start)
    try: content=b''.join(result)
    finally:
        if hasattr(result,'close'):result.close()
    route.fulfill(status=response['status'],headers=response['headers'],body=content)


def main():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':900});page.set_default_timeout(6000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        url=f.url
        if os.getenv('WSGI_BRIDGE')=='1':
            url='http://horarios.test';page.route(url+'/**',bridge)
        page.goto(url)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');page.locator('#auth [type=submit]').click()
        page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000)
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':900})
            for k,keys in [('students',['category','modality','cycle','module']),('teachers',['modality','cycle','module']),('cycles',['category','modality']),('modules',['cycle','year'])]:
                page.locator('nav [data-page='+k+']').click()
                if k in ('students','teachers'):assert page.locator('.metrics').count()==0
                page.locator('.catalog-filter summary').click();assert page.locator('.facet-category').count()==len(keys)
                assert page.locator('.catalog-filter-panel input[type=checkbox]').count()==0
                page.locator('.facet-category[data-facet='+keys[0]+']').click();page.locator('.facet-submenu:visible .facet-value').first.click();assert page.locator('.filter-active').is_visible()
                page.locator('[data-action=clearFilters]').click()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),(k,width)
            page.locator('nav [data-page=students]').click();page.locator('[data-action=edit]:visible').first.click()
            d=page.locator('#dialog');assert d.locator('.student-fields .student-cycle-picker').count()==1
            assert d.locator('.student-fields input').first.get_attribute('name')=='dni'
            assert d.locator('.student-edit-actions [data-action=resetStudent]').is_visible()
            d.locator('[data-action=resetStudent]').click();assert d.is_visible();assert page.locator('.reset-confirm-dialog .btn-danger').is_visible();page.locator('.reset-dismiss').click();assert d.is_visible()
            d.locator('[data-action=close]').first.click()
            page.locator('nav [data-page=teachers]').click();page.locator('[data-action=add]:visible').first.click();assert d.locator('.teacher-module-list').is_visible();assert d.locator('[name=email]').count()==0;assert d.locator('.teacher-cycle').count()>0
            d.locator('#teacher-module-search').fill('MP0612');assert d.locator('.teacher-module-option:visible').count()>0;d.locator('[data-action=close]').first.click()
            page.locator('nav [data-page=plans]').click();page.locator('[data-action=settings]:visible').first.click();assert d.locator('.recess-table').is_visible()
            if d.locator('#add-recess').is_enabled():d.locator('#add-recess').click()
            assert d.locator('.recess-duration input').count()==2
            d.locator('[data-action=close]').first.click()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),('plans',width)
        assert not errors,errors
        browser.close();print('v21: navegador 1440/390 px: filtros, alumno, confirmación, profesorado y recreos OK')
if __name__=='__main__':main()
