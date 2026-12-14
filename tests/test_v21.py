import unittest
from unittest.mock import patch
from db import initialize,transaction
from tests.support import Client,Fixture

class V21(unittest.TestCase):
    def test_demo_teacher_ids_and_optional_email(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            rows=admin.call('state')['data']['teachers']
            self.assertTrue(rows)
            self.assertEqual(len({t['dni'] for t in rows}),len(rows))
            for t in rows:
                self.assertEqual('TRWAGMYFPDXBNJZSQVHLCKE'[int(t['dni'][:8])%23],t['dni'][-1])
            values=dict(name='Laura',first_surname='Pérez',second_surname='',dni='00000001R',modules=[])
            tid=admin.call('teachers',values)['id']
            with transaction() as d:self.assertIsNone(d.one('SELECT email FROM teachers WHERE id=?',(tid,))['email'])
            admin.call('teachers',dict(values,dni=''),422)
            admin.call('teachers',dict(values,dni='00000001T'),422)
            admin.call('teachers',dict(values,name='Rosa'),422)
            with transaction() as d:
                d.run('UPDATE teachers SET dni=NULL WHERE name=?',('Ana Varela',))
                d.insert('teachers',{'name':'Personal importado de prueba'})
            with patch.dict('os.environ',{'DEMO_DATA':'1'}):initialize();initialize()
            with transaction() as d:
                self.assertIsNotNone(d.one('SELECT dni FROM teachers WHERE name=?',('Ana Varela',))['dni'])
                self.assertIsNone(d.one('SELECT dni FROM teachers WHERE name=?',('Personal importado de prueba',))['dni'])
                self.assertEqual(d.rows('PRAGMA foreign_key_check'),[])
    def test_break_minimum_and_removing_one(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:p=d.one('SELECT * FROM plans WHERE id=1')
            vals={k:p[k] for k in ('cohort','start','duration','pause','slots','after_slot')}
            admin.call('settings',dict(vals,pause2=4,after_slot2=5),422)
            admin.call('settings',dict(vals,pause=0,pause2=10,after_slot2=5))
            with transaction() as d:
                q=d.one('SELECT * FROM plans WHERE id=1');self.assertEqual((q['pause'],q['pause2']),(0,10))
