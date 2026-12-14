import re, unittest
from unittest.mock import patch
from tests.support import Client, Fixture
from db import transaction
from security import auth, issue, Problem
from scheduling import publication_rows, sessions, interval

class V39(unittest.TestCase):
    def test_successful_logins_do_not_consume_quota(self):
        with Fixture():
            with transaction() as d:
                _,s=issue(d,None,'guest')
                for _ in range(40):
                    _,s=auth(d,'login',{'email':'admin@centro.test','password':'AdminPrueba2026'},s,'192.0.2.1')
                    self.assertEqual(s['stage'],'ready')
                self.assertFalse(d.one('SELECT bucket FROM limits WHERE bucket=?',('login-failed-ip:192.0.2.1',)))

    def test_block_checked_before_password(self):
        with Fixture():
            with transaction() as d:
                _,s=issue(d,None,'guest')
                for _ in range(8):
                    with self.assertRaises(Problem) as ex:auth(d,'login',{'email':'admin@centro.test','password':'wrong'},s,'192.0.2.1')
                    self.assertEqual(ex.exception.status,401)
                with patch('security.matches') as verify:
                    with self.assertRaises(Problem) as ex:auth(d,'login',{'email':'admin@centro.test','password':'AdminPrueba2026'},s,'192.0.2.1')
                    self.assertEqual(ex.exception.status,429)
                    verify.assert_not_called()
                _,ready=auth(d,'login',{'email':'admin@centro.test','password':'AdminPrueba2026'},s,'192.0.2.2')
                self.assertEqual(ready['stage'],'ready')

    def test_recovery_keeps_activation_and_earlier_links(self):
        with Fixture() as f:
            admin=Client(f);admin.login();admin.call('resetStudent',{'id':2})
            token=lambda:re.search(r'\?reset=([^\s]+)',f.message())[1]
            links=[token()]; guest=Client(f);email='lucia@centro.test'
            for _ in range(3):
                guest.call('recover',{'email':email});links.append(token())
            guest.call('recover',{'email':email},429)
            with transaction() as d:
                _,s=issue(d,None,'guest');auth(d,'recover',{'email':email},s,'192.0.2.2')
            links.append(token())
            for link in links:guest.call('checkReset',{'token':link})
            guest.call('reset',{'token':links[1],'password':'Recuperada2026','confirm':'Recuperada2026'})
            for link in links:guest.call('checkReset',{'token':link},422)

    def test_transfer_keeps_sessions_and_publication(self):
        with Fixture() as f:
            admin=Client(f);admin.login();student=Client(f);student.login(True)
            before=student.call('state')['data']['lessons']
            with transaction(write=False) as d:
                owner=d.one('SELECT teacher FROM modules WHERE id=1')['teacher']
                draft=d.rows('SELECT id,plan,module,room,day,slot FROM lessons ORDER BY id')
                pub=d.rows('SELECT plan,lesson_id,module,room,day,slot FROM published_lessons ORDER BY plan,lesson_id')
            t=admin.call('teachers',{'name':'Nuevo','first_surname':'Docente','dni':'00000001R','modules':[]})['id']
            admin.call('transferTeacher',{'module':1,'from_teacher':owner,'teacher':t})
            with transaction(write=False) as d:
                self.assertEqual(draft,d.rows('SELECT id,plan,module,room,day,slot FROM lessons ORDER BY id'))
                self.assertEqual(pub,d.rows('SELECT plan,lesson_id,module,room,day,slot FROM published_lessons ORDER BY plan,lesson_id'))
                self.assertTrue(all(x['teacher']==t for x in publication_rows(d) if x['module']==1))
                self.assertEqual(d.one('SELECT teacher FROM teacher_modules WHERE module=1')['teacher'],t)
            self.assertEqual(len(before),len(student.call('state')['data']['lessons']))
            self.assertTrue(student.call('pdf').startswith(b'%PDF'))
            admin.call('transferTeacher',{'module':1,'from_teacher':owner,'teacher':t},422)

    def test_transfer_conflict_rolls_back(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            with transaction() as d:
                aa=next(l for l in sessions(d) if l['module']==1)
                bb=next(l for l in sessions(d) if l['plan']!=aa['plan'] and l['day']==aa['day'])
                owner=aa['teacher'];target=bb['teacher']
                if target==owner:
                    target=next(t['id'] for t in d.rows('SELECT id FROM teachers') if t['id']!=owner)
                    d.run('UPDATE lessons SET teacher=? WHERE id=?',(target,bb['id']))
                start,_=interval(aa,aa['slot'],aa['day']);oldstart,_=interval(bb,bb['slot'],bb['day'])
                d.run('UPDATE plans SET start=start+? WHERE id=?',(start-oldstart,bb['plan']))
                draft=d.rows('SELECT * FROM lessons ORDER BY id');pub=d.rows('SELECT * FROM published_lessons ORDER BY plan,lesson_id')
            admin.call('transferTeacher',{'module':1,'from_teacher':owner,'teacher':target},422)
            with transaction(write=False) as d:
                self.assertEqual(draft,d.rows('SELECT * FROM lessons ORDER BY id'))
                self.assertEqual(pub,d.rows('SELECT * FROM published_lessons ORDER BY plan,lesson_id'))
                self.assertEqual(d.one('SELECT teacher FROM modules WHERE id=1')['teacher'],owner)
