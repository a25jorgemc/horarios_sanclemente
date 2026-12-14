import unittest
from db import transaction
from tests.support import Client, Fixture

class TimingChanges(unittest.TestCase):
    def test_timing_without_student_confirmation(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                before=d.rows('SELECT * FROM lessons ORDER BY id')
                plan=d.one('SELECT * FROM plans WHERE id=2')
            v={k:plan[k] for k in ('cohort','start','duration','pause','slots','after_slot')}
            # Lucía is enrolled in DAW and DAM, both of which have lessons on Monday.
            for k,value in [('start',530),('duration',55),('pause',35),('after_slot',4)]:
                v[k]=value
                res=admin.call('settings',v)
                self.assertNotIn('warning',res)
                updated=next(p for p in res['data']['plans'] if p['id']==2)
                self.assertEqual(updated[k],value)
            with transaction() as d:self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),before)
            admin.call('publish',{'plan':2})
            student=Client(f);state=student.login(True)['data']
            self.assertTrue(any(l['conflict'] for l in state['lessons']))
            # Lesson editing still asks for confirmation on a student overlap.
            result=admin.call('lesson',dict(plan=2,id=7,module=4,room=4,day=0,slots=[0]))
            self.assertIn('warning',result)

    def test_hard_conflicts_and_invalid_timing_still_rejected(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                # Move DAM away from DAW, then give it the same classroom.
                d.run('UPDATE plans SET start=900 WHERE id=2')
                d.run('UPDATE lessons SET room=1 WHERE plan=2')
                before=d.one('SELECT * FROM plans WHERE id=2')
            v={k:before[k] for k in ('cohort','start','duration','pause','slots','after_slot')}
            admin.call('settings',{**v,'start':525},422)
            admin.call('settings',{**v,'start':1430},422)
            admin.call('settings',{**v,'slots':1,'after_slot':1},422)
            with transaction() as d:
                self.assertEqual(d.one('SELECT * FROM plans WHERE id=2'),before)
