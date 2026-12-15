import re, unittest
from db import transaction
from tests.support import Client, Fixture

class V31(unittest.TestCase):
    def test_credentials_mail_and_reset(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            payload=dict(name='Ana',first_surname='Vidal',email='v31@centro.test',dni='00000001R',memberships=[dict(cohort=1,repeating=False)],enrollments=[],notify=True)
            result=admin.call('students',payload);sid=result['id']
            temp=re.search(r'Contraseña temporal: (\S+)',f.message())[1]
            self.assertIn('Usuario: v31@centro.test',f.message());self.assertIn(f.url,f.message())
            self.assertNotIn(temp,str(result));self.assertNotIn(temp,str(admin.call('state')))
            pupil=Client(f);self.assertEqual(pupil.call('login',dict(email=payload['email'],password=temp))['stage'],'first')
            pupil.call('first',dict(password='NuevaClave2026',confirm='NuevaClave2026'))
            admin.call('resetStudent',dict(id=sid));new=re.search(r'Contraseña temporal: (\S+)',f.message())[1]
            self.assertNotEqual(temp,new)
            self.assertEqual(pupil.call('state',status=200)['stage'],'guest')
            self.assertEqual(Client(f).call('login',dict(email=payload['email'],password=new))['stage'],'first')
            # The old opt-out is ignored: a new account is always notified.
            self.assertTrue(admin.call('students',{**payload,'email':'silent@centro.test','dni':'00000002W','notify':False})['notified'])
            self.assertEqual(len(f.smtp.messages),3)
    def test_move_atomic_block(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                sample=d.one('SELECT * FROM lessons WHERE plan=1 ORDER BY id LIMIT 1')
                d.run('DELETE FROM lessons')
                d.run('UPDATE plans SET pause=0,pause2=0,slots=6 WHERE id=1')
                ids=[d.insert('lessons',dict(plan=1,module=sample['module'],teacher=sample['teacher'],room=sample['room'],day=0,slot=i)) for i in range(4)]
            def snapshot():
                with transaction() as d:return d.rows('SELECT * FROM lessons ORDER BY id')
            old=snapshot()
            self.assertFalse(admin.call('moveLessons',dict(plan=1,ids=ids,day=1,slot=3))['moved']);self.assertEqual(snapshot(),old)
            self.assertTrue(admin.call('moveLessons',dict(plan=1,ids=ids,day=1,slot=2))['moved'])
            self.assertEqual([(x['id'],x['day'],x['slot']) for x in snapshot()],[(i,1,k+2) for k,i in enumerate(ids)])
            self.assertTrue(admin.call('moveLessons',dict(plan=1,ids=ids,day=1,slot=1))['moved'])
            self.assertEqual([x['slot'] for x in snapshot()],[1,2,3,4])
