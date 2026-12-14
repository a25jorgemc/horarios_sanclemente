"""Password policy: length, uppercase and number, on both first access and password reset."""
import re
import unittest
from tests.support import Client, Fixture
from security import Problem, strong

class PasswordPolicy(unittest.TestCase):
    def test_length_boundaries(self):
        for value in ('Abcdefg1','A1234567','Áéíóúña1','A1'+'a'*126):
            strong(value)
        for value in ('','Abcde12','abcdefgh','12345678','ABCDEFGH','abcdefg1','A1'+'a'*127,None,12345678):
            with self.assertRaises(Problem):strong(value)

    def test_first_access_and_reset(self):
        with Fixture() as f:
            student=Client(f)
            student.call('login',{'email':'lucia@centro.test','password':'AlumnoPrueba2026'})
            student.call('first',{'password':'abcdefg','confirm':'abcdefg'},422)
            student.call('first',{'password':'Abcdefg1','confirm':'different'},422)
            student.call('first',{'password':'Abcdefg1','confirm':'Abcdefg1'})
            student.call('logout',{})
            self.assertEqual(student.call('login',{'email':'lucia@centro.test','password':'Abcdefg1'})['stage'],'ready')
            student.call('logout',{})
            student.call('recover',{'email':'lucia@centro.test'})
            token=re.search(r'reset=([\w-]+)',f.message())[1]
            student.call('reset',{'token':token,'password':'1234567','confirm':'1234567'},422)
            student.call('reset',{'token':token,'password':'A1234567','confirm':'A1234567'})
            self.assertEqual(student.call('login',{'email':'lucia@centro.test','password':'A1234567'})['stage'],'ready')
