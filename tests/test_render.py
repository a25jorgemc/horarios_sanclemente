import json
import shutil
import subprocess
import unittest
from pathlib import Path
from db import ROOT
from tests.support import Client,Fixture

class Render(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'Esta prueba necesita Node.js')
    def test_responsive_templates(self):
        with Fixture() as f:
            paths=[]
            for role in ('admin','student'):
                state=Client(f).login(role=='student')
                path=Path(f.temp.name)/(role+'.json')
                path.write_text(json.dumps(state))
                paths.append(str(path))
            subprocess.run(['node',str(ROOT/'tests/render.mjs'),*paths],check=True)
