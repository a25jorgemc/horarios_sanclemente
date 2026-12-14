"""Verify timing changes without overlap confirmation using Chromium and actual HTTP API."""
import base64,http.cookiejar,re,urllib.request,urllib.error
from tests.field_states_browser import bundle,ROOT
from tests.support import Fixture
from playwright.sync_api import sync_playwright
from db import transaction

def run():
    with Fixture() as f,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(7000)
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
        # Serve local design assets via the bridge for real visual checks.
        html=html.replace('</head>','<style>'+css+'</style></head>');page.set_content(html)
        page.evaluate("()=>{window.fetch=async (path,opts={})=>{const r=await httpBridge(path,opts);return {ok:r.status>=200&&r.status<300,status:r.status,json:async()=>JSON.parse(r.body)}}}")
        assets={f'/static/{p.name}':'data:'+('image/svg+xml' if p.suffix=='.svg' else 'image/png')+';base64,'+base64.b64encode(p.read_bytes()).decode() for p in ROOT.iterdir() if p.suffix in ('.svg','.png')}
        page.evaluate("assets=>{const sync=()=>{for(const n of document.images){const v=assets[n.getAttribute('src')];if(v)n.src=v}};new MutationObserver(sync).observe(document.body,{subtree:true,childList:true});sync()}",assets)
        page.evaluate(bundle());page.get_by_label('Correo electrónico').fill('admin@centro.test');page.get_by_label('Contraseña',exact=True).fill('AdminPrueba2026');page.get_by_role('button',name='Iniciar sesión').click();page.get_by_role('heading',name='Gestión de alumnos').wait_for()
        page.locator('nav [data-page=plans]').click()
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':900})
            for key,sel in [('start','[data-target=time][data-step="1"]'),('duration','[data-target=plan-duration][data-step="1"]'),('pause','[data-target=plan-pause][data-step="1"]')]:
                with transaction() as d:before=d.one('SELECT * FROM plans WHERE id=1')[key]
                if key=='start':page.locator('#start-minute').focus()
                page.locator(sel).click()
                page.locator('.break-feedback').filter(has_text='Franjas actualizadas.').wait_for()
                assert not page.locator('#dialog[open]').count()
                with transaction() as d:assert d.one('SELECT * FROM plans WHERE id=1')[key]==before+1
        assert not errors,errors;browser.close();print('V19 timing controls: start, duration and pause without confirmation on desktop and mobile OK')
if __name__=='__main__':run()
