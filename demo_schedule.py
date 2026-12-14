"""Complete only the untouched starter timetables, never an edited timetable."""
import os
from collections import Counter
from security import check
from scheduling import available, conflicts, breaks_for, sessions, store_publication, timetable_groups

STARTER = {'DAW':{('MP0612',0,0),('MP0612',0,1),('MP0615',1,0),('MP0615',1,1),('MP0613',2,0),('MP0613',2,1),('MP0614',4,0),('MP0179',4,1),('MP1710',4,2)},
           'DAM':{('MP0488',0,0),('MP0488',0,1)}}

def complete_demo_schedule(d):
    """Called on a fresh demo DB, or explicitly by the local demo operator.

    All existing sessions are preserved. Refuse on edited timetables; the caller
    owns the transaction, so an unavailable slot rolls back the entire operation.
    """
    check(os.getenv('DEMO_DATA','1').lower() not in ('0','false','no'),'Activa DEMO_DATA para preparar la demostración.')
    if d.one('SELECT version FROM migrations WHERE version=5005'):return False
    student=d.one("SELECT id FROM users WHERE email=? AND role='student' AND dni='00000000T'",(os.environ['STUDENT_EMAIL'].strip().lower(),))
    check(student,'No se ha encontrado la alumna inicial de demostración.')
    cohorts={g['cohort'] for g in d.rows('SELECT cohort FROM student_cohorts WHERE student=?',(student['id'],))}
    groups=timetable_groups(d)
    target={}
    for p in d.rows('SELECT p.*,c.abbr,g.year FROM plans p JOIN cohorts g ON g.id=p.cohort JOIN cycles c ON c.id=g.cycle'):
        if p['year']==2 and p['abbr'] in STARTER and any(p['cohort'] in groups.get(g,(g,)) for g in cohorts):
            check(p['abbr'] not in target,'Hay varios horarios para la demostración. No se ha modificado nada.')
            target[p['abbr']]=p
    check(set(target)==set(STARTER),'No están los dos horarios iniciales de demostración.')
    for abbr,p in target.items():
        rows=[l for l in sessions(d) if l['plan']==p['id']]
        check({(l['code'],l['day'],l['slot']) for l in rows}==STARTER[abbr] and len(rows)==len(STARTER[abbr]),'El horario inicial ya ha sido editado. No se ha modificado nada.')
        check((p['start'],p['duration'],p['slots'],p['pause'],p['after_slot'],p['pause2'])==(525,50,6,30,3,0) and all(breaks_for(p,day)==[(3,30)] for day in range(5)),'La configuración inicial ya ha sido modificada.')
        resources={'MP0612':('Aula 2.3','Ana Varela'),'MP0615':('Aula 2.4','Martín Castro'),'MP0613':('Aula 2.1','Iria Souto'),'MP0488':('Aula 1.2','Pablo Rey'),'MP0614':('Aula 2.3','Ana Varela'),'MP0179':('Aula 2.3','Martín Castro'),'MP1710':('Aula 2.3','Iria Souto')}
        check(all((l['room_name'],l['teacher_name'])==resources[l['code']] for l in rows),'Las aulas o los profesores iniciales ya han sido modificados.')
        check(not d.one('SELECT plan FROM published_plans WHERE plan=?',(p['id'],)),'Ya existe una publicación. No se ha modificado nada.')
    # The original demo intentionally overlapped Lucía's two enrolments.
    # Relocate the two untouched DAM starter lessons together, preserving IDs.
    dam=target['DAM'];pair=[l for l in sessions(d) if l['plan']==dam['id']]
    ids=[l['id'] for l in pair];sample=pair[0]
    destination=None
    for day in range(5):
        for slot in range(dam['slots']-1):
            clash,warnings=conflicts(d,dam,sample['module'],day,sample['room'],[slot,slot+1],ids,teacher=sample['teacher'])
            if not clash and not warnings:
                destination=(day,slot);break
        if destination:break
    check(destination,'No hay sitio para evitar la coincidencia inicial de las dos matrículas.')
    day,slot=destination
    # Move away from original day/slots in one transaction (no partial update).
    for i,l in enumerate(sorted(pair,key=lambda l:l['slot'])):
        d.run('UPDATE lessons SET day=?,slot=? WHERE id=?',(day,slot+i,l['id']))
    rooms=d.rows('SELECT id FROM rooms ORDER BY id')
    check(rooms,'No hay aulas disponibles.')
    for abbr in ('DAW','DAM'):
        p=target[abbr];counts=Counter(l['module'] for l in sessions(d) if l['plan']==p['id'])
        modules=available(d,p)
        check(sum(m['weekly'] for m in modules)<=5*p['slots'] and all(m['teacher'] and counts[m['id']]<=m['weekly'] for m in modules),'El horario de demostración no cabe o tiene módulos sin profesor.')
        for m in modules:
            for _ in range(m['weekly']-counts[m['id']]):
                chosen=None
                for day in range(5):
                    for slot in range(p['slots']):
                        for room in rooms:
                            clash,warnings=conflicts(d,p,m['id'],day,room['id'],[slot],teacher=m['teacher'])
                            if not clash and not warnings:
                                chosen=(day,slot,room['id']);break
                        if chosen:break
                    if chosen:break
                check(chosen,'No hay una franja libre para completar la demostración. No se ha modificado nada.')
                day,slot,room=chosen
                d.insert('lessons',dict(plan=p['id'],module=m['id'],teacher=m['teacher'],room=room,day=day,slot=slot))
        # Also validate the unchanged starter lessons against the current database.
        owners={m['id']:m['teacher'] for m in modules}
        for l in sessions(d):
            if l['plan']!=p['id']:continue
            check(l['teacher']==owners.get(l['module']),'La asignación del profesor ha cambiado.')
            clash,warnings=conflicts(d,p,l['module'],l['day'],l['room'],[l['slot']],[l['id']],teacher=l['teacher'])
            check(not clash and not warnings,'El horario de demostración coincide con otra sesión. No se ha modificado nada.')
        store_publication(d,p)
    d.run('INSERT INTO migrations VALUES (5005)')
    return True

if __name__=='__main__':
    from db import transaction
    with transaction() as d:
        print('Horarios de demostración publicados.' if complete_demo_schedule(d) else 'La demostración ya está preparada.')
