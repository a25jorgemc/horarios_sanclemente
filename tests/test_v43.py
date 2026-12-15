"""Varied delivery modes in the demonstration data and personalised emails."""
import os,unittest
from unittest.mock import patch
from db import initialize,transaction
from tests.support import Client,Fixture

def modes(d):
    result={}
    for r in d.rows('SELECT c.abbr,m.modality FROM cycles c JOIN cycle_modalities m ON m.cycle=c.id'):
        result.setdefault(r['abbr'],set()).add(r['modality'])
    return result

class V43(unittest.TestCase):
    def test_demo_modalities(self):
        with Fixture() as f:
            with patch.dict(os.environ,{'DEMO_DATA':'1','SQLITE_PATH':f.temp.name+'/fresh.sqlite'}):
                initialize()
                both,onsite,distance={'Presencial','A distancia'},{'Presencial'},{'A distancia'}
                with transaction() as d:
                    self.assertEqual(modes(d),dict(DAW=both,DAM=both,ASIR=distance,CIB=distance,SMR=onsite,IFB=onsite))
                    # Cohorts match the modes and every enrolment still belongs to its student's groups.
                    self.assertFalse(d.rows('SELECT g.id FROM cohorts g LEFT JOIN cycle_modalities m ON m.cycle=g.cycle AND m.modality=g.modality WHERE m.cycle IS NULL'))
                    self.assertFalse(d.rows("SELECT u.id FROM users u LEFT JOIN student_cohorts s ON s.student=u.id AND s.cohort=u.cohort WHERE u.role='student' AND s.cohort IS NULL"))
                    self.assertFalse(d.rows('SELECT e.student FROM enrollments e LEFT JOIN student_cohorts s ON s.student=e.student AND s.cohort=e.cohort WHERE s.cohort IS NULL'))
                    used=d.rows('SELECT DISTINCT c.abbr,g.modality FROM student_cohorts s JOIN cohorts g ON g.id=s.cohort JOIN cycles c ON c.id=g.cycle')
                    self.assertEqual({r['modality'] for r in used if r['abbr']=='DAW'},both)
                    d.run("DELETE FROM cycle_modalities WHERE modality='Presencial' AND cycle=(SELECT id FROM cycles WHERE abbr='SMR')")
                initialize()
                with transaction() as d:self.assertNotIn('SMR',{a for a,m in modes(d).items() if m==distance})
    def test_existing_database_keeps_custom_modes(self):
        with Fixture() as f:
            with transaction() as d:
                d.run("INSERT INTO cycle_modalities SELECT id,'A distancia' FROM cycles WHERE abbr='ASIR'")
            with patch.dict(os.environ,{'DEMO_DATA':'1'}):initialize()
            with transaction() as d:
                found=modes(d)
                self.assertEqual(found['ASIR'],{'Presencial','A distancia'})
                self.assertEqual(found['CIB'],{'A distancia'})
    def test_emails_name_the_student(self):
        with Fixture() as f:
            admin=Client(f);admin.login()
            key=admin.call('students',dict(name='Ana',first_surname='Vidal',second_surname='Rey',email='v43@centro.test',dni='00000001R',memberships=[dict(cohort=1,repeating=False)],enrollments=[]))['id']
            self.assertIn('Hola, Ana Vidal Rey:',f.message())
            admin.call('resetStudent',{'id':key});self.assertIn('Hola, Ana Vidal Rey:',f.message())
            Client(f).call('recover',{'email':'v43@centro.test'});self.assertIn('Hola, Ana Vidal Rey:',f.message())
            self.assertEqual(len(f.smtp.messages),3)

if __name__=='__main__':unittest.main()
