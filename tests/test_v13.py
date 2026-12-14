import unittest
from db import initialize, transaction
from security import reset_link
from tests.support import Client, Fixture


class DeletionIntegrity(unittest.TestCase):
    def test_delete_student_account_and_all_private_records(self):
        with Fixture() as f:
            admin=Client(f);admin.login();pupil=Client(f);pupil.login(True)
            with transaction() as d:
                before={t:d.rows('SELECT * FROM '+t+' ORDER BY id') for t in ('modules','cycles','plans','lessons')}
                reset_link(d,d.one('SELECT * FROM users WHERE id=2'))
                d.run('INSERT INTO limits VALUES (?,1,?)',('recover-email:lucia@centro.test',9999999999))
            pupil.call('students',{'id':2,'delete':True},403)
            admin.call('students',{'id':1,'delete':True},422)
            admin.call('students',{'id':2,'delete':True})
            pupil.call('preferences',{'modules':[]},419)
            initialize()
            with transaction() as d:
                self.assertIsNone(d.one('SELECT * FROM users WHERE id=2'))
                for t,col in [('enrollments','student'),('student_cohorts','student'),('sessions','uid'),('resets','uid')]:
                    self.assertFalse(d.rows(f'SELECT * FROM {t} WHERE {col}=2'),t)
                self.assertFalse(d.rows('SELECT * FROM limits WHERE bucket IN (?,?)',('login:lucia@centro.test','recover-email:lucia@centro.test')))
                for t,rows in before.items():self.assertEqual(rows,d.rows('SELECT * FROM '+t+' ORDER BY id'))
            Client(f).call('login',{'email':'lucia@centro.test','password':'NuevaClave2026'},401)

    def test_delete_module_updates_all_cycles_and_published_timetable(self):
        with Fixture() as f:
            admin=Client(f);data=admin.login()['data'];pupil=Client(f);pupil.login(True)
            mid=1
            with transaction() as d:
                d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?)',(mid,2,2))
                original=d.rows('SELECT * FROM lessons WHERE module<>? ORDER BY id',(mid,))
                plans=d.rows('SELECT * FROM plans ORDER BY id')
                affected={l['plan'] for l in d.rows('SELECT plan FROM published_lessons WHERE module=?',(mid,))}
            result=admin.call('modules',{'id':mid,'delete':True})['data']
            self.assertFalse(any(m['id']==mid for m in result['modules']))
            self.assertFalse(any(l['module']==mid for l in result['links']+result['lessons']+result['enrollments']))
            personal=pupil.call('state')['data']
            self.assertFalse(any(m['id']==mid for m in personal['modules']))
            self.assertFalse(any(l['module']==mid for l in personal['lessons']))
            self.assertTrue(personal['lessons'])
            initialize()
            with transaction() as d:
                self.assertEqual(original,d.rows('SELECT * FROM lessons ORDER BY id'))
                self.assertEqual([{**p,'published':0} if p['id'] in affected else p for p in plans],d.rows('SELECT * FROM plans ORDER BY id'))
                self.assertEqual({q['plan'] for q in d.rows('SELECT plan FROM published_plans')},{p['id'] for p in plans if p['published'] and p['id'] not in affected})
                self.assertFalse(d.rows('SELECT * FROM modules WHERE id=?',(mid,)))

    def test_delete_cycle_preserves_shared_modules_and_dual_registration(self):
        with Fixture() as f:
            admin=Client(f);data=admin.login()['data'];pupil=Client(f);pupil.login(True)
            exclusive={l['module'] for l in data['links'] if l['cycle']==1 and not any(x['module']==l['module'] and x['cycle']!=1 for x in data['links'])}
            shared={l['module'] for l in data['links'] if l['cycle']==1}-exclusive
            self.assertTrue(exclusive and shared)
            single=admin.call('students',dict(name='Ana',surname='Vidal',email='ana@centro.test',dni='00000001R',memberships=[{'cohort':3}],enrollments=[{'module':1,'cohort':3}]))['id']
            admin.call('cycles',{'id':1,'delete':True},422)
            self.assertEqual(len(admin.call('state')['data']['cycles']),len(data['cycles']))
            result=admin.call('cycles',{'id':1,'delete':True,'confirmed':True})['data']
            self.assertFalse(any(c['id']==1 for c in result['cycles']))
            self.assertFalse(any(s['id']==single for s in result['students']))
            self.assertEqual(next(s for s in result['students'] if s['id']==2)['cohort'],7)
            self.assertTrue(shared <= {m['id'] for m in result['modules']})
            self.assertFalse(exclusive & {m['id'] for m in result['modules']})
            self.assertFalse(any(l['cycle']==1 for l in result['links']))
            self.assertEqual({m['abbr'] for m in pupil.call('state')['data']['profile']['memberships']},{'DAM'})
            self.assertTrue(pupil.call('state')['data']['lessons'])
            with transaction() as d:
                self.assertFalse(d.rows('SELECT * FROM resets WHERE uid=?',(single,)))
                self.assertFalse(d.rows('SELECT * FROM cohorts WHERE cycle=1'))
            # Removing the last remaining registration deletes the account too.
            admin.call('cycles',{'id':2,'delete':True,'confirmed':True})
            pupil.call('preferences',{'modules':[]},419)
            admin.call('cycles',{'id':3,'delete':True,'confirmed':True})
            initialize()
            with transaction() as d:
                for t in ('cycles','cohorts','modules','module_cycles','student_cohorts','enrollments','plans','lessons'):
                    self.assertFalse(d.rows('SELECT * FROM '+t),t)
                self.assertEqual([u['role'] for u in d.rows('SELECT * FROM users')],['admin'])
