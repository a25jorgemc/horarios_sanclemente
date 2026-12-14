import unittest
from db import initialize, transaction
from tests.support import Client, Fixture


class MultipleRegistrations(unittest.TestCase):
    def test_multi_cycle_pending_and_same_module_preferences(self):
        with Fixture() as f:
            admin=Client(f);state=admin.login()['data'];student=next(r for r in state['students'] if r['id']==2)
            self.assertEqual({m['cohort'] for m in state['memberships'] if m['student']==2},{3,7})
            shared=next(m['id'] for m in state['modules'] if m['code']=='MP0485')
            memberships=[{'cohort':3,'repeating':True},{'cohort':7,'repeating':True}]
            chosen=[{'module':1,'cohort':3},{'module':4,'cohort':7},{'module':shared,'cohort':1},{'module':shared,'cohort':5}]
            payload={**student,'first_surname':student['first_surname'] or student['surname'],'memberships':memberships,'enrollments':chosen}
            admin.call('students',{**payload,'memberships':[{'cohort':3,'repeating':True},{'cohort':7,'repeating':False}]},422)
            admin.call('students',{**payload,'memberships':[{'cohort':3},{'cohort':4}]},422)
            admin.call('students',payload)
            pupil=Client(f);personal=pupil.login(True)['data']
            self.assertEqual({m['abbr'] for m in personal['profile']['memberships']},{'DAW','DAM'})
            shared_rows=[m for m in personal['modules'] if m['id']==shared]
            self.assertEqual({m['cohort'] for m in shared_rows},{1,5})
            self.assertTrue(all(m['pending'] for m in shared_rows))
            pupil.call('preferences',{'modules':[{'id':shared,'selected':False,'color':'#123456'}]},422)
            res=pupil.call('preferences',{'modules':[{'id':shared,'cohort':1,'selected':False,'color':'#123456'}]})['data']
            self.assertEqual(next(m for m in res['modules'] if m['id']==shared and m['cohort']==1)['selected'],0)
            self.assertEqual(next(m for m in res['modules'] if m['id']==shared and m['cohort']==5)['selected'],1)
            admin.call('students',{**payload,'memberships':[memberships[0]],'enrollments':[chosen[0],chosen[2]]})
            initialize()
            with transaction() as d:
                self.assertEqual(len(d.rows('SELECT * FROM student_cohorts WHERE student=2')),1)
                self.assertEqual(len(d.rows('SELECT * FROM enrollments WHERE student=2')),2)
                self.assertEqual(d.one('SELECT color FROM enrollments WHERE student=2 AND module=? AND cohort=1',(shared,))['color'],'#123456')

    def test_upgrade_v11_preserves_existing_data_and_secondary_cycle(self):
        with Fixture():
            # Reconstruct the V11 enrolments schema, preserving every row and preference.
            with transaction() as d:
                d.run('UPDATE enrollments SET selected=0,color=? WHERE student=2 AND module=4',('#123456',))
                d.run('CREATE TABLE enrollments_old(student INTEGER REFERENCES users ON DELETE CASCADE,module INTEGER REFERENCES modules ON DELETE CASCADE,cohort INTEGER NOT NULL REFERENCES cohorts,selected INTEGER NOT NULL DEFAULT 1,color TEXT,PRIMARY KEY(student,module))')
                d.run('INSERT INTO enrollments_old SELECT * FROM enrollments')
                d.run('DROP TABLE enrollments');d.run('ALTER TABLE enrollments_old RENAME TO enrollments')
                d.run('DROP TABLE student_cohorts');d.run('DELETE FROM migrations WHERE version=8')
                snapshot=d.rows('SELECT * FROM enrollments ORDER BY student,module,cohort')
                users=d.rows('SELECT * FROM users ORDER BY id');lessons=d.rows('SELECT * FROM lessons ORDER BY id')
            initialize();initialize()
            with transaction() as d:
                self.assertEqual(snapshot,d.rows('SELECT * FROM enrollments ORDER BY student,module,cohort'))
                self.assertEqual(users,d.rows('SELECT * FROM users ORDER BY id'))
                self.assertEqual(lessons,d.rows('SELECT * FROM lessons ORDER BY id'))
                self.assertEqual({m['cohort'] for m in d.rows('SELECT * FROM student_cohorts WHERE student=2')},{3,7})
