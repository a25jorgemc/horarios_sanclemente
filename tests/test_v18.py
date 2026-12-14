import unittest
from tests.support import Fixture, Client
from db import transaction

class TimetableColors(unittest.TestCase):
    def test_admin_color_is_persistent_and_only_changes_module(self):
        with Fixture() as f:
            admin=Client(f);admin.login();student=Client(f);student.login(True)
            with transaction() as d:
                before=d.rows('SELECT * FROM plans ORDER BY id');lessons=d.rows('SELECT * FROM lessons ORDER BY id');links=d.rows('SELECT * FROM module_cycles ORDER BY module,cycle');d.run('UPDATE enrollments SET color=? WHERE student=2 AND module=1',('#AABBCC',))
            student.call('moduleColor',{'id':1,'color':'#123456'},status=403)
            admin.call('moduleColor',{'id':1,'color':'red'},status=422)
            admin.call('moduleColor',{'id':999999,'color':'#123456'},status=422)
            admin.call('moduleColor',{'id':1,'color':'#123456'})
            with transaction() as d:
                self.assertEqual(d.one('SELECT color FROM modules WHERE id=1')['color'],'#123456')
                self.assertEqual(d.rows('SELECT * FROM plans ORDER BY id'),before)
                self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),lessons)
                self.assertEqual(d.rows('SELECT * FROM module_cycles ORDER BY module,cycle'),links)
                self.assertEqual(d.one('SELECT color FROM enrollments WHERE student=2 AND module=1')['color'],'#AABBCC')
