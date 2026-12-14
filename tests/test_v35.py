"""Published snapshots, pending changes and invalidated dependencies."""
import unittest
from db import transaction,initialize
from tests.support import Client,Fixture

class PublicationSnapshots(unittest.TestCase):
    def test_pending_changes_keep_published_student_view_until_republication(self):
        with Fixture() as f:
            admin=Client(f); data=admin.login()['data']; student=Client(f); student.login(True)
            before=student.call('state')['data']['lessons']; plan=next(p for p in data['plans'] if p['id']==1)
            self.assertTrue(plan['published'] and plan['has_publication'])
            lesson=next(l for l in data['lessons'] if l['plan']==plan['id'] and l['module']==1)
            result=admin.call('removeLesson',dict(plan=plan['id'],id=lesson['id']))['data']
            status=next(p for p in result['plans'] if p['id']==plan['id'])
            self.assertFalse(status['published']);self.assertTrue(status['has_publication'])
            self.assertEqual(student.call('state')['data']['lessons'],before)
            self.assertTrue(student.call('pdf').startswith(b'%PDF'))
            admin.call('publish',{'plan':plan['id']},422)
            admin.call('lesson',dict(plan=plan['id'],module=lesson['module'],room=lesson['room'],teacher=lesson['teacher'] or 1,day=3,slots=[0],accept=True))
            self.assertEqual(student.call('state')['data']['lessons'],before)
            result=admin.call('publish',{'plan':plan['id']})['data'];status=next(p for p in result['plans'] if p['id']==plan['id'])
            self.assertTrue(status['published'] and status['has_publication'])
            after=student.call('state')['data']['lessons'];self.assertNotEqual(before,after)
            self.assertEqual(len(before),len(after));self.assertTrue(any(l['day']==3 and l['module']==1 for l in after))
            initialize();self.assertEqual(student.call('state')['data']['lessons'],after)
            result=admin.call('manageRoom',dict(id=lesson['room'],delete=True))['data'];status=next(p for p in result['plans'] if p['id']==plan['id'])
            self.assertFalse(status['published']);self.assertFalse(status['has_publication'])
            with transaction(write=False) as d:
                self.assertFalse(d.one('SELECT 1 FROM published_plans WHERE plan=?',(plan['id'],)))
                self.assertTrue(d.one('SELECT 1 FROM published_plans WHERE plan=2'))

    def test_new_requirement_preserves_last_publication(self):
        with Fixture() as f:
            admin=Client(f);data=admin.login()['data'];student=Client(f);student.login(True)
            before=student.call('state')['data']['lessons']
            m=next(x for x in data['modules'] if x['id']==1);links=[x for x in data['links'] if x['module']==1]
            result=admin.call('modules',{**m,'weekly':m['weekly']+1,'cycles':[l['cycle'] for l in links],'association_years':{str(l['cycle']):l['year'] for l in links}})['data']
            plan=next(p for p in result['plans'] if p['id']==1)
            self.assertFalse(plan['published']);self.assertTrue(plan['has_publication'])
            self.assertEqual(student.call('state')['data']['lessons'],before)
