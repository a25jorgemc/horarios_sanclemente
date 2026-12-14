import os
import unittest
from unittest.mock import patch
from tests.support import Fixture
from db import initialize, transaction

class DemoData(unittest.TestCase):
    def test_existing_database_upgrade_is_additive(self):
        with Fixture() as f:
            with transaction() as d:
                before=d.rows('SELECT * FROM users ORDER BY id')
                lessons=d.rows('SELECT * FROM lessons ORDER BY id')
                d.run('UPDATE cycles SET description=? WHERE abbr=?',('', 'DAW'))
            with patch.dict(os.environ, {'DEMO_DATA':'1'}):
                initialize();initialize()
            with transaction() as d:
                after=d.rows('SELECT * FROM users ORDER BY id')
                self.assertEqual(after[:len(before)],before)
                self.assertEqual(len(after),len(before)+24)
                self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),lessons)
                self.assertTrue(d.one('SELECT description FROM cycles WHERE abbr=?',('DAW',))['description'])
                for c in d.rows('SELECT id,duration_years FROM cycles'):
                    for year in range(1,c['duration_years']+1):
                        self.assertGreaterEqual(d.one('SELECT COUNT(*) AS n FROM modules m JOIN module_cycles mc ON mc.module=m.id WHERE mc.cycle=? AND mc.year=?',(c['id'],year))['n'],6)
                self.assertFalse(d.one('SELECT 1 FROM enrollments e JOIN cohorts g ON e.cohort=g.id JOIN modules m ON m.id=e.module WHERE NOT EXISTS (SELECT 1 FROM module_cycles mc WHERE mc.module=m.id AND mc.cycle=g.cycle)'))
                self.assertFalse(f.smtp.messages)
                self.assertEqual(len(d.rows('SELECT id FROM cycles')),6)
                self.assertEqual({r['category'] for r in d.rows('SELECT category FROM cycles')},{'Grado básico','Grado medio','Grado superior','Curso de especialización'})
                self.assertEqual(d.one('SELECT COUNT(*) AS n FROM cohorts WHERE cycle=(SELECT id FROM cycles WHERE abbr=?) AND year=2',('CIB',))['n'],0)
