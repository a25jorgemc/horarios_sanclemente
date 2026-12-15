import os,unittest
from unittest.mock import patch
from tests.support import Client,Fixture
from db import initialize,transaction
from demo_schedule import complete_demo_schedule
from scheduling import publication_complete
from security import Problem

class V38(unittest.TestCase):
    def test_validate_personal_names_on_create_and_edit(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            student=dict(name='Ana María',first_surname='Vidal',email='v38@centro.test',dni='00000001R',memberships=[dict(cohort=1,repeating=False)],enrollments=[])
            teacher=dict(name='Xoán-Luís',first_surname='Pérez',dni='00000002W',modules=[])
            for path,payload in [('students',student),('teachers',teacher)]:
                for invalid in ['123 <b>x</b>','Ana3','---','<script>','-Ana']:
                    response=admin.call(path,{**payload,'name':invalid},422)
                    self.assertIn('nombre válido',response['error'])
                result=admin.call(path,payload);key=result['id']
                admin.call(path,{**payload,'id':key,'name':'42'},422)
                admin.call(path,{**payload,'id':key,'name':"María-José O’Neil"})
            # Only the valid registration sends the credentials.
            self.assertEqual(len(f.smtp.messages),1)
    def test_existing_demo_repair_and_pdf(self):
        with Fixture() as f:
            with patch.dict(os.environ,{'DEMO_DATA':'1'}):
                initialize()
                with transaction() as d:
                    # Simulate the v37 demo database with no publication.
                    d.run('DELETE FROM published_plans');d.run('UPDATE plans SET published=0')
                    old={r['id'] for r in d.rows('SELECT id FROM lessons')}
                    self.assertTrue(complete_demo_schedule(d))
                    self.assertFalse(complete_demo_schedule(d))
                    self.assertTrue(old<={r['id'] for r in d.rows('SELECT id FROM lessons')})
                    for p in d.rows('SELECT * FROM plans'):
                        self.assertTrue(p['published'] and publication_complete(d,p))
            pupil=Client(f);data=pupil.login(True)['data']
            self.assertEqual(len([m for m in data['modules'] if m['selected']]),4)
            self.assertEqual(len(data['lessons']),8)
            self.assertFalse(any(l['conflict'] for l in data['lessons']))
            self.assertTrue(pupil.call('pdf').startswith(b'%PDF'))
    def test_edited_demo_is_not_overwritten(self):
        with Fixture() as f:
            with patch.dict(os.environ,{'DEMO_DATA':'1'}):
                initialize()
                with transaction() as d:
                    d.run('UPDATE lessons SET day=3 WHERE id=1')
                    before=d.rows('SELECT * FROM lessons ORDER BY id')
                with self.assertRaises(Problem):
                    with transaction() as d:complete_demo_schedule(d)
                with transaction(write=False) as d:self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),before)
    def test_fresh_demo_is_published(self):
        with Fixture() as f:
            with patch.dict(os.environ,{'DEMO_DATA':'1','SQLITE_PATH':f.temp.name+'/fresh.sqlite'}):
                if os.getenv('TEST_POSTGRES')=='1':self.skipTest('Fresh SQLite database test')
                initialize();initialize()
                with transaction(write=False) as d:
                    self.assertEqual(len(d.rows('SELECT * FROM published_plans')),2)
                    self.assertTrue(all(p['published'] and publication_complete(d,p) for p in d.rows('SELECT * FROM plans')))
