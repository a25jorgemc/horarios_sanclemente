"""Independent cycle groups, shifts and delivery modes; stable cohort IDs."""
from security import check

MODALITIES=('Presencial','A distancia')

def named(d,table,cycle,name):
    row=d.one(f'SELECT id FROM {table} WHERE cycle=? AND lower(name)=lower(?)',(cycle,name))
    return row['id'] if row else d.insert(table,dict(cycle=cycle,name=name))

def ensure_cohorts(d,cycle):
    c=d.one('SELECT * FROM cycles WHERE id=?',(cycle,))
    if not c: return
    for year in range(1,c['duration_years']+1):
        for g in d.rows('SELECT * FROM cycle_groups WHERE cycle=?',(cycle,)):
            for t in d.rows('SELECT * FROM cycle_turns WHERE cycle=?',(cycle,)):
                for m in d.rows('SELECT modality FROM cycle_modalities WHERE cycle=?',(cycle,)):
                    mode=m['modality']
                    if d.one('SELECT id FROM cohorts WHERE cycle=? AND year=? AND group_id=? AND turn_id=? AND modality=?',(cycle,year,g['id'],t['id'],mode)): continue
                    label=g['name']+' · '+t['name']+(' · '+mode if mode!='Presencial' else '')
                    d.insert('cohorts',dict(cycle=cycle,year=year,name=label,group_id=g['id'],turn_id=t['id'],modality=mode))

def normalize_structure(d):
    # Only import legacy rows; never regenerate definitions deleted by an administrator.
    for c in d.rows('SELECT id FROM cycles'):
        cid=c['id']
        if not d.one('SELECT cycle FROM cycle_modalities WHERE cycle=?',(cid,)):
            d.run('INSERT INTO cycle_modalities VALUES (?,?)',(cid,'Presencial'))
    for g in d.rows('SELECT * FROM cohorts WHERE group_id IS NULL OR turn_id IS NULL ORDER BY id'):
        parts=g['name'].split(' · ',1)
        group=parts[0].removeprefix('Grupo ').strip() or 'A'
        turn=parts[1].strip() if len(parts)>1 else 'Mañana'
        gid=named(d,'cycle_groups',g['cycle'],group);tid=named(d,'cycle_turns',g['cycle'],turn)
        d.run('UPDATE cohorts SET group_id=?,turn_id=? WHERE id=?',(gid,tid,g['id']))
    for c in d.rows('SELECT id FROM cycles'):ensure_cohorts(d,c['id'])
    for t in d.rows("SELECT id,name FROM teachers WHERE given_name=''"):
        name,_,surname=t['name'].partition(' ')
        d.run('UPDATE teachers SET given_name=?,first_surname=? WHERE id=?',(name,surname,t['id']))
    d.run('INSERT INTO teacher_modules(teacher,module) SELECT teacher,id FROM modules WHERE teacher IS NOT NULL ON CONFLICT DO NOTHING')
    d.run('UPDATE lessons SET teacher=(SELECT teacher FROM modules WHERE id=lessons.module) WHERE teacher IS NULL')

def unused(d,gid):
    return not any(d.one(sql,(gid,)) for sql in ('SELECT id FROM users WHERE cohort=?','SELECT student FROM student_cohorts WHERE cohort=?','SELECT student FROM enrollments WHERE cohort=?'))

def remove_cohort(d,gid):
    check(unused(d,gid),'Hay alumnos matriculados en este grupo. Cambia su matrícula antes de eliminarlo.')
    d.run('DELETE FROM plans WHERE cohort=?',(gid,));d.run('DELETE FROM cohorts WHERE id=?',(gid,))

def set_modalities(d,cycle,values):
    check(isinstance(values,list) and values and all(x in MODALITIES for x in values),'Selecciona al menos una modalidad válida.')
    for mode in set(values):d.run('INSERT INTO cycle_modalities VALUES (?,?) ON CONFLICT DO NOTHING',(cycle,mode))
    ensure_cohorts(d,cycle)
    for old in d.rows('SELECT modality FROM cycle_modalities WHERE cycle=?',(cycle,)):
        if old['modality'] in values:continue
        for g in d.rows('SELECT * FROM cohorts WHERE cycle=? AND modality=?',(cycle,old['modality'])):
            check(unused(d,g['id']),'Hay alumnos matriculados en esta modalidad. Cambia su matrícula antes de eliminarla.')
            plan=d.one('SELECT id FROM plans WHERE cohort=?',(g['id'],))
            if plan:
                other=next((x for x in d.rows('SELECT id,modality FROM cohorts WHERE cycle=? AND year=? AND group_id=? AND turn_id=? AND id<>? ORDER BY id',(cycle,g['year'],g['group_id'],g['turn_id'],g['id'])) if x['modality'] in values and not d.one('SELECT id FROM plans WHERE cohort=?',(x['id'],))),None)
                if other:d.run('UPDATE plans SET cohort=? WHERE id=?',(other['id'],g['id']))
            remove_cohort(d,g['id'])
        d.run('DELETE FROM cycle_modalities WHERE cycle=? AND modality=?',(cycle,old['modality']))
    for mode in set(values):d.run('INSERT INTO cycle_modalities VALUES (?,?) ON CONFLICT DO NOTHING',(cycle,mode))
    ensure_cohorts(d,cycle)

def structure_action(d,v):
    from catalog import field
    from scheduling import number
    kind=v.get('kind');check(kind in ('group','turn'),'Tipo no válido.')
    table,col=('cycle_groups','group_id') if kind=='group' else ('cycle_turns','turn_id')
    cycle=number(v,'cycle',1,10**9);check(d.one('SELECT id FROM cycles WHERE id=?',(cycle,)),'Ciclo no encontrado.')
    key=v.get('id');old=d.one(f'SELECT * FROM {table} WHERE id=? AND cycle=?',(key,cycle)) if key else None
    if key:check(old,'Elemento no encontrado.')
    if v.get('delete') is True:
        check(old,'Selecciona un elemento.')
        for g in d.rows(f'SELECT id FROM cohorts WHERE {col}=?',(key,)):remove_cohort(d,g['id'])
        d.run(f'DELETE FROM {table} WHERE id=?',(key,))
    else:
        name=field(v,'name',48)
        if kind=='group':name=name.removeprefix('Grupo ').strip()
        check(name and ' · ' not in name,'Introduce un nombre independiente, sin combinar grupo y turno.')
        check(not d.one(f'SELECT id FROM {table} WHERE cycle=? AND lower(name)=lower(?) AND id<>?',(cycle,name,key or 0)),'Ya existe ese nombre.')
        if old:
            d.run(f'UPDATE {table} SET name=? WHERE id=?',(name,key))
            for g in d.rows(f'''SELECT c.id,c.modality,g.name AS group_name,t.name AS turn_name FROM cohorts c JOIN cycle_groups g ON g.id=c.group_id JOIN cycle_turns t ON t.id=c.turn_id WHERE c.{col}=?''',(key,)):
                label=g['group_name']+' · '+g['turn_name']+(' · '+g['modality'] if g['modality']!='Presencial' else '')
                d.run('UPDATE cohorts SET name=? WHERE id=?',(label,g['id']))
        else:key=d.insert(table,dict(cycle=cycle,name=name))
        ensure_cohorts(d,cycle)
    return {'id':key}
