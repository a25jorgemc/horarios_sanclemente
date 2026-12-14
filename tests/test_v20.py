import unittest,re
from db import transaction,initialize
from scheduling import interval,recess_intervals
from tests.support import Client,Fixture

class V20(unittest.TestCase):
    def test_teachers_and_session_assignment(self):
        with Fixture() as f:
            a=Client(f);a.login()
            # v23: a module may have only one teacher. Use two new unassigned modules.
            ids=[a.call('modules',dict(name='Módulo libre '+str(i),code='FREE'+str(i),color='#112233',year=2,weekly=2,cycles=[2]))['id'] for i in range(2)]
            v=dict(name='Nuria',first_surname='Vidal',second_surname='',dni='00000001R',email='profesora@centro.test',modules=ids)
            t=a.call('teachers',v)['id']
            state=a.call('state')['data']
            self.assertEqual({x['module'] for x in state['teacher_modules'] if x['teacher']==t},set(ids))
            a.call('lesson',dict(plan=2,id=7,module=ids[1],teacher=999999,room=4,day=0,slots=[0]),422)
            a.call('lesson',dict(plan=2,id=7,module=ids[1],teacher=t,room=4,day=0,slots=[0],accept=True))
            with transaction() as d:
                self.assertEqual(d.one('SELECT teacher FROM lessons WHERE plan=2 AND day=0 AND slot=0')['teacher'],t)
            a.call('teachers',dict(v,id=t,modules=ids[:1]))
            with transaction() as d:
                self.assertIsNone(d.one('SELECT id FROM lessons WHERE teacher=? AND module=?',(t,ids[1])))
                self.assertIsNone(d.one('SELECT teacher FROM modules WHERE id=?',(ids[1],))['teacher'])
            a.call('teachers',dict(id=t,delete=True))
            with transaction() as d:self.assertIsNone(d.one('SELECT id FROM teachers WHERE id=?',(t,)))
    def test_structure_modality_and_reset(self):
        with Fixture() as f:
            a=Client(f);a.login()
            c=a.call('cycles',dict(name='Ciclo de prueba',code='TEST20',category='Grado medio',color='#112233',duration_years=2,modalities=['Presencial','A distancia'],modules=[],initial_group='C',initial_turn='Noche'))['id']
            state=a.call('state')['data']
            g=next(x['id'] for x in state['groups'] if x['cycle']==c)
            state=a.call('state')['data'];groups=[x for x in state['cohorts'] if x['cycle']==c]
            self.assertEqual(len(groups),4)
            self.assertEqual({x['modality'] for x in groups},{'Presencial','A distancia'})
            cohort=next(x['id'] for x in groups if x['modality']=='A distancia' and x['year']==1)
            m=a.call('modules',dict(name='Redes de prueba',code='TEST20M',color='#112233',year=1,weekly=1,cycles=[c]))['id']
            s=a.call('students',dict(name='Ana',first_surname='Vidal',email='nueva@centro.test',dni='00000001R',memberships=[dict(cohort=cohort,repeating=False)],enrollments=[dict(module=m,cohort=cohort)]))['id']
            self.assertIn('reset=',f.message());self.assertEqual(len(f.smtp.messages),1)
            a.call('cycleStructure',dict(cycle=c,kind='group',id=g,delete=True),422)
            a.call('cycleStructure',dict(cycle=c,kind='group',id=g,name='D'))
            self.assertTrue(any(x['id']==cohort and x['group_name']=='D' for x in a.call('state')['data']['cohorts']))
            a.call('resetStudent',dict(id=s));self.assertEqual(len(f.smtp.messages),2)
            self.assertIn('restablecido',f.message())
            token=re.search(r'reset=([^\s]+)',f.message())[1]
            pupil=Client(f);pupil.call('reset',dict(token=token,password='NuevaClave2026',confirm='NuevaClave2026'))
            self.assertEqual(pupil.call('login',dict(email='nueva@centro.test',password='NuevaClave2026'))['stage'],'ready')
            initialize();self.assertTrue(any(x['id']==cohort for x in a.call('state')['data']['cohorts']))
    def test_two_recesses(self):
        with Fixture() as f:
            a=Client(f);a.login()
            with transaction() as d: p=d.one('SELECT * FROM plans WHERE id=1')
            v={k:p[k] for k in ('cohort','start','duration','pause','slots','after_slot')};v.update(pause2=15,after_slot2=5)
            res=a.call('settings',v);q=next(x for x in res['data']['plans'] if x['id']==1)
            self.assertEqual(len(list(recess_intervals(q))),2)
            self.assertEqual(interval(q,5)[0]-interval(p,5)[0],15)
            a.call('settings',{**v,'after_slot2':v['after_slot']},422)
            a.call('moveBreak',dict(plan=1,after_slot=4,**{'break':2}))
            with transaction() as d:self.assertEqual(d.one('SELECT after_slot2 FROM plans WHERE id=1')['after_slot2'],4)
