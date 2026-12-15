import json
from security import check, Problem

DAYS=('lunes','martes','miércoles','jueves','viernes')
CHOICES={'module':'un módulo','teacher':'un profesor','room':'un aula','day':'un día','cohort':'un grupo','cycle':'un ciclo','plan':'un horario','year':'un curso','from_teacher':'el profesor actual','break':'un recreo','slot':'una franja','after_slot':'una posición para el recreo','after_slot2':'una posición para el segundo recreo','id':'un registro'}
QUANTITIES={'weekly':'Las sesiones semanales deben ser un número','duration_years':'La duración del ciclo debe ser un número de cursos','start':'La hora de inicio debe ser un minuto del día','duration':'La duración de la franja debe ser un número de minutos','pause':'La duración del recreo debe ser un número de minutos','pause2':'La duración del segundo recreo debe ser un número de minutos','slots':'Las franjas al día deben ser un número','time':'La hora del recreo debe ser un minuto del día'}

def number(v,key,lo,hi,label=None):
    """Validate an integer and name the affected field in the error."""
    problem=f'Selecciona {CHOICES[key]} de la lista.' if key in CHOICES and not label else f"{label or QUANTITIES.get(key,'El valor debe ser un número')} entre {lo} y {hi}."
    try: result=int(v[key])
    except (KeyError,ValueError,TypeError): raise Problem(problem)
    check(lo<=result<=hi,problem)
    return result

def day_overrides(p, key):
    value=p.get(key,{})
    return json.loads(value) if isinstance(value,str) else value

def recess_records(p):
    out=[]
    for i,key,position in [(1,'pause','after_slot'),(2,'pause2','after_slot2')]:
        if p.get(key,0):
            out.append(dict(key=i,pos=p.get(position,5),duration=p[key],days=day_overrides(p,key+'_days'),positions=day_overrides(p,key+'_positions')))
    extra=p.get('extra_recesses',[])
    out.extend(json.loads(extra) if isinstance(extra,str) else extra)
    return out

def break_position(b,day):
    return b['positions'].get(str(day),b['pos'])

def breaks_for(p, day=None):
    return sorted((pos,b['days'].get(str(day),b['duration'])) for b in recess_records(p) if (pos:=break_position(b,day)) is not None)

def pack_recesses(p,records):
    values=dict(p)
    for i,k,f in [(1,'pause','after_slot'),(2,'pause2','after_slot2')]:
        b=next((x for x in records if x['key']==i),None)
        values.update({k:b['duration'] if b else 0,f:b['pos'] if b else min(3 if i==1 else 5,p['slots']),k+'_days':b['days'] if b else {},k+'_positions':b['positions'] if b else {}})
    values['extra_recesses']=[b for b in records if b['key']>2]
    return values

def recess_intervals(p,day=None):
    delay=0
    for pos,duration in breaks_for(p,day):
        if duration:
            a=p['start']+p['duration']*pos+delay
            yield a,a+duration
            delay+=duration

def interval(p,slot,day=None):
    start=p['start']+p['duration']*slot+sum(duration for pos,duration in breaks_for(p,day) if slot>=pos)
    return start,start+p['duration']

def clock(n): return f'{n//60:02d}:{n%60:02d}'

def sessions(d):
    return d.rows('''SELECT l.id,l.plan,l.module,l.room,l.day,l.slot,COALESCE(l.teacher,m.teacher) AS teacher,p.cohort,p.start,p.duration,p.pause,p.after_slot,p.pause2,p.after_slot2,p.pause_days,p.pause2_days,p.pause_positions,p.pause2_positions,p.extra_recesses,p.published,
        m.name,m.code,m.color,r.name AS room_name,t.name AS teacher_name FROM lessons l
        JOIN plans p ON p.id=l.plan JOIN modules m ON m.id=l.module JOIN rooms r ON r.id=l.room LEFT JOIN teachers t ON t.id=COALESCE(l.teacher,m.teacher)''')

def timetable_groups(d):
    """The modality belongs to enrolment, not to the timetable identity."""
    groups={}
    for g in d.rows('SELECT id,cycle,year,group_id,turn_id FROM cohorts ORDER BY id'):
        key=(g['cycle'],g['year'],g['group_id'],g['turn_id']) if g['group_id'] is not None and g['turn_id'] is not None else ('legacy',g['id'])
        groups.setdefault(key,[]).append(g['id'])
    return {gid:tuple(ids) for ids in groups.values() for gid in ids}

def shared_plan_index(d, groups=None):
    """Prefer the existing published plan, then the oldest. Keep legacy duplicates intact."""
    groups=groups if groups is not None else timetable_groups(d)
    plans={}
    for p in d.rows('SELECT p.*,CASE WHEN q.plan IS NULL THEN 0 ELSE 1 END AS has_publication FROM plans p LEFT JOIN published_plans q ON q.plan=p.id ORDER BY CASE WHEN q.plan IS NULL THEN 0 ELSE 1 END DESC,p.published DESC,p.id'):
        plans.setdefault(groups.get(p['cohort'],(p['cohort'],)),[]).append(p)
    return plans

def shared_plan(d,cohort,*,write=False):
    groups=timetable_groups(d)
    ids=groups.get(cohort)
    check(ids,'Grupo no válido.')
    plans=shared_plan_index(d,groups).get(ids,[])
    if write:
        check(len(plans)<=1,'Existen dos horarios anteriores para este grupo y turno. Deben revisarse antes de editar el horario compartido; no se ha eliminado ningún dato.')
    return (plans[0]['cohort'],plans[0]) if plans else (ids[0],None)

def conflict_group_label(d,cohort):
    g=d.one('''SELECT c.year,c.name,cy.abbr,cy.code,cg.name AS group_name,ct.name AS turn_name
        FROM cohorts c JOIN cycles cy ON cy.id=c.cycle
        LEFT JOIN cycle_groups cg ON cg.id=c.group_id LEFT JOIN cycle_turns ct ON ct.id=c.turn_id WHERE c.id=?''',(cohort,))
    if not g: return 'otro grupo'
    suffix='Grupo '+g['group_name']+' · '+g['turn_name'] if g['group_name'] and g['turn_name'] else g['name']
    return f"{g['abbr'] or g['code']} · {g['year']}º · {suffix}"

def conflicts(d,p,m,day,room,slots,ignore=(),*,warn_students=True,teacher=None,detail=False):
    if teacher is None: teacher=d.one('SELECT teacher FROM modules WHERE id=?',(m,))['teacher']
    warnings=set()
    groups=timetable_groups(d)
    own=groups.get(p['cohort'],(p['cohort'],))
    for other in sessions(d):
        if other['id'] in ignore or day!=other['day']: continue
        a,b=interval(other,other['slot'],day)
        if not any(start<b and a<end for start,end in (interval(p,k,day) for k in slots)): continue
        other_group=groups.get(other['cohort'],(other['cohort'],))
        for clash,msg in [(own==other_group,'El grupo tiene otra sesión.'),(room==other['room'],'El aula está ocupada.'),(teacher is not None and teacher==other['teacher'],'El profesor está ocupado.')]:
            if clash:
                if detail and msg=='El aula está ocupada.': msg='El aula está ocupada por '+conflict_group_label(d,other['cohort'])+'.'
                elif detail and msg=='El profesor está ocupado.': msg='El profesor está ocupado en '+conflict_group_label(d,other['cohort'])+'.'
                return msg,[]
        if not warn_students: continue
        marks=lambda ids:','.join('?' for _ in ids)
        shared=d.one(f'''SELECT x.student FROM enrollments x JOIN enrollments y ON x.student=y.student
            WHERE x.module=? AND x.cohort IN ({marks(own)}) AND y.module=? AND y.cohort IN ({marks(other_group)}) LIMIT 1''',(m,*own,other['module'],*other_group))
        if shared: warnings.add('Hay alumnado con doble matrícula que tiene otra sesión a esta hora.')
    return None,sorted(warnings)

def available(d,p):
    return d.rows('''SELECT m.id,m.name,m.code,mc.year,m.weekly,m.teacher,m.color FROM modules m JOIN module_cycles mc ON mc.module=m.id
        JOIN cohorts g ON g.cycle=mc.cycle AND g.year=mc.year WHERE g.id=? ORDER BY m.name''',(p['cohort'],))

def publication_complete(d,p):
    expected={m['id']:m['weekly'] for m in available(d,p)}
    actual={r['module']:r['n'] for r in d.rows('SELECT module,count(*) AS n FROM lessons WHERE plan=? GROUP BY module',(p['id'],))}
    return bool(expected) and expected==actual

TIMING_KEYS=('start','duration','pause','slots','after_slot','pause2','after_slot2','pause_days','pause2_days','pause_positions','pause2_positions','extra_recesses')

def publication_timing(p):
    return {k:p[k] for k in TIMING_KEYS}

def publication_rows(d):
    # The published version is independent of working lessons. Catalogue names
    # and colours remain live; resource identifiers are protected by foreign keys.
    return [{**json.loads(r.pop('timing')),**r} for r in d.rows("""SELECT l.lesson_id AS id,l.plan,l.module,l.room,l.day,l.slot,l.teacher,p.cohort,q.timing,
        m.name,m.code,m.color,r.name AS room_name,t.name AS teacher_name
        FROM published_lessons l JOIN published_plans q ON q.plan=l.plan JOIN plans p ON p.id=l.plan
        JOIN modules m ON m.id=l.module JOIN rooms r ON r.id=l.room JOIN teachers t ON t.id=l.teacher""")]

def store_publication(d,p,*,validate=True):
    check(publication_complete(d,p),'Completa las sesiones semanales de cada módulo antes de publicar.')
    rows=[l for l in sessions(d) if l['plan']==p['id']]
    check(all(l['teacher'] is not None for l in rows),'Hay sesiones sin profesor asignado.')
    if validate:
        groups=timetable_groups(d); own=groups.get(p['cohort'],(p['cohort'],))
        others=[l for l in publication_rows(d) if l['plan']!=p['id']]
        for l in rows:
            a,b=interval(l,l['slot'],l['day'])
            for other in others:
                if l['day']!=other['day']:continue
                c,e=interval(other,other['slot'],other['day'])
                if a<e and c<b and (l['teacher']==other['teacher'] or l['room']==other['room'] or own==groups.get(other['cohort'],(other['cohort'],))):
                    raise Problem('La publicación coincide con otro horario publicado. Actualiza primero el horario que ocupa ese profesor, aula o grupo.')
    d.run('DELETE FROM published_plans WHERE plan=?',(p['id'],))
    d.run('INSERT INTO published_plans(plan,timing,lesson_count) VALUES (?,?,?)',(p['id'],json.dumps(publication_timing(p),sort_keys=True),len(rows)))
    for l in rows:
        d.run('INSERT INTO published_lessons(plan,lesson_id,module,room,teacher,day,slot) VALUES (?,?,?,?,?,?,?)',(p['id'],l['id'],l['module'],l['room'],l['teacher'],l['day'],l['slot']))
    d.run('UPDATE plans SET published=1 WHERE id=?',(p['id'],))

def reconcile_publication(d):
    # Revoking a resource or an academic association can make the old version
    # impossible to deliver. Revoke that snapshot, not other valid publications.
    invalid=[]
    for q in d.rows('SELECT * FROM published_plans'):
        rows=d.rows('''SELECT l.*,m.teacher AS current_teacher FROM published_lessons l JOIN modules m ON m.id=l.module
            JOIN plans p ON p.id=l.plan JOIN cohorts g ON g.id=p.cohort
            JOIN module_cycles mc ON mc.module=l.module AND mc.cycle=g.cycle AND mc.year=g.year
            WHERE l.plan=?''',(q['plan'],))
        if len(rows)!=q['lesson_count'] or any(l['teacher']!=l['current_teacher'] for l in rows):
            d.run('DELETE FROM published_plans WHERE plan=?',(q['plan'],))
            d.run('UPDATE plans SET published=0 WHERE id=?',(q['plan'],));invalid.append(q['plan'])
    for p in d.rows('SELECT * FROM plans WHERE published=1'):
        if not publication_complete(d,p):
            d.run('UPDATE plans SET published=0 WHERE id=?',(p['id'],));invalid.append(p['id'])
        elif not d.one('SELECT plan FROM published_plans WHERE plan=?',(p['id'],)):
            # Migration / legacy data: retain only genuinely complete plans.
            if all(l['teacher'] is not None for l in sessions(d) if l['plan']==p['id']):store_publication(d,p,validate=False)
            else:d.run('UPDATE plans SET published=0 WHERE id=?',(p['id'],));invalid.append(p['id'])
    return invalid

def initial_slots(group):
    return dict(start=900 if 'tarde' in group['name'].lower() else 525,
                duration=50, pause=30, slots=6, after_slot=3,pause2=0,after_slot2=5)

def plan_action(d,action,v):
    if action=='settings':
        cohort=number(v,'cohort',1,10**9)
        cohort,old=shared_plan(d,cohort,write=True)
        vals={k:number(v,k,*bounds) for k,bounds in {'start':(0,1439),'duration':(10,180),'pause':(0,60),'slots':(1,12),'after_slot':(0,12)}.items()}
        vals.update(pause2=number({'pause2':v.get('pause2',(old or {}).get('pause2',0))},'pause2',0,60),after_slot2=number({'after_slot2':v.get('after_slot2',(old or {}).get('after_slot2',5))},'after_slot2',0,12))
        check(vals['after_slot']<=vals['slots'] and (not vals['pause2'] or vals['after_slot2']<=vals['slots']) and vals['start']+vals['duration']*vals['slots']+vals['pause']+vals['pause2']<=1440,'Las franjas superan los límites del día.')
        check(all(value==0 or value>=5 for value in (vals['pause'],vals['pause2'])),'La duración mínima de un recreo es de 5 minutos.')
        check(not (vals['pause'] and vals['pause2'] and vals['after_slot']==vals['after_slot2']),'Los dos recreos deben estar en franjas distintas.')
        for key in ('pause','pause2'):
            raw=v.get(key+'_days',(old or {}).get(key+'_days',{}))
            if isinstance(raw,str):
                try:raw=json.loads(raw)
                except ValueError:raise Problem('Duración personalizada no válida.')
            check(isinstance(raw,dict) and all(k in ('0','1','2','3','4') and type(n) is int and 5<=n<=60 for k,n in raw.items()),'Cada duración personalizada debe estar entre 5 y 60 minutos.')
            vals[key+'_days']=json.dumps(raw if vals[key] else {},sort_keys=True)
        for key in ('pause','pause2'):
            raw=v.get(key+'_positions',(old or {}).get(key+'_positions',{}))
            if isinstance(raw,str):
                try:raw=json.loads(raw)
                except ValueError:raise Problem('Posición personalizada no válida.')
            check(isinstance(raw,dict) and all(k in ('0','1','2','3','4') and (n is None or type(n) is int and 0<=n<=vals['slots']) for k,n in raw.items()),'Posición personalizada no válida.')
            vals[key+'_positions']=json.dumps(raw if vals[key] else {},sort_keys=True)
        raw=v.get('extra_recesses',(old or {}).get('extra_recesses',[]))
        if isinstance(raw,str):
            try: raw=json.loads(raw)
            except ValueError: raise Problem('Recreos no válidos.')
        check(isinstance(raw,list),'Recreos no válidos.')
        extra=[]; keys=set()
        for b in raw:
            check(isinstance(b,dict) and type(b.get('key')) is int and b['key']>2 and b['key'] not in keys,'Identificador de recreo no válido.')
            check(type(b.get('pos')) is int and 0<=b['pos']<=vals['slots'] and type(b.get('duration')) is int and 5<=b['duration']<=60,'Posición o duración del recreo no válida.')
            durations=b.get('days',{}); positions=b.get('positions',{})
            check(isinstance(durations,dict) and all(k in ('0','1','2','3','4') and type(n) is int and 5<=n<=60 for k,n in durations.items()),'Cada duración personalizada debe estar entre 5 y 60 minutos.')
            check(isinstance(positions,dict) and all(k in ('0','1','2','3','4') and (n is None or type(n) is int and 0<=n<=vals['slots']) for k,n in positions.items()),'Posición personalizada no válida.')
            extra.append(dict(key=b['key'],pos=b['pos'],duration=b['duration'],days=durations,positions=positions));keys.add(b['key'])
        vals['extra_recesses']=json.dumps(extra,sort_keys=True)
        general=breaks_for(vals)
        check(len({pos for pos,_ in general})==len(general),'Los recreos deben estar en posiciones distintas.')
        check(vals['start']+vals['duration']*vals['slots']+sum(n for _,n in general)<=1440,'Las franjas superan los límites del día.')
        for day in range(5):
            rests=breaks_for(vals,day)
            check(len({pos for pos,_ in rests})==len(rests),'Los recreos deben estar en franjas distintas cada día.')
            check(vals['start']+vals['duration']*vals['slots']+sum(n for _,n in rests)<=1440,'Las franjas superan los límites del día.')
        if old:
            d.run('UPDATE plans SET start=?,duration=?,pause=?,slots=?,after_slot=?,pause2=?,after_slot2=?,pause_days=?,pause2_days=?,pause_positions=?,pause2_positions=?,extra_recesses=?,published=0 WHERE id=?',(*vals.values(),old['id']))
            new={**old,**vals}
            for l in d.rows('SELECT * FROM lessons WHERE plan=? ORDER BY day,slot',(old['id'],)):
                check(l['slot']<vals['slots'],'Hay sesiones fuera del nuevo horario.')
                # Sessions that keep their time cannot cause a new conflict. Editing the
                # recess of one day must not be blocked by the other days.
                a,b=interval(new,l['slot'],l['day'])
                if (a,b)==interval(old,l['slot'],l['day']): continue
                # Timing changes preserve student overlap information without asking for confirmation.
                err,_=conflicts(d,new,l['module'],l['day'],l['room'],[l['slot']],[l['id']],warn_students=False,teacher=l.get('teacher'),detail=True)
                if err:
                    module=d.one('SELECT code FROM modules WHERE id=?',(l['module'],))['code']
                    room=d.one('SELECT name FROM rooms WHERE id=?',(l['room'],))['name']
                    raise Problem(f"No se ha guardado el cambio: el {DAYS[l['day']]}, la sesión de {module} ({room}) pasaría a ser de {clock(a)} a {clock(b)}. {err} Elige otra duración u otra hora, o mueve antes esa sesión.")
        else: d.insert('plans',dict(cohort=cohort,**vals))
        return {}
    if action in ('suggest','lesson') and not v.get('plan'):
        group=d.one('SELECT * FROM cohorts WHERE id=?',(number(v,'cohort',1,10**9),))
        check(group,'Grupo no válido.')
        cid,existing=shared_plan(d,group['id'],write=True)
        check(not existing,'Ya existe un horario compartido para este grupo. Actualiza la página.')
        group=d.one('SELECT * FROM cohorts WHERE id=?',(cid,))
        p=dict(id=None,cohort=cid,**initial_slots(group))
    else:
        p=d.one('SELECT * FROM plans WHERE id=?',(number(v,'plan',1,10**9),))
    check(p,'Horario no encontrado.')
    if p.get('id'):
        shared_plan(d,p['cohort'],write=True)
    if action=='moveLessons':
        # Move the entire visual block, preserving each lesson's ID, room and teacher.
        ids=v.get('ids')
        check(isinstance(ids,list) and 1<=len(ids)<=p['slots'] and all(type(x) is int and x>0 for x in ids) and len(set(ids))==len(ids),'Sesiones no válidas.')
        lessons=sorted((l for l in d.rows('SELECT * FROM lessons WHERE plan=?',(p['id'],)) if l['id'] in ids),key=lambda l:l['slot'])
        check(len(lessons)==len(ids),'Sesiones no encontradas en este horario.')
        first=lessons[0]
        check(all(l['day']==first['day'] and l['module']==first['module'] and l['teacher']==first['teacher'] and l['slot']==first['slot']+i for i,l in enumerate(lessons)) and all(interval(p,a['slot'],a['day'])[1]==interval(p,b['slot'],b['day'])[0] for a,b in zip(lessons,lessons[1:])), 'Selecciona un bloque de sesiones consecutivas.')
        day=number(v,'day',0,4)
        slot=number(v,'slot',-p['slots'],p['slots']*2)
        def rejected(reason): return {'moved':False,'reason':reason}
        if slot<0 or slot+len(lessons)>p['slots']: return rejected('No hay espacio para todo el bloque.')
        if day==first['day'] and slot==first['slot']: return {'moved':False}
        if any(interval(p,i,day)[1]!=interval(p,i+1,day)[0] for i in range(slot,slot+len(lessons)-1)): return rejected('El bloque no puede atravesar un recreo.')
        for i,l in enumerate(lessons):
            err,w=conflicts(d,p,l['module'],day,l['room'],[slot+i],ids,teacher=l['teacher'],detail=True)
            if err: return rejected(err)
            if w: return rejected('Coincidencia de alumnado. Usa Editar sesión para revisar el aviso.')
        # The unique plan/day/slot constraint also holds for overlapping self-moves.
        # No table references lesson IDs; reinsertion preserves those IDs atomically.
        for l in lessons: d.run('DELETE FROM lessons WHERE id=?',(l['id'],))
        for i,l in enumerate(lessons):
            d.run('INSERT INTO lessons(id,plan,module,room,day,slot,teacher) VALUES (?,?,?,?,?,?,?)',(l['id'],p['id'],l['module'],l['room'],day,slot+i,l['teacher']))
        d.run('UPDATE plans SET published=0 WHERE id=?',(p['id'],))
        return {'moved':True}
    if action in ('moveBreak','editBreakDay') and 'day' in v:
        day=number(v,'day',0,4)
        which=number(v,'break',1,10**9)
        records=recess_records(p)
        rest=next((b for b in records if b['key']==which),None)
        check(rest,'Recreo no válido.')
        if action=='editBreakDay' and v.get('delete') is True:
            rest['positions'][str(day)]=None
            rest['days'].pop(str(day),None)
        else:
            pos=number(v,'after_slot',0,p['slots'])
            rest['positions'][str(day)]=pos
            if action=='editBreakDay': rest['days'][str(day)]=number(v,'duration',5,60,'La duración del recreo debe ser un número de minutos')
        plan_action(d,'settings',pack_recesses(p,records))
        return {'after_slot' if which==1 else 'after_slot2' if which==2 else 'position':rest['positions'][str(day)],'day':day}
    if action=='moveBreakAll':
        which=number(v,'break',1,10**9)
        target=number(v,'time',0,1439)
        records=recess_records(p)
        rest=next((b for b in records if b['key']==which),None)
        check(rest,'Recreo no válido.')
        enabled=[day for day in range(5) if break_position(rest,day) is not None]
        check(enabled,'No hay días activos para este recreo.')
        for day in enabled:
            others=[(break_position(b,day),b['days'].get(str(day),b['duration'])) for b in records if b is not rest and break_position(b,day) is not None]
            choices={p['start']+p['duration']*pos+sum(dur for j,dur in others if j<pos):pos for pos in range(p['slots']+1) if all(j!=pos for j,_ in others)}
            check(target in choices,'No existe un punto de encaje común a esa hora.')
            rest['positions'][str(day)]=choices[target]
        # Preserve the default position unless a free default boundary is available.
        default_others=[b['pos'] for b in records if b is not rest]
        pos=rest['positions'][str(enabled[0])]
        if pos not in default_others: rest['pos']=pos
        plan_action(d,'settings',pack_recesses(p,records))
        return {'time':target}
    if action=='moveBreak':
        target=number(v,'after_slot',0,p['slots'])
        lessons=d.rows('SELECT * FROM lessons WHERE plan=?',(p['id'],))
        which=v.get('break',1)
        check(which in (1,2),'Recreo no válido.')
        field='after_slot' if which==1 else 'after_slot2'
        other='after_slot2' if which==1 else 'after_slot'
        other_pause='pause2' if which==1 else 'pause'
        for position in sorted(range(p['slots']+1),key=lambda n:abs(n-target)):
            if p.get(other_pause,0) and position==p[other]:continue
            moved={**p,field:position}
            problems=[conflicts(d,moved,l['module'],l['day'],l['room'],[l['slot']],[o['id'] for o in lessons],warn_students=False,teacher=l.get('teacher')) for l in lessons]
            if any(err for err,w in problems): continue
            if any(len({pos for pos,_ in breaks_for(moved,day)})!=len(breaks_for(moved,day)) for day in range(5)):continue
            if position!=p[field]:
                plan_action(d,'settings',moved)
            return {field:position}
        raise Problem('No hay un punto de encaje válido.')
    if action=='publish':
        store_publication(d,p)
        return {}
    current=v.get('id')
    if current: check(d.one('SELECT id FROM lessons WHERE id=? AND plan=?',(current,p['id'])),'Sesión no encontrada.')
    if action=='removeLesson':
        check(current,'Elige una sesión.')
        d.run('DELETE FROM lessons WHERE id=?',(current,))
    else:
        m=number(v,'module',1,10**9)
        module=next((x for x in available(d,p) if x['id']==m),None)
        check(module,'El módulo no pertenece a este curso y ciclo.')
        from teaching import assignments
        teachers=assignments(d,m)
        selected=v.get('teacher')
        if not selected and current:
            previous=d.one('SELECT teacher,module FROM lessons WHERE id=?',(current,))
            if previous and previous['module']==m:selected=previous['teacher']
        if not selected and len(teachers)==1:selected=teachers[0]['id']
        teacher=number({'teacher':selected},'teacher',1,10**9)
        check(any(t['id']==teacher for t in teachers),'Selecciona un profesor asignado al módulo.')
        assigned=d.one('SELECT count(*) AS n FROM lessons WHERE plan=? AND module=? AND id<>?',(p['id'],m,current or 0))['n'] if p['id'] else 0
        remaining=module['weekly']-assigned
        day=number(v,'day',0,4)
        rooms=d.rows('SELECT * FROM rooms ORDER BY name')
        if action=='suggest':
            if remaining<=0: return dict(options=[])
            options=[]
            for i in range(day,day+5):
                for slot in range(p['slots']):
                    for r in rooms:
                        err,w=conflicts(d,p,m,i%5,r['id'],[slot],[current],teacher=teacher)
                        if not err and not w: options.append(dict(day=i%5,slot=slot,room=r['id']))
                    if len(options)>=6: return dict(options=options[:6])
            return dict(options=options)
        room=number(v,'room',1,10**9)
        check(any(r['id']==room for r in rooms),'Aula no válida.')
        slots=sorted(set(v.get('slots',[])))
        check(slots and all(type(k)==int and 0<=k<p['slots'] for k in slots),'Selecciona al menos una franja válida.')
        check(len(slots)<=remaining,'El módulo no puede superar sus sesiones semanales ('+str(module['weekly'])+').')
        err,w=conflicts(d,p,m,day,room,slots,[current],teacher=teacher,detail=True)
        check(not err,err)
        if w and v.get('accept') is not True: return dict(warning=' '.join(w))
        if not p['id']:
            p['id']=d.insert('plans',{key:value for key,value in p.items() if key!='id'})
        if current: d.run('DELETE FROM lessons WHERE id=?',(current,))
        for slot in slots: d.insert('lessons',dict(plan=p['id'],module=m,room=room,day=day,slot=slot,teacher=teacher))
    d.run('UPDATE plans SET published=0 WHERE id=?',(p['id'],))
    return {}

def personal(d,uid):
    mods=d.rows('''SELECT m.id,m.code,m.name,m.weekly,g.year,c.id AS cycle_id,c.abbr AS cycle_abbr,g.name AS group_name,e.cohort,e.selected,m.color AS base_color,
        COALESCE(e.color,m.color) AS color FROM enrollments e JOIN modules m ON m.id=e.module
        JOIN cohorts g ON g.id=e.cohort JOIN cycles c ON c.id=g.cycle
        WHERE e.student=? ORDER BY m.name''',(uid,))
    selected={(m['id'],m['cohort']):m for m in mods if m['selected']}
    groups_by_cohort=timetable_groups(d)
    shared=shared_plan_index(d,groups_by_cohort)
    enrolled={}
    for m in mods:
        key=(m['id'],groups_by_cohort.get(m['cohort'],(m['cohort'],)))
        enrolled.setdefault(key,[]).append(m)
    candidates=[]
    for l in publication_rows(d):
        key=groups_by_cohort.get(l['cohort'],(l['cohort'],))
        plans=shared.get(key,[])
        if not plans or l['plan']!=plans[0]['id']: continue
        a,b=interval(l,l['slot'],l['day'])
        for m in enrolled.get((l['module'],key),[]):
            candidates.append(dict(id=l['id'],source_plan=l['plan'],module=m['id'],name=m['name'],code=m['code'],color=m['color'],day=l['day'],begin=a,end=b,room=l['room_name'],teacher=l.get('teacher_name'),year=m['year'],cycle_abbr=m['cycle_abbr'],cohort=m['cohort']))
    lessons=[l for l in candidates if (l['module'],l['cohort']) in selected]
    for m in mods:
        own=[l for l in candidates if l['module']==m['id'] and l['cohort']==m['cohort']]
        m['rooms']=sorted({l['room'] for l in own})
        m['overlaps']=[dict(module=o['module'],name=o['name'],code=o['code'],year=o['year'],cycle_abbr=o['cycle_abbr'],day=o['day'],begin=max(l['begin'],o['begin']),end=min(l['end'],o['end'])) for l in own for o in lessons if (l['module'],l['cohort'])!=(o['module'],o['cohort']) and l['day']==o['day'] and l['begin']<o['end'] and o['begin']<l['end']]
    for l in lessons:
        l['conflict']=any((other['source_plan'],other['id'])!=(l['source_plan'],l['id']) and other['day']==l['day'] and other['begin']<l['end'] and l['begin']<other['end'] for other in lessons)
    profile=d.one('''SELECT u.name,u.surname,u.email,u.dni,g.id AS cohort,g.name AS group_name,g.year,c.name AS cycle,c.code,c.abbr,c.category
        FROM users u JOIN cohorts g ON g.id=u.cohort JOIN cycles c ON c.id=g.cycle WHERE u.id=?''',(uid,))
    profile['memberships']=d.rows('''SELECT g.id AS cohort,g.year,g.name AS group_name,g.modality,c.id AS cycle_id,c.name AS cycle,c.abbr,c.code,c.category,sc.repeating FROM student_cohorts sc JOIN cohorts g ON g.id=sc.cohort JOIN cycles c ON c.id=g.cycle WHERE sc.student=? ORDER BY CASE WHEN g.id=? THEN 0 ELSE 1 END,c.abbr''',(uid,profile['cohort']))
    for m in mods:
        m['pending']=any(g['cycle_id']==m['cycle_id'] and g['year']>m['year'] for g in profile['memberships'])
    groups={m['cohort'] for m in selected.values()} or {g['cohort'] for g in profile['memberships']} or {profile['cohort']}
    spans=set()
    breaks=set()
    day_spans=[set() for _ in range(5)]
    day_breaks=[set() for _ in range(5)]
    def add_timing(plan):
        for day in range(5):
            day_spans[day].update(interval(plan,i,day) for i in range(plan['slots']))
            day_breaks[day].update(recess_intervals(plan,day))
            spans.update(day_spans[day]);breaks.update(day_breaks[day])
    keys={groups_by_cohort.get(gid,(gid,)) for gid in groups}
    for key in keys:
        plans=shared.get(key,[])
        if not plans: continue
        snapshot=d.one('SELECT timing FROM published_plans WHERE plan=?',(plans[0]['id'],))
        if snapshot:add_timing(json.loads(snapshot['timing']))
    if not spans:
        group=d.one('SELECT * FROM cohorts WHERE id=?',(profile['cohort'],))
        _,plan=shared_plan(d,profile['cohort'])
        plan=plan or initial_slots(group)
        add_timing(plan)
    points=sorted({n for span in spans|breaks for n in span})
    timeline=[]
    for a,b in zip(points,points[1:]):
        if not any(x<=a<b<=y for x,y in spans|breaks):continue
        rest_days=[day for day in range(5) if any(x<=a<b<=y for x,y in day_breaks[day]) and not any(x<=a<b<=y for x,y in day_spans[day])]
        timeline.append(dict(begin=a,end=b,recess=len(rest_days)==5,recess_days=rest_days))
    return dict(modules=mods,lessons=lessons,profile=profile,timeline=timeline)
