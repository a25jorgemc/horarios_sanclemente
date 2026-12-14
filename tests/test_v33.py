import concurrent.futures
import threading
import unittest
from unittest.mock import patch
from http.cookies import SimpleCookie
from db import transaction,initialize
from scheduling import publication_complete
from security import auth,issue,Problem,now
from tests.support import Client,Fixture
import app as application

class V33(unittest.TestCase):
    def test_idle_renewal_and_expiry(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                s=d.one("SELECT token,expires FROM sessions WHERE stage='ready'")
                d.run('UPDATE sessions SET expires=? WHERE token=?',(now()+10,s['token']))
            self.assertEqual(admin.call('touch',{}),{'ok':True})
            with transaction() as d:
                expiry=d.one('SELECT expires FROM sessions WHERE token=?',(s['token'],))['expires']
                self.assertGreaterEqual(expiry,now()+3595)
                d.run('UPDATE sessions SET expires=? WHERE token=?',(now()+10,s['token']))
            self.assertEqual(admin.call('state')['stage'],'ready')
            with transaction() as d:
                self.assertGreaterEqual(d.one('SELECT expires FROM sessions WHERE token=?',(s['token'],))['expires'],now()+3595)
                d.run('UPDATE sessions SET expires=? WHERE token=?',(now()-1,s['token']))
            admin.call('touch',{},419)
            self.assertEqual(admin.call('state')['stage'],'guest')

    def test_login_does_not_lock_victim_across_sources(self):
        with Fixture():
            ip1,ip2='192.0.2.11','192.0.2.12'
            email='admin@centro.test'
            with transaction() as d:
                _,s=issue(d,None,'guest');_,other=issue(d,None,'guest')
            # Persist wrong attempts just as HTTP API does; only pair of source and account is limited.
            for i in range(8):
                with transaction() as d:
                    with self.assertRaises(Problem) as ex:auth(d,'login',{'email':email,'password':'incorrect'},s,ip1)
                    self.assertEqual(ex.exception.status,401)
            with self.assertRaises(Problem) as ex:
                with transaction() as d:auth(d,'login',{'email':email,'password':'incorrect'},s,ip1)
            self.assertEqual(ex.exception.status,429)
            with transaction() as d:
                _,valid=auth(d,'login',{'email':email,'password':'AdminPrueba2026'},other,ip2)
                self.assertEqual(valid['stage'],'ready')
            with self.assertRaises(Problem) as ex:
                with transaction() as d:auth(d,'login',{'email':email,'password':'AdminPrueba2026'},s,ip1)
            self.assertEqual(ex.exception.status,429)
            with transaction() as d:
                self.assertFalse(d.one('SELECT 1 FROM limits WHERE bucket=?',('login:'+email,)))

    def test_repair_legacy_publication_and_republish(self):
        with Fixture() as f:
            c=Client(f);d=c.login()['data'];p=next(x for x in d['plans'] if x['id']==1);l=next(x for x in d['lessons'] if x['plan']==p['id'])
            with transaction() as db:
                db.run('DELETE FROM lessons WHERE id=?',(l['id'],))
                db.run('UPDATE plans SET published=1 WHERE id=?',(p['id'],))
            initialize()
            result=c.call('state')['data']
            self.assertFalse(next(x for x in result['plans'] if x['id']==p['id'])['published'])
            c.call('publish',{'plan':p['id']},422)
            c.call('lesson',dict(plan=p['id'],module=l['module'],room=l['room'],day=l['day'],slots=[l['slot']],accept=True))
            result=c.call('publish',{'plan':p['id']})['data']
            self.assertTrue(next(x for x in result['plans'] if x['id']==p['id'])['published'])
            c.call('manageRoom',{'id':l['room'],'delete':True})
            with transaction(write=False) as db:
                self.assertTrue(all(publication_complete(db,x) for x in db.rows('SELECT * FROM plans WHERE published=1')))
                self.assertFalse(db.one('SELECT published FROM plans WHERE id=?',(p['id'],))['published'])

    def test_concurrent_read_requests(self):
        with Fixture() as f:
            a,b=Client(f),Client(f);a.login();b.login()
            original=application.catalog;barrier=threading.Barrier(2,timeout=5)
            def catalog(db):
                barrier.wait()
                return original(db)
            with patch.object(application,'catalog',catalog),concurrent.futures.ThreadPoolExecutor(2) as pool:
                futures=[pool.submit(c.call,'state') for c in (a,b)]
                self.assertEqual([x.result(timeout=8)['stage'] for x in futures],['ready','ready'])

    def test_favicon_routes(self):
        import urllib.request
        with Fixture() as f:
            for path in ('/favicon.ico','/static/favicon.ico'):
                with urllib.request.urlopen(f.url+path) as r:self.assertEqual(r.read(4),b'\0\0\1\0')
