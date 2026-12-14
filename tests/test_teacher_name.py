import unittest
from tests.support import Fixture, Client
from db import transaction

class TeacherName(unittest.TestCase):
    def test_create_and_reuse_teacher(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            payload=dict(name='Docente libre A',code='TEST-PROF-A',color='#007bc4',teacher_name='  Docente   Nuevo  ',year=1,weekly=2,cycles=[1],association_years={'1':1})
            admin.call('modules',payload)
            admin.call('modules',{**payload,'name':'Docente libre B','code':'TEST-PROF-B','teacher_name':'docente nuevo'})
            with transaction() as d:
                teachers=d.rows('SELECT id,name FROM teachers WHERE lower(name)=?',('docente nuevo',))
                assert len(teachers)==1,teachers
                modules=d.rows('SELECT teacher FROM modules WHERE code IN (?,?)',('TEST-PROF-A','TEST-PROF-B'))
                assert len(modules)==2 and all(m['teacher']==teachers[0]['id'] for m in modules)
