import unittest
from db import transaction
from tests.support import Client, Fixture
from export import merged_events,lane_events

class ResourceAndSchedule(unittest.TestCase):
    def test_group_room_crud_restrict_used_and_preserve_published(self):
        with Fixture() as f:
            admin=Client(f);data=admin.login()['data'];pupil=Client(f);pupil.login(True)
            before={p['id']:p['published'] for p in data['plans']}
            group=admin.call('addGroup',{'cycle':1,'year':2,'name':'C · Tarde'})['id']
            admin.call('manageGroup',{'id':group,'name':'D · Tarde'})
            admin.call('manageGroup',{'id':group,'name':'A · Mañana'},422)
            admin.call('manageGroup',{'id':group,'delete':True})
            admin.call('manageGroup',{'id':3,'delete':True},422)
            pupil.call('manageGroup',{'id':3,'name':'Changed'},403)
            room=admin.call('addRoom',{'name':'Aula 9.1'})['room_id']
            admin.call('manageRoom',{'id':room,'name':'Aula 9.2'})
            admin.call('manageRoom',{'id':room,'name':'aula 2.3'},422)
            admin.call('manageRoom',{'id':room,'delete':True})
            state=admin.call('manageRoom',{'id':1,'delete':True})['data']
            self.assertFalse(any(l['room']==1 for l in state['lessons']))
            self.assertFalse(any(r['id']==1 for r in state['rooms']))
            pupil.call('manageRoom',{'id':1,'name':'Changed'},403)
            state=admin.call('state')['data']
            self.assertFalse(any(g['id']==group for g in state['cohorts']))
            self.assertFalse(any(r['id']==room for r in state['rooms']))
            self.assertFalse(next(p for p in state['plans'] if p['id']==1)['published'])
            self.assertEqual(before[2],next(p for p in state['plans'] if p['id']==2)['published'])

    def test_metadata_keeps_publication_and_structural_change_is_scoped(self):
        with Fixture() as f:
            admin=Client(f);data=admin.login()['data'];pupil=Client(f);pupil.login(True)
            before={p['id']:p['published'] for p in data['plans']}
            cycle=next(c for c in data['cycles'] if c['id']==1)
            links=[l for l in data['links'] if l['cycle']==1]
            admin.call('cycles',{**cycle,'description':'Descripción actualizada','modules':[l['module'] for l in links],'association_years':{str(l['module']):l['year'] for l in links}})
            m=next(m for m in data['modules'] if m['id']==1);links=[l for l in data['links'] if l['module']==1]
            vals={**m,'name':m['name']+' actualizado','cycles':[l['cycle'] for l in links],'association_years':{str(l['cycle']):l['year'] for l in links}}
            state=admin.call('modules',vals)['data']
            self.assertEqual(before,{p['id']:p['published'] for p in state['plans']})
            self.assertTrue(pupil.call('state')['data']['lessons'])
            admin.call('modules',{**vals,'weekly':1},422)
            state=admin.call('modules',{**vals,'weekly':3})['data']
            self.assertFalse(next(p for p in state['plans'] if p['id']==1)['published'])
            self.assertEqual(before[2],next(p for p in state['plans'] if p['id']==2)['published'])

    def test_weekly_limit_add_edit_and_multislot(self):
        with Fixture() as f:
            admin=Client(f);data=admin.login()['data']
            r=admin.call('lesson',dict(plan=1,module=1,room=1,day=4,slots=[0]),422)
            self.assertIn('sesiones semanales',r['error'])
            lesson=next(l for l in data['lessons'] if l['plan']==1 and l['module']==1)
            admin.call('lesson',dict(id=lesson['id'],plan=1,module=1,room=1,day=4,slots=[0,1]),422)
            admin.call('lesson',dict(id=lesson['id'],plan=1,module=1,room=lesson['room'],day=lesson['day'],slots=[lesson['slot']],accept=True))
            self.assertEqual(sum(l['module']==1 and l['plan']==1 for l in admin.call('state')['data']['lessons']),2)

    def test_pdf_lanes_and_merging(self):
        common=dict(day=0,year=2,cycle_abbr='DAW',name='Desarrollo web',code='MP0612',color='#007bc4')
        es=[dict(common,id=1,module=1,cohort=3,begin=525,end=575,room='Aula 2.3'),dict(common,id=2,module=1,cohort=3,begin=575,end=625,room='Aula 2.4'),dict(common,id=3,module=4,cohort=7,begin=525,end=575,room='Aula 1.2')]
        merged=lane_events(merged_events(es))
        self.assertEqual(len(merged),2);self.assertEqual({e['lane'] for e in merged},{0,1});self.assertTrue(all(e['conflict'] for e in merged))
        first=next(e for e in merged if e['module']==1);self.assertEqual(first['ids'],[1,2]);self.assertEqual(first['rooms'],['Aula 2.3','Aula 2.4'])
