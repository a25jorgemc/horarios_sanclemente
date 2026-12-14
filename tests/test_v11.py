import unittest
from tests.support import Client, Fixture
from db import transaction
from scheduling import store_publication

class StudentSchedule(unittest.TestCase):
    def test_empty_timeline_and_pending_conflicts(self):
        with Fixture() as f:
            with transaction() as d:
                plan=d.insert('plans',dict(cohort=1,start=525,duration=50,pause=30,slots=6,after_slot=3,published=1))
                # A complete, independently publishable first-year schedule.
                d.run('UPDATE modules SET teacher=3 WHERE id=8')
                d.run('UPDATE teacher_modules SET teacher=3 WHERE module=8')
                for slot in range(3):
                    d.insert('lessons',dict(plan=plan,module=8,room=2,teacher=3,day=0,slot=slot))
                    d.insert('lessons',dict(plan=plan,module=9,room=2,teacher=1,day=3,slot=slot))
                store_publication(d,d.one('SELECT * FROM plans WHERE id=?',(plan,)))
                d.run('INSERT INTO enrollments (student,module,cohort,selected) VALUES (?,?,?,?)',(2,8,1,1))
            student=Client(f);state=student.login(True)['data']
            self.assertTrue(any(m['overlaps'] for m in state['modules']))
            pending=next(m for m in state['modules'] if m['year']<state['profile']['year'])
            self.assertTrue(pending['rooms'])
            res=student.call('preferences',{'modules':[{'id':pending['id'],'selected':False,'color':pending['color']}]})['data']
            self.assertTrue(next(m for m in res['modules'] if m['id']==pending['id'])['overlaps'])
            res=student.call('preferences',{'modules':[{'id':m['id'],'selected':False,'color':m['color']} for m in res['modules']]})['data']
            self.assertFalse(res['lessons']);self.assertTrue(res['timeline']);self.assertTrue(any(t['recess'] for t in res['timeline']))
    def test_move_break_without_student_confirmation(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            result=admin.call('moveBreak',{'plan':2,'after_slot':4})
            self.assertEqual(result['after_slot'],4);self.assertNotIn('warning',result)
