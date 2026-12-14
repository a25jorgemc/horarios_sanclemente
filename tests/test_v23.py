import sqlite3,unittest
from db import initialize,transaction
from tests.support import Client,Fixture

class V23(unittest.TestCase):
    def test_exclusive_assignment_and_release(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            mid=admin.call('modules',dict(name='Módulo único de prueba',code='TEST23',color='#112233',year=1,weekly=2,cycles=[1]))['id']
            v=dict(name='Nuria',first_surname='Vidal',dni='00000001R',modules=[mid])
            other=dict(name='Rosa',first_surname='Díaz',dni='00000002W',modules=[mid])
            tid=admin.call('teachers',v)['id']
            err=admin.call('teachers',other,422);self.assertIn('ya está asignado',err['error'])
            self.assertIn('ya está asignado',admin.call('teachers',{**v,'id':tid,'modules':[1]},422)['error'])
            with transaction() as d:
                self.assertEqual(d.one('SELECT teacher FROM modules WHERE id=?',(mid,))['teacher'],tid)
                self.assertEqual(d.rows('SELECT teacher FROM teacher_modules WHERE module=?',(mid,)),[{'teacher':tid}])
            admin.call('teachers',{**v,'id':tid,'modules':[]})
            second=admin.call('teachers',other)['id']
            with transaction() as d:
                self.assertEqual(d.one('SELECT teacher FROM modules WHERE id=?',(mid,))['teacher'],second)
                self.assertEqual(d.rows('SELECT teacher FROM teacher_modules WHERE module=?',(mid,)),[{'teacher':second}])
            with self.assertRaises(Exception) as e:
                with transaction() as d:d.run('INSERT INTO teacher_modules(teacher,module) VALUES (?,?)',(tid,mid))
            self.assertIn('unique',str(e.exception).lower())
    def test_legacy_module_endpoint_cannot_override_owner(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:m=d.one('SELECT * FROM modules WHERE id=1')
            admin.call('modules',{**m,'cycles':[1],'teacher':2},422)
            with transaction() as d:self.assertEqual(d.one('SELECT teacher FROM modules WHERE id=1')['teacher'],1)
    def downgrade(self,d):
        d.run('DROP INDEX one_teacher_per_module');d.run('DROP TABLE teacher_assignment_archive');d.run('DELETE FROM migrations WHERE version=10')
    def test_v22_duplicate_link_archived_without_changing_sessions(self):
        with Fixture():
            with transaction() as d:
                self.downgrade(d);d.run('INSERT INTO teacher_modules(teacher,module) VALUES (2,1)');before=d.rows('SELECT * FROM lessons ORDER BY id')
            initialize();initialize()
            with transaction() as d:
                self.assertEqual(d.rows('SELECT teacher FROM teacher_modules WHERE module=1'),[{'teacher':1}])
                self.assertEqual(d.rows('SELECT * FROM teacher_assignment_archive WHERE module=1'),[{'module':1,'previous_teacher':2,'retained_teacher':1}])
                self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),before)
    def test_v22_conflicting_session_owners_abort_atomically(self):
        with Fixture():
            with transaction() as d:
                self.downgrade(d);d.run('INSERT INTO teacher_modules(teacher,module) VALUES (2,1)');d.run('UPDATE lessons SET teacher=2 WHERE id=1');before=d.rows('SELECT * FROM lessons ORDER BY id')
            with self.assertRaisesRegex(ValueError,'varios profesores'):initialize()
            with transaction() as d:
                self.assertIsNone(d.one('SELECT version FROM migrations WHERE version=10'))
                self.assertEqual(len(d.rows('SELECT teacher FROM teacher_modules WHERE module=1')),2)
                self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),before)
