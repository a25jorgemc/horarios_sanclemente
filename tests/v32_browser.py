"""Preventive loading regression: deliberate API latency, success, failure and quick requests.
Runs the real frontend with a test-only API adapter to control response timing.
"""
import base64
import functools
import os
import re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from tests.support import Client, Fixture

ROOT=Path(__file__).resolve().parents[1]

def main():
    with Fixture() as f, sync_playwright() as pw:
        client=Client(f)
        def request(path,payload=None):
            try:return {'status':200,'body':client.call(path,payload)}
            except AssertionError as error:return {'status':422,'body':{'error':str(error)}}
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or '/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1440,'height':1000});page.set_default_timeout(5000)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.expose_function('fixtureRequest',request)
        page.set_content('<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><main id="root"></main><dialog id="dialog"></dialog>')
        for name in ('bootstrap.min.css','style.css'):page.add_style_tag(content=(ROOT/'static'/name).read_text())
        @functools.lru_cache(None)
        def module(name):
            source=(ROOT/'static'/name).read_text()
            source=re.sub(r'([\'\"])\./([\w-]+\.js)\1',lambda m:m[1]+module(m[2])+m[1],source)
            return 'data:text/javascript;base64,'+base64.b64encode(source.encode()).decode()
        assets={'/static/'+p.name:'data:'+('image/svg+xml' if p.suffix=='.svg' else 'image/png')+';base64,'+base64.b64encode(p.read_bytes()).decode() for p in (ROOT/'static').iterdir() if p.suffix in ('.svg','.png')}
        page.evaluate('''assets=>{const load=()=>{for(const img of document.querySelectorAll('img[src]')){const src=img.getAttribute('src');if(assets[src])img.src=assets[src]}};new MutationObserver(load).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});load();}''',assets)
        page.evaluate('''() => {
          const storage=new Map();Object.defineProperty(window,'localStorage',{value:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,String(v))}});
          window.delays={state:2500,login:2500};window.failLogin=true;window.calls={};
          window.fetch=async (url,opts={})=>{const path=url.replace('/api/','');window.calls[path]=(window.calls[path]||0)+1;await new Promise(r=>setTimeout(r,window.delays[path]||0));const r=path==='login'&&window.failLogin?{status:422,body:{error:'Prueba de error de red'}}:await window.fixtureRequest(path,opts.body?JSON.parse(opts.body):null);return {ok:r.status<400,status:r.status,json:async()=>r.body};};
        }''')
        page.evaluate('url=>{void import(url)}',module('main.js'))
        expect(page.locator('.preventive-skeleton-row')).to_have_count(4)
        expect(page.locator('.preventive-wait')).to_be_visible(timeout=5000)
        if os.getenv('SHOT_DIR'):page.screenshot(path=os.path.join(os.environ['SHOT_DIR'],'initial.png'))
        expect(page.locator('#auth')).to_be_visible();expect(page.locator('.preventive-notice')).to_have_count(0)
        page.locator('#f-email').fill('admin@centro.test');page.locator('#f-password').fill('AdminPrueba2026');b=page.locator('#auth [type=submit]');b.click()
        expect(b).to_be_disabled();expect(b).to_contain_text('Accediendo…');expect(b.locator('.preventive-spinner')).to_be_visible();expect(b).to_have_css('background-color','rgb(0, 123, 196)')

        # The input validation must not re-enable a pending submit.
        page.locator('#f-password').fill('AdminPrueba2026');expect(b).to_be_disabled()
        expect(page.locator('.preventive-wait')).to_be_visible(timeout=5000)
        if os.getenv('SHOT_DIR'):page.screenshot(path=os.path.join(os.environ['SHOT_DIR'],'login.png'))
        expect(page.locator('#auth .feedback')).to_contain_text('Prueba de error de red');expect(b).to_be_enabled();expect(b).to_contain_text('Iniciar sesión');expect(page.locator('.preventive-notice')).to_have_count(0);assert page.evaluate('calls.login')==1
        # A quick success must not leave a loading state behind.
        page.evaluate('()=>{window.delays.login=0;window.failLogin=false}')
        b.click();page.get_by_role('heading',name='Gestión de alumnos').wait_for(timeout=10000);expect(page.locator('.preventive-notice')).to_have_count(0)
        # A modal action uses the same component with action-specific text.
        page.evaluate('async url=>{window.loaders=await import(url)}',module('loading.js'))
        page.evaluate('''()=>{const d=document.querySelector("#dialog");d.innerHTML='<button class="btn btn-primary">Publicar</button>';d.showModal();window.finishButton=loaders.beginButtonLoading(d.querySelector("button"));window.finishModal=loaders.beginLoading("publish")}''')
        modal_button=page.locator('#dialog button');expect(modal_button).to_contain_text('Publicando…');expect(modal_button).to_be_disabled();expect(page.locator('#dialog .preventive-wait')).to_be_visible(timeout=5000)
        page.evaluate('()=>{finishModal();finishButton();document.querySelector("#dialog").close()}');expect(page.locator('.preventive-notice')).to_have_count(0)
        # Exercise pending queries, concurrent cleanup and reduced motion at mobile size.
        page.evaluate('async url=>{window.loaders=await import(url)}',module('loading.js'))
        page.evaluate('()=>{window.finishA=loaders.beginLoading("suggest");window.finishB=loaders.beginLoading("state")}')
        expect(page.locator('.preventive-notice')).to_be_visible();page.evaluate('()=>finishA()');expect(page.locator('.preventive-notice')).to_be_visible();page.evaluate('()=>finishB()');expect(page.locator('.preventive-notice')).to_have_count(0)
        page.set_viewport_size({'width':390,'height':844});page.emulate_media(reduced_motion='reduce')
        page.evaluate('()=>{window.finishMobile=loaders.beginLoading("suggest")}');n=page.locator('.preventive-notice');expect(n).to_be_visible();r=n.bounding_box();assert r['x']>=0 and r['x']+r['width']<=390 and r['y']+r['height']<=844;assert n.locator('.preventive-spinner').evaluate('e=>getComputedStyle(e).animationName')=='preventive-rotate';page.evaluate('()=>finishMobile()');expect(n).to_have_count(0)
        assert not errors,errors
        browser.close();print('v32: initial skeleton, long wait, submit lock, failure recovery, quick success, concurrent requests, mobile and reduced motion OK')

if __name__=='__main__':main()
