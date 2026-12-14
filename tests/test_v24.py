import unittest
from tests.support import Client,Fixture
from db import transaction

class V24(unittest.TestCase):
    def test_initial_group_and_turn_are_required_atomically(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            v=dict(name='Nuevo ciclo',code='TEST24C',abbr='NVC',category='Grado medio',color='#112233',duration_years=2,modalities=['Presencial','A distancia'],modules=[])
            for invalid in ({},{'initial_group':'A'},{'initial_turn':'Noche'},{'initial_group':' ','initial_turn':'Noche'},{'initial_group':'A','initial_turn':' '},{'initial_group':'A · Noche','initial_turn':'Noche'}):
                admin.call('cycles',{**v,**invalid},422)
                with transaction() as d:self.assertIsNone(d.one('SELECT id FROM cycles WHERE code=?',(v['code'],)))
            cid=admin.call('cycles',{**v,'initial_group':'Grupo C','initial_turn':'Noche'})['id']
            with transaction() as d:
                self.assertEqual(d.rows('SELECT name FROM cycle_groups WHERE cycle=?',(cid,)),[{'name':'C'}])
                self.assertEqual(d.rows('SELECT name FROM cycle_turns WHERE cycle=?',(cid,)),[{'name':'Noche'}])
                rows=d.rows('SELECT year,modality FROM cohorts WHERE cycle=?',(cid,))
                self.assertEqual({(r['year'],r['modality']) for r in rows},{(y,m) for y in (1,2) for m in ('Presencial','A distancia')})
                self.assertEqual(d.rows('SELECT * FROM module_cycles WHERE cycle=?',(cid,)),[])
            admin.call('cycles',{**v,'id':cid,'description':'Editado sin duplicar la estructura'})
            with transaction() as d:
                self.assertEqual(len(d.rows('SELECT id FROM cycle_groups WHERE cycle=?',(cid,))),1)
                self.assertEqual(len(d.rows('SELECT id FROM cycle_turns WHERE cycle=?',(cid,))),1)
