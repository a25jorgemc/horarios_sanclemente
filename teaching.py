from security import Problem,check,reset_link,temporary_password
from db import password
import re,secrets

def assignments(d,module):
    rows=d.rows('SELECT t.id,t.name FROM teacher_modules tm JOIN teachers t ON t.id=tm.teacher WHERE tm.module=? ORDER BY t.name',(module,))
    if not rows:
        legacy=d.one('SELECT t.id,t.name FROM modules m JOIN teachers t ON t.id=m.teacher WHERE m.id=?',(module,))
        return [legacy] if legacy else []
    return rows

def save_teacher(d,v):
    from catalog import field,unique,person_name
    from scheduling import number
    key=number(v,'id',1,10**9) if v.get('id') else None
    if key:check(d.one('SELECT id FROM teachers WHERE id=?',(key,)),'Profesor no encontrado.')
    if v.get('delete') is True:
        check(key,'Selecciona un profesor.')
        d.run('DELETE FROM lessons WHERE teacher=? OR (teacher IS NULL AND module IN (SELECT id FROM modules WHERE teacher=?))',(key,key))
        d.run('UPDATE modules SET teacher=NULL WHERE teacher=?',(key,));d.run('DELETE FROM teachers WHERE id=?',(key,));return {}
    given=person_name(field(v,'name'));first=field(v,'first_surname');second=str(v.get('second_surname','')).strip()
    check(len(second)<=120 and all(x.isalpha() or x in " -'’" for x in first+second),'Introduce apellidos válidos.')
    dni=field(v,'dni',9).upper()
    # The professor record is academic; a mailbox is not required. Preserve any legacy address.
    email=(str(v.get('email') or '').strip().lower() if 'email' in v else (d.one('SELECT email FROM teachers WHERE id=?',(key,)) or {}).get('email')) or None
    check(re.fullmatch(r'\d{8}[A-Z]',dni) and 'TRWAGMYFPDXBNJZSQVHLCKE'[int(dni[:8])%23]==dni[-1],'El DNI no es válido.')
    if email:check(len(email)<=254 and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email),'El correo no es válido.')
    unique(d,'teachers','dni',dni,key)
    if email:unique(d,'teachers','email',email,key)
    full=' '.join(filter(None,[given,first,second]));unique(d,'teachers','name',full,key)
    mods=v.get('modules',[]);check(isinstance(mods,list),'Módulos no válidos.')
    chosen={number({'id':x},'id',1,10**9) for x in mods}
    for mid in chosen:
        module=d.one('SELECT id,name FROM modules WHERE id=?',(mid,))
        check(module,'Módulo no encontrado.')
        owner=next(iter(assignments(d,mid)),None)
        check(not owner or owner['id']==key,f'El módulo «{module["name"]}» ya está asignado a {owner["name"]}.' if owner else '')
    values=dict(name=full,given_name=given,first_surname=first,second_surname=second,dni=dni,email=email)
    if key:
        for l in d.rows('SELECT DISTINCT module FROM lessons WHERE teacher=? OR (teacher IS NULL AND module IN (SELECT id FROM modules WHERE teacher=?))',(key,key)):
            if l['module'] not in chosen:
                d.run('DELETE FROM lessons WHERE module=? AND (teacher=? OR teacher IS NULL)',(l['module'],key))
        d.run('UPDATE teachers SET '+','.join(k+'=?' for k in values)+' WHERE id=?',(*values.values(),key))
    else:key=d.insert('teachers',values)
    d.run('DELETE FROM teacher_modules WHERE teacher=?',(key,))
    for mid in chosen:d.run('INSERT INTO teacher_modules VALUES (?,?)',(key,mid))
    # Keep the compatibility field in sync with the exclusive association.
    for m in d.rows('SELECT id FROM modules WHERE teacher=?',(key,)):
        if m['id'] not in chosen:d.run('UPDATE modules SET teacher=NULL WHERE id=?',(m['id'],))
    for mid in chosen:d.run('UPDATE modules SET teacher=? WHERE id=?',(key,mid))
    return {'id':key}

def transfer_teacher(d,v):
    """Change the exclusive owner without changing either timetable's geometry."""
    from scheduling import number,sessions,publication_rows,interval,clock,conflict_group_label,DAYS
    mid=number(v,'module',1,10**9)
    target=number(v,'teacher',1,10**9)
    expected=number(v,'from_teacher',1,10**9) if v.get('from_teacher') is not None else None
    check(d.one('SELECT id FROM modules WHERE id=?',(mid,)),'Módulo no encontrado.')
    check(d.one('SELECT id FROM teachers WHERE id=?',(target,)),'Profesor no encontrado.')
    owner=next(iter(assignments(d,mid)),None)
    current=owner['id'] if owner else None
    check('from_teacher' in v and current==expected,'La asignación del módulo ha cambiado. Recarga el listado antes de sustituir al profesor.')
    if current==target:return {'id':mid}
    d.run('DELETE FROM teacher_modules WHERE module=?',(mid,))
    d.run('INSERT INTO teacher_modules(teacher,module) VALUES (?,?)',(target,mid))
    d.run('UPDATE modules SET teacher=? WHERE id=?',(target,mid))
    d.run('UPDATE lessons SET teacher=? WHERE module=?',(target,mid))
    d.run('UPDATE published_lessons SET teacher=? WHERE module=?',(target,mid))
    # Check each version independently. A conflict rolls back everything, including publication.
    for rows,label in ((sessions(d),'en edición'),(publication_rows(d),'publicado')):
        own=[l for l in rows if l['teacher']==target]
        for i,l in enumerate(own):
            for other in own[i+1:]:
                if l['module']!=mid and other['module']!=mid:continue
                if l['day']!=other['day']:continue
                a,b=interval(l,l['slot'],l['day']);c,e=interval(other,other['slot'],other['day'])
                if a<e and c<b:
                    busy=other if l['module']==mid else l
                    raise Problem(f"El nuevo profesor ya imparte {busy['code']} a {conflict_group_label(d,busy['cohort'])} el {DAYS[l['day']]} de {clock(max(a,c))} a {clock(min(b,e))} (horario {label}). No se ha modificado ninguna asignación ni sesión.")
    return {'id':mid}

def reset_student(d,v):
    from scheduling import number
    key=number(v,'id',1,10**9)
    u=d.one("SELECT * FROM users WHERE id=? AND role='student'",(key,));check(u,'Alumno no encontrado.')
    temporary=temporary_password()
    d.run('UPDATE users SET password=?,first_access=1 WHERE id=?',(password(temporary),key))
    d.run('DELETE FROM sessions WHERE uid=?',(key,))
    reset_link(d,u,True,reason='reset',temporary=temporary)
    return {'id':key}
