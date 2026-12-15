import unicodedata
import os
import time
import re
import hashlib
import secrets
import ssl
import smtplib
from email.message import EmailMessage
from html import escape
from db import password, matches

class Problem(Exception):
    def __init__(self,message,status=422,persist=False):
        super().__init__(message)
        self.status=status
        self.persist=persist

def check(ok,msg):
    if not ok: raise Problem(msg)

READY_IDLE=3600
RENEW_INTERVAL=60

def now(): return int(time.time())

def renew_ready(d,s):
    t=now()
    if s['stage']=='ready' and s['expires']>t and s['expires']<=t+READY_IDLE-RENEW_INTERVAL:
        expires=t+READY_IDLE
        d.run('UPDATE sessions SET expires=? WHERE token=? AND expires>?',(expires,s['token'],t))
        s={**s,'expires':expires}
    return s
def digest(value): return hashlib.sha256(value.encode()).hexdigest()

def check_limit(d,key,count):
    row=d.one('SELECT * FROM limits WHERE bucket=?',(key,))
    if row and row['expires']>now() and row['count']>=count:
        raise Problem('Demasiados intentos. Espera antes de volver a probar.',429)
    return row

def limit(d,key,count,seconds):
    row=check_limit(d,key,count)
    if not row or row['expires']<=now():
        d.run('DELETE FROM limits WHERE bucket=?',(key,))
        d.run('INSERT INTO limits VALUES (?,1,?)',(key,now()+seconds))
    else: d.run('UPDATE limits SET count=count+1 WHERE bucket=?',(key,))

def send(to,title,body,link=None):
    msg=EmailMessage()
    msg['From']=os.getenv('MAIL_FROM','Horarios San Clemente <horarios@centro.test>')
    msg['To']=to
    msg['Subject']=title
    msg.set_content(body+ ('\n'+link if link else ''))
    button=f'<p><a href="{escape(link,quote=True)}">Continuar en Horarios</a></p>' if link else ''
    msg.add_alternative(f'<main style="font:16px Arial;color:#002b4a"><small>IES SAN CLEMENTE · HORARIOS</small><h2>{escape(title)}</h2><p style="white-space:pre-line">{escape(body)}</p>{button}</main>',subtype='html')
    mode=os.getenv('SMTP_SECURITY','plain')
    client=smtplib.SMTP_SSL if mode=='ssl' else smtplib.SMTP
    kwargs={'context':ssl.create_default_context()} if mode=='ssl' else {}
    with client(os.getenv('SMTP_HOST','mailpit'),int(os.getenv('SMTP_PORT','1025')),timeout=10,**kwargs) as smtp:
        if mode=='starttls': smtp.starttls(context=ssl.create_default_context())
        if os.getenv('SMTP_USER'): smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD'])
        smtp.send_message(msg)

def issue(d,uid,stage):
    raw=secrets.token_urlsafe(36)
    s=dict(token=digest(raw),uid=uid,stage=stage,csrf=secrets.token_urlsafe(32),expires=now()+(READY_IDLE if stage=='ready' else 900))
    d.run('INSERT INTO sessions VALUES (?,?,?,?,?)',tuple(s.values()))
    return raw,s

def temporary_password():
    # Fresh per-account default; never returned to the administrator or stored in plaintext.
    return "A"+str(secrets.randbelow(10))+secrets.token_urlsafe(18)

def reset_link(d,user,activation=False,reason=None,temporary=None):
    raw=secrets.token_urlsafe(40)
    # Only an administrative credential rotation invalidates every old link.
    # An unauthenticated recovery request cannot revoke an activation or another recovery.
    if activation: d.run('DELETE FROM resets WHERE uid=?',(user['id'],))
    else: d.run('DELETE FROM resets WHERE expires<=?',(now(),))
    d.run('INSERT INTO resets VALUES (?,?,?)',(digest(raw),user['id'],now()+(86400 if activation else 1800)))
    url=os.environ['APP_URL'].rstrip('/')+'/'
    title='Credenciales restablecidas' if reason=='reset' else 'Activa tu cuenta' if activation else 'Restablece tu contraseña'
    body='La administración ha restablecido tus credenciales.' if reason=='reset' else 'Tu cuenta de Horarios San Clemente está lista.' if activation else 'Elige una contraseña nueva para acceder a tu cuenta.'
    person=d.one('SELECT name,surname FROM users WHERE id=?',(user['id'],))
    body=f'Hola, {person["name"]} {person["surname"]}:'.replace(' :',':')+'\n\n'+body
    if temporary is not None:
        body+=f'\n\nUsuario: {user["email"]}\nContraseña temporal: {temporary}\nSistema de Gestión de Horarios: {url}\n\nCambia la contraseña en el primer acceso. También puedes hacerlo mediante el enlace de un solo uso.'
    send(user['email'],title,body,url+'?reset='+raw)


def strong(p):
    check(isinstance(p,str) and 8<=len(p)<=128 and any(unicodedata.category(c)=='Lu' for c in p) and any('0'<=c<='9' for c in p),'La contraseña debe cumplir los requisitos de seguridad.')

def auth(d,action,v,s,ip):
    uid=s['uid']
    user=d.one('SELECT * FROM users WHERE id=?',(uid,)) if uid else None
    def rotate(uid,stage):
        d.run('DELETE FROM sessions WHERE token=?',(s['token'],))
        return issue(d,uid,stage)
    if action=='logout': return rotate(None,'guest')
    if action=='login':
        email=str(v.get('email','')).strip().lower()
        # New bucket namespace: old counters included successful logins.
        ip_bucket='login-failed-ip:'+ip
        bucket='login-pair:'+digest(ip+'\0'+email)
        check_limit(d,ip_bucket,200)
        check_limit(d,bucket,8)
        u=d.one('SELECT * FROM users WHERE email=?',(email,))
        valid=matches(str(v.get('password','')),(u or {}).get('password',DUMMY)) and u
        if not valid:
            limit(d,ip_bucket,200,600)
            limit(d,bucket,8,600)
            raise Problem('Correo o contraseña incorrectos.',401,True)
        d.run('DELETE FROM limits WHERE bucket=?',(bucket,))
        return rotate(u['id'],'first' if u['first_access'] else 'ready')
    if action=='checkReset':
        r=d.one('SELECT expires FROM resets WHERE token=?',(digest(str(v.get('token',''))),))
        check(r and r['expires']>now(),'El enlace ha caducado.')
    elif action=='recover':
        email=str(v.get('email','')).strip().lower()
        check(len(email)<=254 and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email),'El correo no es válido.')
        # Check both quotas before incrementing either. No global email bucket.
        origin='recover-origin:'+ip
        pair='recover-pair:'+digest(ip+'\0'+email)
        check_limit(d,origin,60)
        check_limit(d,pair,3)
        limit(d,origin,60,900)
        limit(d,pair,3,900)
        u=d.one('SELECT * FROM users WHERE email=?',(email,))
        if u: reset_link(d,u)
    elif action in ('first','reset'):
        if action=='reset':
            r=d.one('SELECT * FROM resets WHERE token=?',(digest(str(v.get('token',''))),))
            check(r and r['expires']>now(),'El enlace ha caducado. Solicita otro.')
            uid=r['uid']
        else: check(s['stage']=='first','Sesión no válida.')
        p=v.get('password','')
        strong(p)
        check(p==v.get('confirm'),'Las contraseñas no coinciden.')
        check(not matches(p,d.one('SELECT password FROM users WHERE id=?',(uid,))['password']),'Elige una contraseña distinta de la anterior.')
        d.run('UPDATE users SET password=?,first_access=0 WHERE id=?',(password(p),uid))
        d.run('DELETE FROM resets WHERE uid=?',(uid,))
        d.run('DELETE FROM sessions WHERE uid=?',(uid,))
        return rotate(uid if action=='first' else None,'ready' if action=='first' else 'guest')
    else: raise Problem('Acción no disponible.',403)
    return None,s

DUMMY=password(secrets.token_hex(24))
