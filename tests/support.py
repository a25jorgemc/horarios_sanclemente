"""Private temporary database, HTTP app and a real SMTP receiver for integration tests."""
import json
import re
import os
import socketserver
import tempfile
import uuid
import threading
import urllib.request
import urllib.error
import http.cookiejar
from email import policy
from email.parser import BytesParser
from unittest.mock import patch
from wsgiref.simple_server import make_server,WSGIRequestHandler
from app import app,ThreadedWSGIServer
from db import initialize

class Quiet(WSGIRequestHandler):
    def log_message(self,*args): pass

class Inbox(socketserver.StreamRequestHandler):
    def handle(self):
        def reply(s): self.wfile.write((s+'\r\n').encode())
        reply('220 localhost')
        while line:=self.rfile.readline():
            verb=line.split()[0].upper()
            if verb==b'QUIT': reply('221 Bye');break
            if verb==b'DATA':
                reply('354 Send message')
                chunks=[]
                while (line:=self.rfile.readline()) not in (b'.\r\n',b''):
                    chunks.append(line[1:] if line.startswith(b'..') else line)
                self.server.messages.append(BytesParser(policy=policy.default).parsebytes(b''.join(chunks)))
            reply('250 OK')

class Fixture:
    def __enter__(self):
        self.temp=tempfile.TemporaryDirectory()
        self.smtp=socketserver.ThreadingTCPServer(('127.0.0.1',0),Inbox)
        self.smtp.messages=[]
        self.http=make_server('127.0.0.1',0,app,handler_class=Quiet,server_class=ThreadedWSGIServer)
        self.url='http://127.0.0.1:'+str(self.http.server_port)
        self.env=patch.dict(os.environ,dict(DEMO_DATA='0',DATABASE_URL='',PGHOST='',SQLITE_PATH=self.temp.name+'/test.sqlite',SMTP_HOST='127.0.0.1',SMTP_SECURITY='plain',SMTP_USER='',SMTP_PORT=str(self.smtp.server_address[1]),APP_URL=self.url,ADMIN_EMAIL='admin@centro.test',ADMIN_PASSWORD='AdminPrueba2026',STUDENT_EMAIL='lucia@centro.test',STUDENT_PASSWORD='AlumnoPrueba2026'))
        self.env.start()
        self.schema=None
        if os.getenv('TEST_POSTGRES')=='1':
            import psycopg
            from psycopg import sql
            # This switch is for the disposable Compose development database.
            os.environ['PGHOST']='db'
            self.schema='horarios_test_'+uuid.uuid4().hex
            with psycopg.connect('') as pg:
                pg.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(self.schema)))
            os.environ['PGOPTIONS']='-c search_path='+self.schema
        initialize()
        for server in (self.smtp,self.http):
            threading.Thread(target=server.serve_forever,daemon=True).start()
        return self
    def __exit__(self,*args):
        for server in (self.smtp,self.http):server.shutdown();server.server_close()
        if self.schema:
            import psycopg
            from psycopg import sql
            with psycopg.connect('') as pg:
                pg.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(self.schema)))
        self.env.stop();self.temp.cleanup()
    def message(self):return self.smtp.messages[-1].get_body(preferencelist=('plain',)).get_content()
    def code(self):return re.search(r'\b(\d{6})\b',self.message())[1]

class Client:
    def __init__(self,test):
        self.t=test
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf=''
        self.call('state')
    def call(self,path,v=None,status=200,csrf=None):
        req=urllib.request.Request(self.t.url+'/api/'+path,data=None if v is None else json.dumps(v).encode(),headers={'X-CSRF-Token':self.csrf if csrf is None else csrf,'Content-Type':'application/json'})
        try: response=self.opener.open(req)
        except urllib.error.HTTPError as error:response=error
        body=response.read()
        assert response.status==status,(path,response.status,body[:420])
        if path=='pdf' and status==200:return body
        obj=json.loads(body);self.csrf=obj.get('csrf',self.csrf);return obj
    def login(self,student=False):
        result=self.call('login',dict(email='lucia@centro.test' if student else 'admin@centro.test',password='AlumnoPrueba2026' if student else 'AdminPrueba2026'))
        if student:result=self.call('first',dict(password='NuevaClave2026',confirm='NuevaClave2026'))
        return result
