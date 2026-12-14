import unittest
from unittest.mock import patch
from tests.support import Client, Fixture
from db import initialize, transaction

class RoomsAndLabels(unittest.TestCase):
    def test_room_creation_permissions_and_unique_name(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            result=admin.call('addRoom',{'name':'  Aula   3.1  '})
            self.assertTrue(any(r['id']==result['room_id'] and r['name']=='Aula 3.1' for r in result['data']['rooms']))
            admin.call('addRoom',{'name':'aula 3.1'},status=422)
            admin.call('addRoom',{'name':' '},status=422)
            student=Client(f);student.login(True);student.call('addRoom',{'name':'Aula 4.1'},status=403)
    def test_seed_label_upgrade_preserves_relationships(self):
        with Fixture() as f:
            with patch.dict('os.environ',{'DEMO_DATA':'1'}):initialize()
            with transaction() as d:
                self.assertEqual(d.one('SELECT code FROM cycles WHERE abbr=?',('CIB',))['code'],'E3IFC005000')
                self.assertEqual(d.one('SELECT code FROM modules WHERE name=?',('Hacking ético',))['code'],'MP5025')
                self.assertFalse(d.one("SELECT id FROM modules WHERE code LIKE ?", ("DEMO-%",)))
                self.assertFalse(d.one("SELECT id FROM users WHERE email LIKE ?", ("%.demo%@centro.test",)))
                d.run('UPDATE cycles SET code=? WHERE abbr=?',('DEMO-CIB','CIB'))
                d.run('UPDATE modules SET code=? WHERE code=?',('DEMO-CIB-105','MP5025'))
                d.run('DELETE FROM migrations WHERE version=5004')
                before={t:d.rows('SELECT * FROM '+t+' ORDER BY 1') for t in ('lessons','enrollments','module_cycles','cohorts')}
            initialize();initialize()
            with transaction() as d:
                self.assertEqual(d.one('SELECT code FROM cycles WHERE abbr=?',('CIB',))['code'],'E3IFC005000')
                self.assertEqual(d.one('SELECT code FROM modules WHERE name=?',('Hacking ético',))['code'],'MP5025')
                for t,rows in before.items(): self.assertEqual(d.rows('SELECT * FROM '+t+' ORDER BY 1'),rows)
