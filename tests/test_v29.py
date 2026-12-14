import json,unittest
from db import transaction,initialize
from scheduling import recess_intervals,interval,recess_records
from tests.support import Client,Fixture

class FlexibleRecess(unittest.TestCase):
    def test_many_recesses_and_global_move(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                p=d.one('SELECT * FROM plans WHERE id=1')
                d.run('DELETE FROM lessons')
            v={**p,'pause':20,'after_slot':1,'pause2':15,'after_slot2':3,'extra_recesses':[{'key':3,'pos':5,'duration':10,'days':{'2':25},'positions':{}},{'key':4,'pos':6,'duration':5,'days':{},'positions':{}}]}
            admin.call('settings',v)
            with transaction() as d:q=d.one('SELECT * FROM plans WHERE id=1')
            self.assertEqual(len(recess_records(q)),4)
            self.assertEqual(interval(q,5,0)[0],p['start']+p['duration']*5+45)
            self.assertEqual(interval(q,5,2)[0],p['start']+p['duration']*5+60)
            admin.call('editBreakDay',{'plan':1,'break':3,'day':1,'duration':7,'after_slot':4})
            admin.call('editBreakDay',{'plan':1,'break':3,'day':4,'delete':True})
            # All active days can move third recess to the common fourth boundary.
            target=p['start']+p['duration']*4+35
            admin.call('moveBreakAll',{'plan':1,'break':3,'time':target})
            initialize()
            with transaction() as d:q=d.one('SELECT * FROM plans WHERE id=1')
            b=next(b for b in recess_records(q) if b['key']==3)
            self.assertEqual(b['positions'],{'0':4,'1':4,'2':4,'3':4,'4':None})
            self.assertEqual(b['days'],{'1':7,'2':25})
            self.assertEqual([x for x in recess_intervals(q,2) if x[0]==target],[(target,target+25)])
            self.assertFalse(any(x[0]==target for x in recess_intervals(q,4)))
            admin.call('moveBreakAll',{'plan':1,'break':3,'time':target+1},422)
            with transaction() as d:self.assertEqual(d.one('SELECT * FROM plans WHERE id=1'),q)
    def test_invalid_extra_records(self):
        with Fixture() as f:
            a=Client(f);a.login()
            with transaction() as d:p=d.one('SELECT * FROM plans WHERE id=1')
            b={'key':3,'pos':1,'duration':10,'days':{},'positions':{}}
            for extra in ([{**b,'duration':61}],[{**b,'pos':p['after_slot']}],[b,b],[{**b,'positions':{'2':p['after_slot']}}]):
                a.call('settings',{**p,'extra_recesses':extra},422)
            with transaction() as d:self.assertEqual(d.one('SELECT * FROM plans WHERE id=1'),p)
