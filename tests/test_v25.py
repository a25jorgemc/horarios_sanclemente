import json,unittest
from db import transaction,initialize
from scheduling import interval,personal,recess_intervals,conflicts
from tests.support import Client,Fixture

class V25(unittest.TestCase):
    def test_daily_duration_inheritance_persistence_and_student_times(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:p=d.one('SELECT * FROM plans WHERE id=1')
            v={**p,'pause':15,'pause_days':{'1':20,'4':10},'pause2':10,'after_slot2':5,'pause2_days':{'2':25}}
            result=admin.call('settings',v);q=next(x for x in result['data']['plans'] if x['id']==p['id'])
            self.assertEqual(json.loads(q['pause_days']),{'1':20,'4':10})
            self.assertEqual(interval(q,3,1)[0]-interval(q,3,0)[0],5)
            self.assertEqual(interval(q,5,2)[0]-interval(q,5,0)[0],15)
            self.assertEqual(interval(q,3,4)[0]-interval(q,3,0)[0],-5)
            for invalid in ({'0':4},{'5':15},{'0':61},{'0':True},{'0':'15'},[]):
                admin.call('settings',{**v,'pause_days':invalid},422)
            with transaction() as d:self.assertEqual(d.one('SELECT * FROM plans WHERE id=1'),{k:v for k,v in q.items() if k!='has_publication'})
            res=admin.call('settings',{**q,'pause':25});new=next(x for x in res['data']['plans'] if x['id']==1)
            self.assertEqual(interval(new,3,1),interval(q,3,1));self.assertEqual(interval(new,3,0)[0]-interval(q,3,0)[0],10)
            initialize()
            with transaction() as d:
                self.assertEqual(d.one('SELECT * FROM plans WHERE id=1'),{k:v for k,v in new.items() if k!='has_publication'})
            admin.call('publish',{'plan':1})
            with transaction() as d:
                uid=d.one("SELECT id FROM users WHERE role='student' AND cohort=?",(new['cohort'],))['id']
                out=personal(d,uid)
                for event in out['lessons']:
                    lesson=d.one('SELECT * FROM lessons WHERE id=?',(event['id'],))
                    if lesson['plan']==1:self.assertEqual((event['begin'],event['end']),interval(new,lesson['slot'],lesson['day']))
                self.assertTrue(any(0<len(t['recess_days'])<5 for t in out['timeline']))
            admin.call('settings',{**new,'pause_days':{},'pause2_days':{}})
            with transaction() as d:self.assertEqual(json.loads(d.one('SELECT pause_days FROM plans WHERE id=1')['pause_days']),{})
    def test_unlink_teacher_and_delete_room_preserve_unrelated_lessons(self):
        with Fixture() as f:
            a=Client(f);a.login()
            with transaction() as d:
                teacher=d.one('SELECT * FROM teachers WHERE id=1');assigned=[r['module'] for r in d.rows('SELECT module FROM teacher_modules WHERE teacher=1')]
                mid=assigned[0];before=d.rows('SELECT * FROM lessons ORDER BY id');users=d.rows('SELECT id FROM users ORDER BY id')
            a.call('teachers',dict(id=1,name=teacher['given_name'],first_surname=teacher['first_surname'],second_surname=teacher['second_surname'],dni=teacher['dni'],modules=[m for m in assigned if m!=mid]))
            with transaction() as d:
                after=d.rows('SELECT * FROM lessons ORDER BY id');self.assertEqual(after,[l for l in before if not(l['module']==mid and l['teacher']==1)])
                self.assertIsNone(d.one('SELECT teacher FROM modules WHERE id=?',(mid,))['teacher'])
                room=after[0]['room']
            a.call('manageRoom',dict(id=room,delete=True))
            with transaction() as d:
                self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),[l for l in after if l['room']!=room]);self.assertEqual(d.rows('SELECT id FROM users ORDER BY id'),users)
                self.assertFalse(d.rows('PRAGMA foreign_key_check'))
    def test_daily_override_end_of_day_and_conflicts(self):
        with Fixture() as f:
            a=Client(f);a.login()
            with transaction() as d:p=d.one('SELECT * FROM plans WHERE id=1')
            # General fits before midnight but the Tuesday override does not.
            a.call('settings',{**p,'start':1100,'duration':50,'slots':6,'pause':10,'pause_days':{'1':60}},422)
            with transaction() as d:self.assertEqual(d.one('SELECT * FROM plans WHERE id=1'),p)
            # The existing room is occupied at 08:45; check a day-specific interval directly.
            with transaction() as d:
                l=d.one('SELECT * FROM lessons WHERE plan=1 ORDER BY day,slot LIMIT 1');day=l['day']
                plan={**p,'cohort':7,'start':p['start']-20,'pause':5,'after_slot':0,'pause_days':{str(day):20},'pause2':0}
                err,_=conflicts(d,plan,l['module'],day,l['room'],[0],teacher=999999)
                self.assertEqual(err,'El aula está ocupada.')
