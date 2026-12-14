import os
import json
import mimetypes
import sqlite3
import smtplib
import traceback
import secrets
from http import HTTPStatus
from http.cookies import SimpleCookie
from wsgiref.simple_server import make_server, WSGIServer
from socketserver import ThreadingMixIn
from db import ROOT,transaction,initialize
from security import Problem,check,auth,digest,now,issue,renew_ready,READY_IDLE,RENEW_INTERVAL
from catalog import catalog,save,color,add_group,manage_group,manage_room
from scheduling import personal,plan_action,number,reconcile_publication
from export import timetable_pdf
from academic import structure_action
from teaching import save_teacher,reset_student,transfer_teacher

def state(d,s):
    data=dict(stage=s['stage'],csrf=s['csrf'])
    if s['stage']=='ready':
        u=d.one('SELECT id,name,surname,email,role,cohort,country,city FROM users WHERE id=?',(s['uid'],))
        data['user']=u
        data['data']=catalog(d) if u['role']=='admin' else personal(d,u['id'])
    return data

def prepare_read_session(sid,path):
    # Most requests only read. Do not hold a write lock while rendering a catalogue or PDF.
    token=digest(sid.value) if sid else None
    with transaction(write=False) as d:
        s=d.one('SELECT * FROM sessions WHERE token=? AND expires>?',(token,now())) if token else None
    if s and s['stage']!='code' and not (s['stage']=='ready' and s['expires']<=now()+READY_IDLE-RENEW_INTERVAL):return None,s
    with transaction() as d:
        s=d.one('SELECT * FROM sessions WHERE token=? AND expires>?',(token,now())) if token else None
        if s and s['stage']!='code':return None,renew_ready(d,s)
        if path!='/api/state':raise Problem('La sesión ha caducado. Vuelve a iniciar sesión.',419)
        if s:d.run('DELETE FROM sessions WHERE token=?',(s['token'],))
        d.run('DELETE FROM sessions WHERE expires<=?',(now(),))
        return issue(d,None,'guest')

def api(env,path,raw):
    cookie=SimpleCookie()
    cookie.load(env.get('HTTP_COOKIE',''))
    sid=cookie.get('horarios')
    fresh=None
    status=200
    reading=env['REQUEST_METHOD']=='GET' and path in ('/api/state','/api/pdf')
    prepared=None
    if reading:fresh,prepared=prepare_read_session(sid,path)
    with transaction(write=not reading) as d:
        s=d.one('SELECT * FROM sessions WHERE token=? AND expires>?',(prepared['token'] if prepared else digest(sid.value),now())) if prepared or sid else None
        if reading and (not s or s['stage']=='code'):raise Problem('La sesión ha caducado. Vuelve a iniciar sesión.',419)
        if s and s['stage']=='code':
            d.run('DELETE FROM sessions WHERE token=?',(s['token'],))
            s=None
        if not s:
            if path!='/api/state': raise Problem('La sesión ha caducado. Vuelve a iniciar sesión.',419)
            d.run('DELETE FROM sessions WHERE expires<=?',(now(),))
            fresh,s=issue(d,None,'guest')
        if path=='/api/state' and env['REQUEST_METHOD']=='GET': result=state(d,s)
        elif path=='/api/pdf' and env['REQUEST_METHOD']=='GET':
            check(s['stage']=='ready','Inicia sesión.')
            u=d.one('SELECT * FROM users WHERE id=?',(s['uid'],))
            if u['role']!='student': raise Problem('Acceso restringido.',403)
            data=personal(d,u['id'])
            check(data['lessons'],'No hay sesiones publicadas para exportar.')
            return 200,timetable_pdf(u,data),'application/pdf',[('Content-Disposition','attachment; filename="mi-horario.pdf"')]
        else:
            if env['REQUEST_METHOD']!='POST': raise Problem('Método no permitido.',405)
            if not secrets.compare_digest(env.get('HTTP_X_CSRF_TOKEN',''),s['csrf']): raise Problem('La sesión ha cambiado. Recarga la página.',419)
            v=json.loads(raw)
            check(isinstance(v,dict),'Formulario incorrecto.')
            action=path.removeprefix('/api/')
            s=renew_ready(d,s)
            if action=='touch':
                if s['stage']!='ready':raise Problem('La sesión ha caducado. Vuelve a iniciar sesión.',419)
                return 200,b'{"ok":true}','application/json',[]
            extra={}
            if action in ('login','recover','first','reset','logout','checkReset'):
                try: fresh,s=auth(d,action,v,s,env['REMOTE_ADDR'])
                except Problem as ex:
                    if not ex.persist: raise
                    status=ex.status
                    extra={'error':str(ex)}
            else:
                if s['stage']!='ready': raise Problem('Inicia sesión.',403)
                role=d.one('SELECT role FROM users WHERE id=?',(s['uid'],))['role']
                if action=='preferences' and role=='student':
                    for e in v.get('modules',[]):
                        mid=int(e['id'])
                        matches=d.rows('SELECT cohort FROM enrollments WHERE student=? AND module=?',(s['uid'],mid))
                        gid=int(e['cohort']) if e.get('cohort') else (matches[0]['cohort'] if len(matches)==1 else None)
                        check(gid and any(x['cohort']==gid for x in matches),'Selecciona una matrícula válida.')
                        shade=color(e['color']) if e.get('color') else None
                        if shade:
                            previous=d.one('SELECT COALESCE(e.color,m.color) AS color FROM enrollments e JOIN modules m ON m.id=e.module WHERE e.student=? AND e.module=? AND e.cohort=?',(s['uid'],mid,gid))
                            if previous and previous['color'].upper()!=shade:
                                duplicate=d.one('SELECT m.code FROM enrollments e JOIN modules m ON m.id=e.module WHERE e.student=? AND NOT (e.module=? AND e.cohort=?) AND upper(COALESCE(e.color,m.color))=?',(s['uid'],mid,gid,shade))
                                if duplicate: raise Problem(duplicate['code']+' ya usa este color. Elige otro para distinguirlos.')
                        changed=d.run('UPDATE enrollments SET selected=?,color=? WHERE student=? AND module=? AND cohort=?',(int(e['selected'] is True),shade,s['uid'],mid,gid))
                        check(changed.rowcount==1,'Módulo no matriculado.')
                elif role!='admin': raise Problem('Acceso restringido.',403)
                elif action=='moduleColor':
                    mid=number(v,'id',1,10**9)
                    shade=color(v.get('color'))
                    check(d.one('SELECT id FROM modules WHERE id=?',(mid,)),'Módulo no encontrado.')
                    # A visual change must not alter lessons, links or publication status.
                    d.run('UPDATE modules SET color=? WHERE id=?',(shade,mid))
                elif action=='teachers': extra=save_teacher(d,v)
                elif action=='transferTeacher': extra=transfer_teacher(d,v)
                elif action=='resetStudent': extra=reset_student(d,v)
                elif action=='cycleStructure': extra=structure_action(d,v)
                elif action=='addGroup': extra=add_group(d,v)
                elif action=='manageGroup': extra=manage_group(d,v)
                elif action=='manageRoom': extra=manage_room(d,v)
                elif action=='addRoom':
                    check(isinstance(v.get('name'),str),'Introduce un nombre de aula válido.')
                    name=' '.join(v['name'].split())
                    check(1<=len(name)<=80,'Introduce un nombre de aula válido (hasta 80 caracteres).')
                    check(not d.one('SELECT id FROM rooms WHERE lower(name)=lower(?)',(name,)),'Ya existe un aula con ese nombre.')
                    extra={'room_id':d.insert('rooms',dict(name=name))}
                elif action in ('students','cycles','modules'): extra=save(d,action,v)
                elif action in ('settings','lesson','publish','removeLesson','suggest','moveBreak','editBreakDay','moveBreakAll','moveLessons'): extra=plan_action(d,action,v)
                else: raise Problem('Ruta desconocida.',404)
                if role=='admin':reconcile_publication(d)
            result={**state(d,s),**extra}
    headers=[]
    if fresh:
        secure='; Secure' if os.environ['APP_URL'].startswith('https://') else ''
        headers.append(('Set-Cookie','horarios='+fresh+'; Path=/; HttpOnly; SameSite=Lax'+secure))
    return status,json.dumps(result).encode(),'application/json',headers

def app(env,start_response):
    path=env['PATH_INFO']
    try:
        if path.startswith('/api/'):
            size=int(env.get('CONTENT_LENGTH') or 0)
            check(0<=size<=200000,'Formulario demasiado grande.')
            status,body,kind,headers=api(env,path,env['wsgi.input'].read(size))
        else:
            file=(ROOT/'static'/('index.html' if path=='/' else 'favicon.ico' if path=='/favicon.ico' else path.removeprefix('/static/'))).resolve()
            if file.parent!=(ROOT/'static').resolve() or not file.is_file(): raise Problem('No encontrado.',404)
            status,body,kind,headers=200,file.read_bytes(),mimetypes.guess_type(file)[0],[]
    except Exception as e:
        status=500
        msg='No se pudo completar la operación.'
        if isinstance(e,Problem): status,msg=e.status,str(e)
        elif isinstance(e,(smtplib.SMTPException,OSError)) and path.startswith('/api/'): status,msg=503,'No se pudo completar el envío. Revisa la conexión SMTP.'
        elif isinstance(e,sqlite3.IntegrityError) or 'IntegrityError' in [t.__name__ for t in type(e).__mro__]: status,msg=409,'El registro está duplicado o tiene datos vinculados.'
        elif isinstance(e,(KeyError,ValueError,TypeError)): status,msg=422,'Revisa los valores del formulario.'
        else: traceback.print_exc()
        body,kind,headers=json.dumps({'error':msg}).encode(),'application/json',[]
    headers.extend([('Content-Type',kind or 'application/octet-stream'),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")])
    start_response(str(status)+' '+(HTTPStatus(status).phrase if status!=419 else 'Session expired'),headers)
    return [body]

class ThreadedWSGIServer(ThreadingMixIn,WSGIServer):
    daemon_threads=True

if __name__=='__main__':
    initialize()
    make_server('0.0.0.0',int(os.getenv('PORT','8080')),app,server_class=ThreadedWSGIServer).serve_forever()
