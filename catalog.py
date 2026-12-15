import re
import secrets
import unicodedata
from db import cohorts,password
from security import check,reset_link,Problem,temporary_password
from scheduling import number,conflicts,initial_slots,available,timetable_groups,shared_plan_index
from academic import normalize_structure,set_modalities,ensure_cohorts,remove_cohort,named,structure_action
from teaching import assignments

CATEGORIES=['Grado básico','Grado medio','Grado superior','Curso de especialización']

FIELDS={'name':'el nombre','teacher_name':'el nombre del profesor','first_surname':'el primer apellido','surname':'los apellidos','dni':'el DNI','email':'el correo electrónico','code':'el código','category':'la categoría','initial_group':'el nombre del grupo','initial_turn':'el nombre del turno'}

def field(v,key,maxlen=120):
    value=v.get(key,'')
    label=FIELDS.get(key,'el dato solicitado')
    check(isinstance(value,str),'Introduce '+label+'.')
    value=value.strip()
    check(value,'Introduce '+label+'.')
    check(len(value)<=maxlen,f'{label[0].upper()+label[1:]} admite hasta {maxlen} caracteres.')
    return value

def person_name(value):
    """Personal given names, not academic titles: Unicode letters and normal separators."""
    value=unicodedata.normalize("NFC",value.strip())
    def word(part):
        return bool(part) and part[0].isalpha() and all(ch.isalpha() or unicodedata.category(ch).startswith("M") for ch in part)
    check(bool(value) and len(value)<=120 and all(word(part) for part in re.split(r"[ '’\-]+",value)),
          "Introduce un nombre válido.")
    return value

def color(value):
    check(re.fullmatch(r'#[a-fA-F0-9]{6}',str(value)),'Introduce un color HEX válido.')
    return value.upper()

def catalog(d):
    groups=timetable_groups(d)
    shared=shared_plan_index(d,groups)
    return dict(schedule_groups=[dict(cohort=gid,canonical=(shared[ids][0]['cohort'] if shared.get(ids) else ids[0]),plans=[p['id'] for p in shared.get(ids,[])]) for gid,ids in groups.items()],cycles=d.rows('SELECT * FROM cycles ORDER BY name'), modules=d.rows('SELECT * FROM modules ORDER BY name'),
        cohorts=[{**g,'defaults':initial_slots(g)} for g in d.rows('SELECT c.*,g.name AS group_name,t.name AS turn_name FROM cohorts c LEFT JOIN cycle_groups g ON g.id=c.group_id LEFT JOIN cycle_turns t ON t.id=c.turn_id ORDER BY c.cycle,c.year,c.name')], groups=d.rows('SELECT * FROM cycle_groups ORDER BY name'), turns=d.rows('SELECT * FROM cycle_turns ORDER BY name'), modalities=d.rows('SELECT * FROM cycle_modalities'), teacher_modules=d.rows('SELECT * FROM teacher_modules'), links=d.rows('SELECT * FROM module_cycles'),
        teachers=d.rows('SELECT * FROM teachers ORDER BY name'),rooms=d.rows('SELECT * FROM rooms ORDER BY name'),
        students=d.rows("SELECT id,name,surname,first_surname,second_surname,email,dni,cohort,repeating FROM users WHERE role='student' ORDER BY name"),
        memberships=d.rows('SELECT * FROM student_cohorts'), enrollments=d.rows('SELECT student,module,cohort FROM enrollments'), plans=d.rows('SELECT p.*,CASE WHEN q.plan IS NULL THEN 0 ELSE 1 END AS has_publication FROM plans p LEFT JOIN published_plans q ON q.plan=p.id'),lessons=d.rows('SELECT * FROM lessons'))

def unique(d,table,col,value,key):
    message={('cycles','name'):'Ya existe un ciclo con ese nombre.',('cycles','code'):'Ya existe un ciclo con ese código.',('modules','code'):'Ya existe un módulo con ese código.',('users','email'):'Este correo ya está registrado.',('users','dni'):'Este DNI ya está registrado.',('teachers','dni'):'Ya existe un profesor con ese DNI.',('teachers','name'):'Ya existe un profesor con ese nombre completo.',('teachers','email'):'Ya existe un profesor con ese correo.',('rooms','name'):'Ya existe un aula con ese nombre.'}.get((table,col),'Ya existe un registro con ese valor.')
    check(not d.one(f'SELECT id FROM {table} WHERE lower({col})=lower(?) AND id<>?',(value,key or 0)),message)

def add_group(d, v):
    cycle = number(v, 'cycle', 1, 10**9)
    year = number(v, 'year', 1, 2)
    name = field(v, 'name', 48)
    target=d.one('SELECT duration_years FROM cycles WHERE id=?', (cycle,))
    check(target, 'Ciclo no encontrado.')
    check(year<=target['duration_years'],'El curso no existe en este ciclo.')
    duplicate = d.one('SELECT id FROM cohorts WHERE cycle=? AND year=? AND lower(name)=lower(?)',
                      (cycle, year, name))
    check(not duplicate, 'Ya existe este grupo en el curso seleccionado.')
    group,_,turn=name.partition(' · ');group=group.removeprefix('Grupo ').strip();turn=turn.strip() or 'Mañana'
    gid=named(d,'cycle_groups',cycle,group);tid=named(d,'cycle_turns',cycle,turn)
    ensure_cohorts(d,cycle)
    return {'id':d.one('SELECT id FROM cohorts WHERE cycle=? AND year=? AND group_id=? AND turn_id=? ORDER BY modality',(cycle,year,gid,tid))['id']}

def manage_group(d,v):
    gid=number(v,'id',1,10**9)
    g=d.one('SELECT * FROM cohorts WHERE id=?',(gid,))
    check(g,'Grupo no encontrado.')
    if g.get('group_id'):
        if v.get('delete') is True:
            structure_action(d,dict(cycle=g['cycle'],kind='group',id=g['group_id'],delete=True))
        else:
            name=field(v,'name',48)
            group,_,turn=name.partition(' · ')
            current=d.one('SELECT name FROM cycle_turns WHERE id=?',(g['turn_id'],))
            check(not turn or (current and turn.strip().casefold()==current['name'].casefold()),'Gestiona los turnos por separado.')
            structure_action(d,dict(cycle=g['cycle'],kind='group',id=g['group_id'],name=group))
    else:
        check(v.get('delete') is True,'Actualiza la estructura del grupo primero.')
        remove_cohort(d,gid)
    return {'id':gid}


def manage_room(d,v):
    rid=number(v,'id',1,10**9)
    check(d.one('SELECT id FROM rooms WHERE id=?',(rid,)),'Aula no encontrada.')
    if v.get('delete') is True:
        d.run('DELETE FROM lessons WHERE room=?',(rid,))
        d.run('DELETE FROM rooms WHERE id=?',(rid,))
    else:
        name=' '.join(field(v,'name',80).split())
        unique(d,'rooms','name',name,rid)
        d.run('UPDATE rooms SET name=? WHERE id=?',(name,rid))
    return {'room_id':rid}


def delete_student(d, key):
    # Account, personal data, enrolments, sessions and reset tokens are removed
    # atomically. Shared modules and timetables are not owned by a student.
    user=d.one("SELECT email FROM users WHERE id=? AND role='student'",(key,))
    check(user,'Alumno no encontrado.')
    for bucket in ('login:', 'recover-email:'):
        d.run('DELETE FROM limits WHERE bucket=?',(bucket+user['email'].lower(),))
    d.run("DELETE FROM users WHERE id=? AND role='student'",(key,))


def delete_module(d, key):
    # Lessons have a restrictive FK; enrolments and cycle links cascade.
    # Keep other lessons and their publication state, so students see the
    # updated timetable immediately instead of losing the entire schedule.
    d.run('DELETE FROM lessons WHERE module=?',(key,))
    d.run('DELETE FROM modules WHERE id=?',(key,))


def delete_cycle(d, key, confirmed):
    groups=d.rows('SELECT id FROM cohorts WHERE cycle=?',(key,))
    students=d.rows("""SELECT DISTINCT u.id FROM users u WHERE u.role='student' AND
        (u.cohort IN (SELECT id FROM cohorts WHERE cycle=?) OR EXISTS
        (SELECT 1 FROM student_cohorts sc JOIN cohorts g ON g.id=sc.cohort WHERE sc.student=u.id AND g.cycle=?))""",(key,key))
    modules=d.rows('SELECT module FROM module_cycles WHERE cycle=?',(key,))
    plans=d.rows('SELECT p.id FROM plans p JOIN cohorts g ON p.cohort=g.id WHERE g.cycle=?',(key,))
    check(confirmed or not (students or modules or plans),'Confirma la eliminación del ciclo y sus datos vinculados.')
    # A student with another active registration keeps the same account.
    # If its primary registration disappears, promote a surviving one.
    for student in students:
        uid=student['id']
        remaining=d.rows("""SELECT sc.cohort,sc.repeating FROM student_cohorts sc
            JOIN cohorts g ON g.id=sc.cohort WHERE sc.student=? AND g.cycle<>? ORDER BY sc.cohort""",(uid,key))
        if not remaining:
            delete_student(d,uid)
        else:
            primary=d.one('SELECT cohort FROM users WHERE id=?',(uid,))['cohort']
            home=next((m for m in remaining if m['cohort']==primary),remaining[0])
            d.run('UPDATE users SET cohort=?,repeating=? WHERE id=?',(home['cohort'],home['repeating'],uid))
    for g in groups:
        gid=g['id']
        d.run('DELETE FROM enrollments WHERE cohort=?',(gid,))
        d.run('DELETE FROM student_cohorts WHERE cohort=?',(gid,))
        d.run('DELETE FROM plans WHERE cohort=?',(gid,)) # lessons cascade
    for m in modules:
        mid=m['module']
        if not d.one('SELECT module FROM module_cycles WHERE module=? AND cycle<>?',(mid,key)):
            delete_module(d,mid)
    # Shared links and groups cascade; unrelated teachers/rooms remain reusable.
    d.run('DELETE FROM cycles WHERE id=?',(key,))


def save(d,kind,v):
    table={'cycles':'cycles','modules':'modules','students':'users'}[kind]
    key=v.get('id')
    temporary=None
    notified=False
    if key:
        row=d.one(f'SELECT * FROM {table} WHERE id=?',(key,))
        check(row and (kind!='students' or row['role']=='student'),'Registro no encontrado.')
    if v.get('delete'):
        check(key,'Selecciona un registro.')
        if kind=='students':
            delete_student(d,key)
        elif kind=='modules':
            delete_module(d,key)
        else:
            delete_cycle(d,key,v.get('confirmed') is True)
        return {}
    requirements_before={p['id']:{m['id']:m['weekly'] for m in available(d,p)} for p in d.rows('SELECT * FROM plans WHERE published=1')} if kind in ('cycles','modules') else {}
    values={'name':field(v,'name')}
    if kind in ('cycles','modules'):
        values.update(code=field(v,'code',25).upper(),color=color(v.get('color')))
        if kind=='cycles': unique(d,table,'name',values['name'],key)
        if kind=='modules' and v.get('cycles'):
            for cycle in v['cycles']:
                check(not d.one('SELECT m.id FROM modules m JOIN module_cycles mc ON mc.module=m.id WHERE mc.cycle=? AND lower(m.name)=lower(?) AND m.id<>?',(cycle,values['name'],key or 0)), 'Este módulo ya existe en el ciclo seleccionado.')
        unique(d,table,'code',values['code'],key)
    if kind=='cycles':
        values['category']=field(v,'category')
        if 'duration_years' in v:
            values['duration_years']=number(v,'duration_years',1,2)
        if 'description' in v:
            check(isinstance(v['description'],str) and len(v['description'])<=500,'La descripción admite hasta 500 caracteres.')
            values['description']=v['description'].strip()
        values['abbr']=str(v.get('abbr') or values['code'])[:25].strip().upper()
        check(values['category'] in CATEGORIES,'Categoría no válida.')
        if not key:
            initial_group=field(v,'initial_group',48)
            if initial_group.lower().startswith('grupo '): initial_group=initial_group[6:].strip()
            initial_turn=field(v,'initial_turn',48)
            check(initial_group and initial_group.lower()!='grupo' and '·' not in initial_group and '·' not in initial_turn,'Introduce un grupo y un turno independientes.')
    elif kind=='modules':
        if 'teacher_name' in v:
            name=person_name(' '.join(field(v,'teacher_name').split()))
            teacher=d.one('SELECT id FROM teachers WHERE lower(name)=lower(?) ORDER BY id LIMIT 1',(name,))
            teacher_id=teacher['id'] if teacher else d.insert('teachers',{'name':name})
        elif v.get('teacher'):
            teacher_id=number(v,'teacher',1,10**9)
            check(d.one('SELECT id FROM teachers WHERE id=?',(teacher_id,)),'Profesor no válido.')
        else:
            teacher_id=row['teacher'] if key else None
        if key and teacher_id is not None:
            from teaching import assignments
            owner=next(iter(assignments(d,key)),None)
            check(not owner or owner['id']==teacher_id,'El módulo ya tiene un profesor asignado. Desvincúlalo desde Profesores antes de asignar otro.')
        values.update(year=number(v,'year',1,2),weekly=number(v,'weekly',1,40),teacher=teacher_id)
        check(v.get('cycles'),'Selecciona al menos un ciclo.')
    else:
        values['name']=person_name(values['name'])
        dni=field(v,'dni',9).upper()
        check(re.fullmatch(r'\d{8}[A-Z]',dni) and 'TRWAGMYFPDXBNJZSQVHLCKE'[int(dni[:8])%23]==dni[-1],'El DNI no es válido.')
        email=field(v,'email',254).lower()
        check(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email),'El correo no es válido.')
        for col,val in [('email',email),('dni',dni)]: unique(d,'users',col,val,key)
        first=field(v,'first_surname' if 'first_surname' in v else 'surname')
        second=v.get('second_surname','')
        check(isinstance(second,str) and len(second.strip())<=120,'Revisa el segundo apellido.')
        if 'first_surname' in v:
            check(all(ch.isalpha() or ch in " -'’" for ch in first),'Introduce un apellido válido.')
            check(all(ch.isalpha() or ch in " -'’" for ch in second),'Introduce un apellido válido o déjalo vacío.')
        memberships=v.get('memberships')
        if memberships is None:
            memberships=[{'cohort':number(v,'cohort',1,10**9),'repeating':v.get('repeating') is True}]
            # Preserve secondary registrations for older single-cohort clients.
            if key and row['cohort']==int(v.get('cohort') or 0):
                memberships+= [dict(cohort=x['cohort'],repeating=bool(x['repeating'])) for x in d.rows('SELECT * FROM student_cohorts WHERE student=? AND cohort<>?',(key,row['cohort']))]
        check(isinstance(memberships,list) and memberships,'Selecciona al menos un ciclo y grupo.')
        homes={}
        for item in memberships:
            gid=number(item,'cohort',1,10**9)
            group=d.one('SELECT * FROM cohorts WHERE id=?',(gid,))
            check(group and group['cycle'] not in homes,'Selecciona un grupo válido por cada ciclo.')
            homes[group['cycle']]={**group,'repeating':int(group['year']==2 and item.get('repeating') is True)}
        home=next(iter(homes.values()))
        values.update(surname=' '.join(filter(None,[first,second.strip()])),first_surname=first,
                      second_surname=second.strip(),email=email,dni=dni,cohort=home['id'],repeating=home['repeating'])
        if not key:
            temporary=temporary_password()
            values.update(password=password(temporary),role='student',first_access=1)
    new=not key
    if key:
        cols=','.join(f'{k}=?' for k in values)
        d.run(f'UPDATE {table} SET {cols} WHERE id=?',(*values.values(),key))
    else: key=d.insert(table,values)
    if kind=='modules' and ('teacher_name' in v or v.get('teacher')):
        d.run('INSERT INTO teacher_modules VALUES (?,?) ON CONFLICT DO NOTHING',(values['teacher'],key))
    if kind=='students':
        chosen=v.get('enrollments',[])
        wanted=set()
        for e in chosen:
            m,g=number(e,'module',1,10**9),number(e,'cohort',1,10**9)
            check((m,g) not in wanted,'Módulo repetido.')
            wanted.add((m,g))
            target=d.one('SELECT * FROM cohorts WHERE id=?',(g,))
            membership=homes.get(target['cycle']) if target else None
            check(membership and (g==membership['id'] or (membership['repeating'] and target['year']==1 and target.get('group_id')==membership.get('group_id') and target.get('turn_id')==membership.get('turn_id') and target.get('modality')==membership.get('modality'))),
                  'Selecciona módulos del curso o pendientes de primero del mismo ciclo.')
            check(d.one('SELECT m.id FROM modules m JOIN module_cycles mc ON mc.module=m.id JOIN cohorts g ON g.cycle=mc.cycle AND g.year=mc.year WHERE m.id=? AND g.id=?',(m,g)),'Grupo de matrícula incompatible.')
            d.run('INSERT INTO enrollments(student,module,cohort) VALUES (?,?,?) ON CONFLICT(student,module,cohort) DO NOTHING',(key,m,g))
        for e in d.rows('SELECT module,cohort FROM enrollments WHERE student=?',(key,)):
            if (e['module'],e['cohort']) not in wanted:
                # Legacy clients cannot edit secondary enrolments; retain them.
                target=d.one('SELECT cycle FROM cohorts WHERE id=?',(e['cohort'],))
                if 'memberships' not in v and not new and row['cohort']==home['id'] and target['cycle']!=home['cycle']: continue
                d.run('DELETE FROM enrollments WHERE student=? AND module=? AND cohort=?',(key,e['module'],e['cohort']))
        d.run('DELETE FROM student_cohorts WHERE student=?',(key,))
        for g in homes.values():
            d.run('INSERT INTO student_cohorts(student,cohort,repeating) VALUES (?,?,?)',(key,g['id'],g['repeating']))
        if new or row['email']!=values['email']:
            if not new:
                temporary=temporary_password()
                d.run('UPDATE users SET password=?,first_access=1 WHERE id=?',(password(temporary),key))
                d.run('DELETE FROM sessions WHERE uid=?',(key,))
            # New accounts are always notified: the temporary password is only sent by email.
            reset_link(d,dict(id=key,email=values['email']),True,temporary=temporary)
            notified=True
    else:
        if kind=='cycles':
            duration=d.one('SELECT duration_years FROM cycles WHERE id=?',(key,))['duration_years']
            if new:
                named(d,'cycle_groups',key,initial_group)
                named(d,'cycle_turns',key,initial_turn)
                set_modalities(d,key,v.get('modalities',['Presencial']))
            else:
                for year in range(1,duration+1):
                    if year>row['duration_years'] and not d.one('SELECT id FROM cohorts WHERE cycle=? AND year=?',(key,year)):
                        ensure_cohorts(d,key)
                for g in d.rows('SELECT id FROM cohorts WHERE cycle=? AND year>?',(key,duration)):
                    remove_cohort(d,g['id'])
        if kind=='cycles' and not new and 'modalities' in v: set_modalities(d,key,v['modalities'])
        col,other,items=('cycle','module','modules') if kind=='cycles' else ('module','cycle','cycles')
        old_links={l[other]:l['year'] for l in d.rows(f'SELECT * FROM module_cycles WHERE {col}=?',(key,))}
        years=v.get('association_years',{})
        check(isinstance(years,dict),'Cursos de asociación no válidos.')
        affected={l['cycle'] for l in d.rows(f'SELECT * FROM module_cycles WHERE {col}=?',(key,))}
        d.run(f'DELETE FROM module_cycles WHERE {col}=?',(key,))
        for i in set(v.get(items,[])):
            mid,cid=(i,key) if kind=='cycles' else (key,i)
            module=d.one('SELECT year FROM modules WHERE id=?',(mid,))
            cycle=d.one('SELECT duration_years FROM cycles WHERE id=?',(cid,))
            check(module and cycle,'Asociación no válida.')
            year=number({'year':years.get(str(i),old_links.get(i,module['year']))},'year',1,cycle['duration_years'])
            d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?)',(mid,cid,year))
            affected.add(cid)
        # Invalid enrolments and sessions are dependent on the removed cycle/year link.
        # Preserve accounts and memberships, as well as compatible links in other cycles.
        enrol_scope='cohort IN (SELECT id FROM cohorts WHERE cycle=?)' if kind=='cycles' else 'module=?'
        lesson_scope='plan IN (SELECT p.id FROM plans p JOIN cohorts g ON g.id=p.cohort WHERE g.cycle=?)' if kind=='cycles' else 'module=?'
        d.run(f"""DELETE FROM enrollments WHERE {enrol_scope} AND NOT EXISTS (SELECT 1 FROM cohorts g JOIN module_cycles mc ON mc.cycle=g.cycle AND mc.year=g.year WHERE g.id=enrollments.cohort AND mc.module=enrollments.module)""",(key,))
        d.run(f"""DELETE FROM lessons WHERE {lesson_scope} AND NOT EXISTS (SELECT 1 FROM plans p JOIN cohorts g ON g.id=p.cohort JOIN module_cycles mc ON mc.cycle=g.cycle AND mc.year=g.year WHERE p.id=lessons.plan AND mc.module=lessons.module)""",(key,))
        if kind=='modules' and not new:
            # A weekly quota change alone does not identify which lesson should be deleted.
            for count in d.rows('SELECT count(*) AS n FROM lessons WHERE module=? GROUP BY plan',(key,)):
                check(count['n']<=values['weekly'],'El módulo tiene más sesiones asignadas que las sesiones semanales indicadas. Elimina las sesiones sobrantes del horario.')
            for l in d.rows('SELECT * FROM lessons WHERE module=?',(key,)):
                plan=d.one('SELECT * FROM plans WHERE id=?',(l['plan'],))
                err,_=conflicts(d,plan,key,l['day'],l['room'],[l['slot']],[l['id']],teacher=l.get('teacher'))
                check(not err,err)
        # Catalog metadata does not change the timetable. Invalidate only plans
        # whose required sessions no longer match their assigned sessions.
        for cid in affected:
            for plan in d.rows('SELECT p.* FROM plans p JOIN cohorts g ON g.id=p.cohort WHERE g.cycle=? AND p.published=1',(cid,)):
                expected={m['id']:m['weekly'] for m in available(d,plan)}
                actual={m['module']:m['n'] for m in d.rows('SELECT module,count(*) AS n FROM lessons WHERE plan=? GROUP BY module',(plan['id'],))}
                if expected!=requirements_before.get(plan['id']) and expected!=actual: d.run('UPDATE plans SET published=0 WHERE id=?',(plan['id'],))
    return {'id':key,'notified':notified} if kind=='students' else {'id':key}
