import re
import unittest
from tests.support import Client, Fixture
from export import timetable_pdf

class SinglePagePDF(unittest.TestCase):
    def test_single_page_api(self):
        with Fixture() as f:
            student=Client(f);student.login(True)
            pdf=student.call('pdf')
            self.assertEqual(len(re.findall(rb'/Type\s*/Page\b',pdf)),1)

    def test_dense_timeline_single_page(self):
        profile=dict(name='Lucía',surname='Fernández',email='lucia@centro.test',year=2,abbr='DAW',group_name='A · Mañana')
        timeline=[dict(begin=480+20*i,end=500+20*i,recess=i==6) for i in range(18)]
        events=[]
        for i,s in enumerate(timeline):
            if s['recess']:continue
            events.append(dict(id=i,module=1,cohort=3,day=0,begin=s['begin'],end=s['end'],name='Desarrollo web en entorno cliente',code='MP0612',room='Aula 2.3',year=2,cycle_abbr='DAW',color='#007bc4'))
        data=dict(profile=profile,timeline=timeline,lessons=events,modules=[dict(id=1,selected=True,year=2,cycle_abbr='DAW',name='Desarrollo web en entorno cliente',code='MP0612',color='#007bc4')])
        self.assertEqual(len(re.findall(rb'/Type\s*/Page\b',timetable_pdf(profile,data))),1)
