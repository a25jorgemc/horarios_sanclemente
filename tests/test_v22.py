import unittest
from db import transaction
from academic import set_modalities
from scheduling import personal
from tests.support import Client, Fixture


class V22(unittest.TestCase):
    def test_recess_minimum_maximum_and_atomic_validation(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                plan=d.one('SELECT * FROM plans WHERE id=1')
            v={k:plan[k] for k in ('cohort','start','duration','pause','slots','after_slot')}
            # The maximum is 60 for each independent recess; zero removes it.
            for key,other in [('pause','pause2'),('pause2','pause')]:
                for invalid in (1,4,61,120):
                    admin.call('settings',{**v,'pause':0,'pause2':0,'after_slot2':5,key:invalid},422)
                for valid in (5,60,0):
                    res=admin.call('settings',{**v,'pause':0,'pause2':0,'after_slot2':5,key:valid})
                    p=next(x for x in res['data']['plans'] if x['id']==1)
                    self.assertEqual(p[key],valid)
                    self.assertEqual(p[other],0)

    def test_modalities_share_schedule_and_pupil_events(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                old=d.one('SELECT * FROM plans WHERE id=1')
                home=d.one('SELECT * FROM cohorts WHERE id=?',(old['cohort'],))
                set_modalities(d,home['cycle'],['Presencial','A distancia'])
                remote=d.one('SELECT * FROM cohorts WHERE cycle=? AND year=? AND group_id=? AND turn_id=? AND modality=?',
                    (home['cycle'],home['year'],home['group_id'],home['turn_id'],'A distancia'))
                student=d.one("SELECT id FROM users WHERE role='student'")['id']
                before=personal(d,student)
                self.assertTrue(any(l['cohort']==home['id'] for l in before['lessons']))
                # Move only this pupil's existing enrolments to the distance cohort.
                d.run('UPDATE users SET cohort=? WHERE id=?',(remote['id'],student))
                d.run('UPDATE student_cohorts SET cohort=? WHERE student=? AND cohort=?',(remote['id'],student,home['id']))
                d.run('UPDATE enrollments SET cohort=? WHERE student=? AND cohort=?',(remote['id'],student,home['id']))
                after=personal(d,student)
                self.assertEqual({l['id'] for l in before['lessons']},{l['id'] for l in after['lessons']})
                self.assertEqual(before['timeline'],after['timeline'])
                self.assertTrue(any(l['cohort']==remote['id'] for l in after['lessons']))
                self.assertEqual(after['profile']['cohort'],remote['id'])
            state=admin.call('state')['data']
            for gid in (home['id'],remote['id']):
                mapping=next(g for g in state['schedule_groups'] if g['cohort']==gid)
                self.assertEqual(mapping['canonical'],home['id'])
                self.assertEqual(mapping['plans'],[old['id']])
            v={k:old[k] for k in ('start','duration','pause','slots','after_slot')}
            # Saving settings from the distance cohort edits the existing plan, not a second plan.
            res=admin.call('settings',{**v,'cohort':remote['id']})
            self.assertEqual(len([p for p in res['data']['plans'] if p['cohort'] in (home['id'],remote['id'])]),1)
            # The old cohort-based creation API also cannot create a duplicate.
            admin.call('lesson',dict(cohort=remote['id'],module=1,room=1,day=0,slots=[0]),422)

    def test_existing_distinct_plans_are_not_deleted_or_overwritten(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                old=d.one('SELECT * FROM plans WHERE id=1')
                g=d.one('SELECT * FROM cohorts WHERE id=?',(old['cohort'],))
                set_modalities(d,g['cycle'],['Presencial','A distancia'])
                remote=d.one('SELECT id FROM cohorts WHERE cycle=? AND year=? AND group_id=? AND turn_id=? AND modality=?',
                    (g['cycle'],g['year'],g['group_id'],g['turn_id'],'A distancia'))['id']
                duplicate=d.insert('plans',{**{k:old[k] for k in ('start','duration','pause','slots','after_slot')},'cohort':remote,'published':0})
            state=admin.call('state')['data']
            mapping=next(g for g in state['schedule_groups'] if g['cohort']==remote)
            self.assertEqual(set(mapping['plans']),{old['id'],duplicate})
            v={k:old[k] for k in ('start','duration','pause','slots','after_slot')}
            admin.call('settings',{**v,'cohort':remote},422)
            with transaction() as d:
                self.assertEqual(d.one('SELECT * FROM plans WHERE id=?',(old['id'],)),old)
                self.assertIsNotNone(d.one('SELECT * FROM plans WHERE id=?',(duplicate,)))
                self.assertTrue(d.rows('SELECT id FROM lessons WHERE plan=?',(old['id'],)))
