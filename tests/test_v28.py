import json,unittest
from db import transaction,initialize
from scheduling import interval,recess_intervals
from tests.support import Client,Fixture

class DailyRecess(unittest.TestCase):
    def test_move_edit_remove_and_restore_only_one_day(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                p=d.one('SELECT * FROM plans WHERE id=1')
                d.run('DELETE FROM lessons WHERE plan=1')
            original=[list(recess_intervals(p,i)) for i in range(5)]
            moved=admin.call('moveBreak',{'plan':1,'break':1,'day':1,'after_slot':2})
            self.assertEqual(moved['after_slot'],2)
            with transaction() as d:q=d.one('SELECT * FROM plans WHERE id=1')
            self.assertEqual(json.loads(q['pause_positions']),{'1':2})
            self.assertNotEqual(list(recess_intervals(q,1)),original[1])
            for i in (0,2,3,4):self.assertEqual(list(recess_intervals(q,i)),original[i])
            admin.call('editBreakDay',{'plan':1,'break':1,'day':1,'after_slot':2,'duration':5})
            with transaction() as d:r=d.one('SELECT * FROM plans WHERE id=1')
            self.assertEqual(list(recess_intervals(r,1))[0][1]-list(recess_intervals(r,1))[0][0],5)
            admin.call('editBreakDay',{'plan':1,'break':1,'day':1,'delete':True})
            initialize()
            with transaction() as d:r=d.one('SELECT * FROM plans WHERE id=1')
            self.assertEqual(list(recess_intervals(r,1)),[])
            self.assertEqual(interval(r,3,1)[0],r['start']+3*r['duration'])
            self.assertEqual(list(recess_intervals(r,0)),original[0])
            admin.call('settings',{**r,'pause_positions':{'1':2}})
            with transaction() as d:
                r=d.one('SELECT * FROM plans WHERE id=1')
                self.assertEqual(list(recess_intervals(r,1))[0][0],r['start']+2*r['duration'])
                self.assertFalse(d.rows('PRAGMA foreign_key_check'))
    def test_invalid_and_overlapping_daily_positions(self):
        with Fixture() as f:
            a=Client(f);a.login()
            with transaction() as d:p=d.one('SELECT * FROM plans WHERE id=1')
            for bad in ({'1':99},{'5':2},{'1':True},{'1':'2'},[]):a.call('settings',{**p,'pause_positions':bad},422)
            a.call('settings',{**p,'pause2':10,'after_slot2':5,'pause2_positions':{'2':p['after_slot']}},422)
            a.call('editBreakDay',{'plan':1,'break':1,'day':1,'after_slot':2,'duration':61},422)
            with transaction() as d:self.assertEqual(d.one('SELECT * FROM plans WHERE id=1'),p)
