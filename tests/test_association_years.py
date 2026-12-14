import unittest
from tests.support import Client, Fixture
from db import transaction
from scheduling import available

class AssociationYears(unittest.TestCase):
    def test_year_per_cycle_and_dependent_enrollments(self):
        with Fixture() as f:
            c=Client(f); c.login()
            module=dict(name='Proyecto compartido',code='TEST-YEAR',color='#007bc4',teacher=1,year=1,weekly=2,cycles=[1,2],association_years={'1':1,'2':2})
            mid=c.call('modules',module)['id']
            with transaction() as d:
                self.assertEqual(d.rows('SELECT cycle,year FROM module_cycles WHERE module=? ORDER BY cycle',(mid,)),[{'cycle':1,'year':1},{'cycle':2,'year':2}])
                for cid,year in ((1,1),(2,2)):
                    for group in d.rows('SELECT id,year FROM cohorts WHERE cycle=?',(cid,)):
                        self.assertEqual(any(m['id']==mid for m in available(d,{'cohort':group['id']})),group['year']==year)
                cycle=d.one('SELECT * FROM cycles WHERE id=1')
                linked=[x['module'] for x in d.rows('SELECT module FROM module_cycles WHERE cycle=1')]
            c.call('cycles',{**cycle,'modules':linked,'association_years':{str(mid):2}})
            with transaction() as d:
                self.assertEqual(d.one('SELECT year FROM module_cycles WHERE module=? AND cycle=1',(mid,))['year'],2)
                self.assertEqual(d.one('SELECT year FROM module_cycles WHERE module=? AND cycle=2',(mid,))['year'],2)
            # Moving module 1 removes incompatible enrolments and sessions, not users.
            with transaction() as d:users=d.rows('SELECT id FROM users ORDER BY id')
            c.call('cycles',{**cycle,'modules':linked,'association_years':{'1':1}})
            with transaction() as d:
                self.assertEqual(d.one('SELECT year FROM module_cycles WHERE module=1 AND cycle=1')['year'],1)
                self.assertFalse(d.one('SELECT e.student FROM enrollments e JOIN cohorts g ON g.id=e.cohort WHERE g.cycle=1 AND g.year=2 AND e.module=1'))
                self.assertFalse(d.one('SELECT l.id FROM lessons l JOIN plans p ON p.id=l.plan JOIN cohorts g ON g.id=p.cohort WHERE g.cycle=1 AND g.year=2 AND l.module=1'))
                self.assertEqual(d.rows('SELECT id FROM users ORDER BY id'),users)
            short=c.call('cycles',dict(name='Curso corto',code='SHORT',color='#007bc4',category='Curso de especialización',duration_years=1,description='Prueba',modules=[],initial_group='A',initial_turn='Mañana'))['id']
            c.call('modules',{**module,'id':mid,'cycles':[short],'association_years':{str(short):2}},422)
            with transaction() as d:
                self.assertFalse(d.one('SELECT id FROM cohorts WHERE cycle=? AND year=2',(short,)))
