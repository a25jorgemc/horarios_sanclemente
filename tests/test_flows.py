import re
import unittest
from tests.support import Client,Fixture
from db import transaction,initialize

class Workflows(unittest.TestCase):
    def setUp(self):
        self.f=self.enterContext(Fixture())
        self.c=Client(self.f)
    def test_auth_permissions_and_pdf(self):
        c=self.c
        c.call('cycles',{},403)
        c.call('login',{},419,csrf='incorrecto')
        c.call('login',dict(email='xxx',password='incorrect'),401)
        self.assertEqual(c.call('login',dict(email='lucia@centro.test',password='AlumnoPrueba2026'))['stage'],'first')
        self.assertEqual(len(self.f.smtp.messages),0)
        c.call('resend',{},403)
        c.call('verify',{'code':'invalid'},403)
        c.call('preferences',{},403)
        r=c.call('first',dict(password='NuevaClave2026',confirm='NuevaClave2026'))
        self.assertTrue(any(l['conflict'] for l in r['data']['lessons']))
        c.call('students',{},403)
        c.call('preferences',dict(modules=[dict(id=4,selected=True,color='#007dc3')]),422)
        self.assertTrue(c.call('pdf').startswith(b'%PDF-'))
        c.call('preferences',dict(modules=[dict(id=4,selected=False,color='#123456')]))
        r=c.call('state')
        self.assertFalse(any(l['conflict'] for l in r['data']['lessons']))
        self.assertEqual(next(m for m in r['data']['modules'] if m['id']==4)['color'],'#123456')
        c.call('logout',{})
        c.call('preferences',{},403)
    def test_reset_expiry_and_replay(self):
        c=self.c;c.login()
        g=Client(self.f);g.call('recover',dict(email='admin@centro.test'))
        def token():return re.search(r'reset=([\w-]+)',self.f.message())[1]
        first=token()
        with transaction() as d:d.run('UPDATE resets SET expires=0')
        v=dict(token=first,password='CambioClave2026',confirm='CambioClave2026')
        g.call('reset',v,422)
        g.call('recover',dict(email='admin@centro.test'));v['token']=token()
        g.call('reset',v);g.call('reset',v,422)
        c.call('cycles',{},419)
    def test_direct_login_and_rate(self):
        c=self.c;self.assertEqual(c.call('login',dict(email='admin@centro.test',password='AdminPrueba2026'))['stage'],'ready')
        self.assertEqual(len(self.f.smtp.messages),0)
        c.call('logout',{})
        c.call('verify',dict(code='xxxxxx'),403)
        for _ in range(8):c.call('login',dict(email='none',password='invalid'),401)
        c.call('login',dict(email='none',password='invalid'),429)
    def test_catalog_activation_dependencies(self):
        c=self.c;c.login()
        v=dict(name='Prueba',category='Grado medio',code='TEST',color='#005580',modules=[],initial_group='A',initial_turn='Mañana')
        key=c.call('cycles',v)['id'];c.call('cycles',v,422)
        m=dict(name='Redes',code='TEST1',color='#777777',teacher=1,year=1,weekly=1,cycles=[key])
        mod=c.call('modules',m)['id'];c.call('cycles',dict(id=key,delete=True),422)
        d=c.call('state')['data'];g=next(g for g in d['cohorts'] if g['cycle']==key and g['year']==1)
        s=dict(name='Ana',surname='Vidal',email='ana@centro.test',dni='00000001R',cohort=g['id'],enrollments=[dict(module=mod,cohort=g['id'])])
        c.call('students',{**s,'dni':'00000001T'},422)
        user=c.call('students',s)['id'];self.assertIn('reset=',self.f.message())
        c.call('students',s,422);c.call('students',{**s,'id':user,'surname':'Pérez'})
        c.call('students',dict(id=user,delete=True));c.call('modules',dict(id=mod,delete=True));c.call('cycles',dict(id=key,delete=True))
        initialize()
        self.assertEqual(len(c.call('state')['data']['students']),1)
    def test_conflicts_suggestions_and_publication(self):
        c=self.c;c.login()
        v=dict(plan=1,module=1,room=1,day=0,slots=[0]);c.call('lesson',v,422)
        c.call('removeLesson',dict(plan=2,id=7))
        conflict=dict(plan=2,module=4,room=1,day=0,slots=[0]);c.call('lesson',conflict,422)
        v={**conflict,'room':4};self.assertIn('warning',c.call('lesson',v))
        self.assertTrue(c.call('suggest',v)['options'])
        c.call('publish',dict(plan=2),422)
        c.call('lesson',{**v,'accept':True})
        c.call('publish',dict(plan=2))
        self.assertEqual(c.call('moveBreak',dict(plan=2,after_slot=4,accept=True))['after_slot'],4)
        c.call('settings',dict(cohort=7,start=525,duration=50,pause=30,slots=6,after_slot=4,accept=True))
        self.assertFalse(c.call('state')['data']['plans'][1]['published'])
    def test_teacher_overlap_and_mail_failure_rollback(self):
        c=self.c;c.login()
        with transaction() as d:
            # Arrange an exclusive assignment so the conflict is a real time collision.
            d.run('UPDATE teacher_modules SET teacher=1 WHERE module=4')
            d.run('UPDATE modules SET teacher=1 WHERE id=4')
            d.run('UPDATE lessons SET teacher=1 WHERE module=4')
        r=c.call('lesson',dict(id=7,plan=2,module=4,teacher=1,room=4,day=0,slots=[0]),422)
        self.assertIn('profesor',r['error'])
        import os
        from unittest.mock import patch
        with patch.dict(os.environ,{'SMTP_PORT':'1'}):
            c.call('students',dict(name='Ana',surname='Test',email='ana@centro.test',dni='00000001R',cohort=3,enrollments=[]),503)
        self.assertEqual(len(c.call('state')['data']['students']),1)


    def test_group_assignment_and_two_surnames(self):
        admin=self.c
        state=admin.login()
        cycle=next(c for c in state['data']['cycles'] if c['abbr']=='DAW')
        group=dict(cycle=cycle['id'],year=2,name='C · Tarde')
        created=admin.call('addGroup',group)
        admin.call('addGroup',{**group,'name':'c · tarde'},422)
        student=dict(name='Ana',first_surname='De la Fuente',second_surname='Lago',
                     email='ana@centro.test',dni='00000001R',cohort=created['id'],
                     enrollments=[dict(module=1,cohort=created['id'])])
        first=next(m for m in state['data']['modules'] if m['code']=='MP0485')['id']
        admin.call('students',{**student,'enrollments':[dict(module=4,cohort=7)]},422)
        cohorts=admin.call('state')['data']['cohorts']
        home=next(g for g in cohorts if g['id']==created['id'])
        pending=next(g for g in cohorts if g['cycle']==home['cycle'] and g['year']==1 and g['group_id']==home['group_id'] and g['turn_id']==home['turn_id'] and g['modality']==home['modality'])
        student['enrollments'].append(dict(module=first,cohort=pending['id']))
        admin.call('students',student,422)
        student['repeating']=True
        result=admin.call('students',student)
        record=next(s for s in result['data']['students'] if s['id']==result['id'])
        self.assertEqual(record['surname'],'De la Fuente Lago')
        self.assertEqual(record['first_surname'],'De la Fuente')
        edited=admin.call('students',{**student,'id':record['id'],'second_surname':''})
        self.assertEqual(next(s for s in edited['data']['students'] if s['id']==record['id'])['surname'],'De la Fuente')
        self.assertEqual(sum(e['student']==record['id'] for e in edited['data']['enrollments']),2)
        pupil=Client(self.f)
        pupil.login(True)
        pupil.call('addGroup',group,403)

    def test_first_lesson_creates_only_after_valid_save(self):
        c=self.c
        c.login()
        g=c.call('addGroup',dict(cycle=1,year=2,name='C · Tarde'))['id']
        v=dict(cohort=g,module=1,day=3,room=2,slots=[0])
        suggested=c.call('suggest',v)
        self.assertTrue(suggested['options'])
        self.assertFalse(any(p['cohort']==g for p in suggested['data']['plans']))
        c.call('lesson',{**v,'slots':[10]},422)
        state=c.call('lesson',v)['data']
        plan=next(p for p in state['plans'] if p['cohort']==g)
        self.assertEqual(plan['start'],900)
        self.assertTrue(any(l['plan']==plan['id'] for l in state['lessons']))

if __name__=='__main__':unittest.main()
