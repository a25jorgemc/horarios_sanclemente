"""A blocked move reports its occupying timetable and preserves the whole block."""
import unittest
from db import transaction
from scheduling import conflict_group_label
from tests.support import Client, Fixture

class V41(unittest.TestCase):
    def test_move_reports_occupying_cycle_and_rolls_back(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                sample=d.one('SELECT * FROM lessons WHERE plan=1 ORDER BY id LIMIT 1')
                other=d.one('SELECT * FROM lessons WHERE plan<>1 ORDER BY id LIMIT 1')
                self.assertIsNotNone(other)
                d.run('DELETE FROM lessons')
                d.run('UPDATE plans SET pause=0,pause2=0,slots=6,start=525,duration=50')
                moving=d.insert('lessons',dict(plan=1,module=sample['module'],teacher=sample['teacher'],room=sample['room'],day=0,slot=0))
                d.insert('lessons',dict(plan=other['plan'],module=other['module'],teacher=other['teacher'],room=sample['room'],day=1,slot=0))
                label=conflict_group_label(d,d.one('SELECT cohort FROM plans WHERE id=?',(other['plan'],))['cohort'])
                before=d.rows('SELECT * FROM lessons ORDER BY id')
            result=admin.call('moveLessons',dict(plan=1,ids=[moving],day=1,slot=0))
            self.assertFalse(result['moved']);self.assertEqual(result['reason'],'El aula está ocupada por '+label+'.')
            with transaction() as d:self.assertEqual(d.rows('SELECT * FROM lessons ORDER BY id'),before)
            self.assertTrue(admin.call('moveLessons',dict(plan=1,ids=[moving],day=2,slot=0))['moved'])
