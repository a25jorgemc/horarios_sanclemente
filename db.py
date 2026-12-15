import os
import sqlite3
import hashlib
import secrets
import hmac
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).parent

def password(raw, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(raw.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    return salt + ':' + digest

def matches(raw, encoded):
    return hmac.compare_digest(password(raw, encoded.split(':')[0]), encoded)

class Database:
    def __init__(self,write=True):
        self.pg = bool(os.getenv('DATABASE_URL') or os.getenv('PGHOST'))
        if self.pg:
            import psycopg
            from psycopg.rows import dict_row
            self.conn = psycopg.connect(os.getenv('DATABASE_URL') or '', row_factory=dict_row)
            if write:self.run('SELECT pg_advisory_xact_lock(917623)')
            else:self.run('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        else:
            self.conn = sqlite3.connect(os.getenv('SQLITE_PATH', 'horarios.sqlite'), timeout=20)
            self.conn.row_factory = sqlite3.Row
            self.run('PRAGMA foreign_keys=ON')
            self.run('BEGIN IMMEDIATE' if write else 'BEGIN')

    def run(self, sql, args=()):
        return self.conn.execute(sql.replace('?', '%s') if self.pg else sql, args)

    def rows(self, sql, args=()):
        return [dict(row) for row in self.run(sql,args).fetchall()]

    def one(self, sql, args=()):
        rows = self.rows(sql,args)
        return rows[0] if rows else None

    def insert(self, table, values):
        names = ','.join(values)
        keys = ','.join('?' for _ in values)
        return self.one(f'INSERT INTO {table} ({names}) VALUES ({keys}) RETURNING id', tuple(values.values()))['id']

@contextmanager
def transaction(write=True):
    db = Database(write=write)
    try:
        yield db
        db.conn.commit()
    except Exception:
        db.conn.rollback()
        raise
    finally:
        db.conn.close()

def cohorts(db, cycle):
    for year in range(1,db.one('SELECT duration_years FROM cycles WHERE id=?',(cycle,))['duration_years']+1):
        for name in ('A · Mañana','B · Tarde'):
            db.insert('cohorts',dict(cycle=cycle,year=year,name=name))

def nullable_module_teacher(d):
    # Preserve IDs and all dependent rows while relaxing the legacy single-teacher FK.
    if d.pg:
        d.run('ALTER TABLE modules ALTER COLUMN teacher DROP NOT NULL')
        return
    d.run('CREATE TABLE modules_v20(id INTEGER PRIMARY KEY,name TEXT NOT NULL,code TEXT UNIQUE NOT NULL,year INTEGER NOT NULL CHECK(year IN (1,2)),weekly INTEGER NOT NULL CHECK(weekly BETWEEN 1 AND 40),teacher INTEGER REFERENCES teachers,color TEXT NOT NULL)')
    d.run('INSERT INTO modules_v20 SELECT * FROM modules')
    d.run('CREATE TABLE links_v20(module INTEGER REFERENCES modules_v20 ON DELETE CASCADE,cycle INTEGER REFERENCES cycles ON DELETE CASCADE,year INTEGER NOT NULL DEFAULT 1 CHECK(year IN (1,2)),PRIMARY KEY(module,cycle))')
    d.run('INSERT INTO links_v20 SELECT module,cycle,year FROM module_cycles')
    d.run('CREATE TABLE enroll_v20(student INTEGER REFERENCES users ON DELETE CASCADE,module INTEGER REFERENCES modules_v20 ON DELETE CASCADE,cohort INTEGER NOT NULL REFERENCES cohorts,selected INTEGER NOT NULL DEFAULT 1,color TEXT,PRIMARY KEY(student,module,cohort))')
    d.run('INSERT INTO enroll_v20 SELECT student,module,cohort,selected,color FROM enrollments')
    d.run('CREATE TABLE lessons_v20(id INTEGER PRIMARY KEY,plan INTEGER NOT NULL REFERENCES plans ON DELETE CASCADE,module INTEGER NOT NULL REFERENCES modules_v20,room INTEGER NOT NULL REFERENCES rooms,day INTEGER NOT NULL CHECK(day BETWEEN 0 AND 4),slot INTEGER NOT NULL,UNIQUE(plan,day,slot))')
    d.run('INSERT INTO lessons_v20 SELECT * FROM lessons')
    for table in ('module_cycles','enrollments','lessons','modules'):d.run('DROP TABLE '+table)
    for old,new in (('modules_v20','modules'),('links_v20','module_cycles'),('enroll_v20','enrollments'),('lessons_v20','lessons')):d.run(f'ALTER TABLE {old} RENAME TO {new}')

def prepare_unique_teacher_assignments(d):
    """Resolve old link-only duplicates without silently changing who teaches lessons."""
    d.run('CREATE TABLE teacher_assignment_archive(module INTEGER NOT NULL,previous_teacher INTEGER NOT NULL,retained_teacher INTEGER NOT NULL,PRIMARY KEY(module,previous_teacher))')
    for m in d.rows('SELECT id,teacher FROM modules ORDER BY id'):
        mid,legacy=m['id'],m['teacher']
        scheduled={r['teacher'] for r in d.rows('SELECT DISTINCT COALESCE(teacher,?) AS teacher FROM lessons WHERE module=?',(legacy,mid)) if r['teacher'] is not None}
        if len(scheduled)>1:
            raise ValueError(f'No se puede migrar el módulo {mid}: sus sesiones tienen varios profesores. Revisa las sesiones en v22 antes de actualizar a v23.')
        old={r['teacher'] for r in d.rows('SELECT teacher FROM teacher_modules WHERE module=?',(mid,))}
        if legacy is not None:old.add(legacy)
        owner=next(iter(scheduled),legacy if legacy is not None else min(old,default=None))
        if owner is None:continue
        for tid in old-{owner}:
            d.run('INSERT INTO teacher_assignment_archive VALUES (?,?,?)',(mid,tid,owner))
        d.run('DELETE FROM teacher_modules WHERE module=? AND teacher<>?',(mid,owner))
        d.run('INSERT INTO teacher_modules(teacher,module) VALUES (?,?) ON CONFLICT DO NOTHING',(owner,mid))
        d.run('UPDATE modules SET teacher=? WHERE id=?',(owner,mid))

def initialize():
    with transaction() as d:
        d.run('CREATE TABLE IF NOT EXISTS migrations(version INTEGER PRIMARY KEY)')
        for path in sorted((ROOT/'migrations').glob('*.sql')):
            version=int(path.stem)
            if d.one('SELECT version FROM migrations WHERE version=?',(version,)):
                continue
            if version==9: nullable_module_teacher(d)
            if version==10: prepare_unique_teacher_assignments(d)
            sql=path.read_text()
            if d.pg:
                sql=sql.replace('id INTEGER PRIMARY KEY','id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY')
            for statement in sql.split(';'):
                if statement.strip(): d.run(statement)
            d.run('INSERT INTO migrations VALUES (?)',(version,))
        if d.one('SELECT id FROM users LIMIT 1'):
            seed_first_year(d)
            seed_demo(d)
            seed_demo_categories(d)
            normalize_seed_labels(d)
            seed_student_memberships(d)
            from academic import normalize_structure
            normalize_structure(d)
            seed_demo_modalities(d)
            seed_teacher_dnis(d)
            from scheduling import reconcile_publication
            reconcile_publication(d)
            return
        colors=['#007DC3','#9049CF','#168451','#C66C13']
        for idx,(code,name) in enumerate([('DAW','Desarrollo de Aplicaciones Web'),('DAM','Desarrollo de Aplicaciones Multiplataforma'),('ASIR','Administración de Sistemas Informáticos en Red')]):
            cycle=d.insert('cycles',dict(name=name,abbr=code,code=['D3IFC000300','D3IFC000200','D3IFC000100'][idx],category='Grado superior',color=colors[idx]))
            cohorts(d,cycle)
        for i,name in enumerate(('Ana Varela','Martín Castro','Iria Souto','Pablo Rey')):
            number=90000000+i
            d.insert('teachers',dict(name=name,dni=f'{number:08d}'+'TRWAGMYFPDXBNJZSQVHLCKE'[number%23]))
        for name in ('Aula 2.3','Aula 2.4','Aula 2.1','Aula 1.2'): d.insert('rooms',dict(name=name))
        for i,(name,code,cycle) in enumerate([('Desarrollo web en entorno cliente','MP0612',1),('Diseño de interfaces web','MP0615',1),('Desarrollo web en entorno servidor','MP0613',1),('Desarrollo de interfaces','MP0488',2)]):
            m=d.insert('modules',dict(name=name,code=code,year=2,weekly=2,teacher=i+1,color=colors[i]))
            d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?)',(m,cycle,2))
        for role,name,surname in [('admin','Carmen','Vázquez Lorenzo'),('student','Lucía','Fernández')]:
            prefix=role.upper()
            secret=os.environ[prefix+'_PASSWORD']
            if len(secret)<10: raise ValueError('Configura contraseñas iniciales de al menos diez caracteres.')
            email=os.environ[prefix+'_EMAIL'].strip().lower()
            u=d.insert('users',dict(name=name,surname=surname,country='España',city='Santiago de Compostela',email=email,password=password(secret),role=role,dni='00000000T' if role=='student' else None,cohort=3 if role=='student' else None,first_access=int(role=='student')))
        for m in range(1,5):
            d.run('INSERT INTO enrollments(student,module,cohort) VALUES (?,?,?)',(u,m,3 if m<4 else 7))
        for cohort,modules in [(3,[1,2,3]),(7,[4])]:
            p=d.insert('plans',dict(cohort=cohort,start=525,duration=50,pause=30,after_slot=3,slots=6,published=1))
            for day,m in enumerate(modules):
                for slot in (0,1):
                    d.insert('lessons',dict(plan=p,module=m,room=m,day=day,slot=slot))

        # Additional DAW options from the registration form. Lucía keeps her four enrollments.
        daw_plan=d.one('SELECT id FROM plans WHERE cohort=3')['id']
        for slot,(name,code,teacher) in enumerate([
            ('Despliegue de Aplicaciones','MP0614',1),
            ('Inglés Profesional','MP0179',2),
            ('IPE II','MP1710',3),
        ]):
            module=d.insert('modules',dict(name=name,code=code,year=2,weekly=1,teacher=teacher,color=colors[teacher-1]))
            d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?)',(module,1,2))
            d.insert('lessons',dict(plan=daw_plan,module=module,room=1,day=4,slot=slot))

        seed_first_year(d)
        seed_demo(d)
        seed_demo_categories(d)
        normalize_seed_labels(d)
        seed_student_memberships(d)
        from academic import normalize_structure
        normalize_structure(d)
        seed_demo_modalities(d)
        seed_teacher_dnis(d)
        if os.getenv("DEMO_DATA","1").lower() not in ("0","false","no"):
            from demo_schedule import complete_demo_schedule
            complete_demo_schedule(d)
        from scheduling import reconcile_publication
        reconcile_publication(d)

def seed_student_memberships(d):
    # Add missing primary memberships for newly seeded users and the initial dual enrolment.
    d.run("INSERT INTO student_cohorts(student,cohort,repeating) SELECT id,cohort,repeating FROM users WHERE role='student' AND cohort IS NOT NULL ON CONFLICT DO NOTHING")
    d.run("INSERT INTO student_cohorts(student,cohort,repeating) SELECT DISTINCT e.student,e.cohort,0 FROM enrollments e JOIN users u ON u.id=e.student JOIN cohorts h ON h.id=u.cohort JOIN cohorts g ON g.id=e.cohort WHERE g.cycle<>h.cycle AND NOT EXISTS (SELECT 1 FROM student_cohorts sc JOIN cohorts c ON c.id=sc.cohort WHERE sc.student=e.student AND c.cycle=g.cycle) ON CONFLICT DO NOTHING")

def seed_first_year(d):
    # Populate demonstration curricula once, including upgrades with existing data.
    if d.one('SELECT version FROM migrations WHERE version=5001'): return
    teacher=d.one('SELECT id FROM teachers ORDER BY id LIMIT 1')
    if teacher:
        catalog=[('MP0485','Programación',['DAW','DAM']),('MP0483','Sistemas informáticos',['DAW','DAM']),('MP0370','Planificación y administración de redes',['ASIR'])]
        for code,name,cycles in catalog:
            for abbr in cycles:
                cycle=d.one('SELECT id FROM cycles WHERE abbr=?',(abbr,))
                if not cycle: continue
                m=d.one('SELECT id,year FROM modules WHERE code=?',(code,))
                if m and m['year']!=1: continue
                module=m['id'] if m else d.insert('modules',dict(name=name,code=code,year=1,weekly=3,teacher=teacher['id'],color='#007bc4'))
                d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?) ON CONFLICT DO NOTHING',(module,cycle['id'],1))
    d.run('INSERT INTO migrations VALUES (5001)')

# One-time additive local demonstration fixture. Existing accounts, passwords,
# associations, enrollments and lesson rows are never overwritten.
def seed_demo(d):
    if os.getenv('DEMO_DATA','1').lower() in ('0','false','no') or d.one('SELECT version FROM migrations WHERE version=5002'):
        return
    palette=['#007bc4','#168451','#7044c5','#c66c13','#bb3d71','#16828f']
    curricula={
      'DAW':{1:[('MP0484','Bases de datos'),('MP0373','Lenguajes de marcas y sistemas de gestión de información'),('MP0487','Entornos de desarrollo'),('MP1709','Itinerario personal para la empleabilidad I')],2:[('MP1665','Digitalización aplicada a los sectores productivos'),('MP1708','Sostenibilidad aplicada al sistema productivo')]},
      'DAM':{1:[('MP0484','Bases de datos'),('MP0373','Lenguajes de marcas y sistemas de gestión de información'),('MP0487','Entornos de desarrollo'),('MP1709','Itinerario personal para la empleabilidad I')],2:[('MP0486','Acceso a datos'),('MP0489','Programación multimedia y dispositivos móviles'),('MP0490','Programación de servicios y procesos'),('MP0491','Sistemas de gestión empresarial'),('MP0179','Inglés Profesional'),('MP1710','IPE II')]},
      'ASIR':{1:[('MP0369','Implantación de sistemas operativos'),('MP0371','Fundamentos de hardware'),('MP0372','Gestión de bases de datos'),('MP0373','Lenguajes de marcas y sistemas de gestión de información'),('MP1709','Itinerario personal para la empleabilidad I')],2:[('MP0374','Administración de sistemas operativos'),('MP0375','Servicios de red e Internet'),('MP0376','Implantación de aplicaciones web'),('MP0377','Administración de sistemas gestores de bases de datos'),('MP0378','Seguridad y alta disponibilidad'),('MP0179','Inglés Profesional'),('MP1710','IPE II')]}
    }
    descriptions={'DAW':'Diseño, desarrollo y mantenimiento de aplicaciones y sitios web.','DAM':'Desarrollo de software para distintos sistemas y dispositivos.','ASIR':'Gestión de redes, servidores y sistemas informáticos.'}
    teachers=d.rows('SELECT id FROM teachers ORDER BY id')
    if not teachers:
        teachers=[{'id':d.insert('teachers',{'name':'Docente de demostración'})}]
    first_names=['Martín','Noa','Adrián','Carla','Iria','Hugo','Alba','Brais','Sara','Nicolás','Uxía','Daniel','Lara','Antón','Sabela','Mateo','Celia','Xoán','Vera','Diego','Alicia','Iago','Nerea','Pablo']
    surnames=['Rodríguez','Varela','López','Souto','Méndez','Castro','Pérez','Vidal','Rey','Lago','García','Otero','Suárez','Iglesias','Fernández','Sánchez','Blanco','Paz','Díaz','Romero','Mouriño','Vázquez','Costa','Freire']
    import unicodedata
    def slug(s): return ''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if c.isascii() and c.isalnum())
    for ci,cycle in enumerate(d.rows('SELECT * FROM cycles ORDER BY id')):
        cid,abbr=cycle['id'],cycle['abbr']
        if abbr in descriptions and not cycle['description'].strip():
            d.run('UPDATE cycles SET description=? WHERE id=?',(descriptions[abbr],cid))
        for year in range(1,cycle['duration_years']+1):
            for mi,(code,name) in enumerate(curricula.get(abbr,{}).get(year,[])):
                m=d.one('SELECT id,year FROM modules WHERE code=?',(code,))
                if m and m['year']!=year: continue
                if not m:
                    m={'id':d.insert('modules',dict(name=name,code=code,year=year,weekly=3+(mi%3),teacher=teachers[mi%len(teachers)]['id'],color=palette[mi%len(palette)]))}
                d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?) ON CONFLICT DO NOTHING',(m['id'],cid,year))
            linked=d.rows('SELECT m.id FROM modules m JOIN module_cycles mc ON mc.module=m.id WHERE mc.cycle=? AND mc.year=? ORDER BY m.id',(cid,year))
            # Custom cycles also receive enough clearly labelled demo modules.
            for mi in range(len(linked),6):
                code=f'DEMO-{cid}-{year}-{mi+1}'
                m=d.one('SELECT id,year FROM modules WHERE code=?',(code,))
                if m and m['year']!=year: continue
                if not m: m={'id':d.insert('modules',dict(name=f'Módulo de demostración {year}.{mi+1}',code=code,year=year,weekly=3,teacher=teachers[mi%len(teachers)]['id'],color=palette[mi%len(palette)]))}
                d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?) ON CONFLICT DO NOTHING',(m['id'],cid,year))
        groups=d.rows('SELECT id,year FROM cohorts WHERE cycle=? ORDER BY year,id',(cid,))
        if not groups: continue
        for i in range(8):
            group=groups[i%len(groups)]
            ix=(ci*8+i)%len(first_names)
            name,surname=first_names[ix],surnames[ix]
            email=f'{slug(name)}.{slug(surname)}.demo{cid}.{i+1}@centro.test'
            if d.one('SELECT id FROM users WHERE email=?',(email,)): continue
            num=81000000+ci*100+i
            while True:
                dni=f'{num:08d}'+'TRWAGMYFPDXBNJZSQVHLCKE'[num%23]
                if not d.one('SELECT id FROM users WHERE dni=?',(dni,)): break
                num+=1
            uid=d.insert('users',dict(name=name,surname=surname,first_surname=surname,second_surname='',country='España',city='Santiago de Compostela',email=email,password=password(secrets.token_urlsafe(32)),role='student',dni=dni,cohort=group['id'],first_access=1))
            modules=d.rows('SELECT m.id FROM modules m JOIN module_cycles mc ON mc.module=m.id WHERE mc.cycle=? AND mc.year=? ORDER BY m.id',(cid,group['year']))
            for m in modules[:4+(i%3)]:
                d.run('INSERT INTO enrollments(student,module,cohort) VALUES (?,?,?)',(uid,m['id'],group['id']))
    d.run('INSERT INTO migrations VALUES (5002)')


def seed_demo_categories(d):
    """Add demonstration categories once, without changing existing records."""
    if os.getenv('DEMO_DATA','1').lower() in ('0','false','no') or d.one('SELECT version FROM migrations WHERE version=5003'):
        return
    examples = [
        ('IFB','Informática y Comunicaciones','Grado básico',2,'Montaje y mantenimiento básico de equipos y redes informáticas.',
         {1:['Montaje y mantenimiento de sistemas y componentes informáticos','Operaciones auxiliares para la configuración y explotación','Ciencias aplicadas I','Comunicación y sociedad I','Itinerario personal para la empleabilidad','Proyecto de demostración I'],
          2:['Instalación y mantenimiento de redes para transmisión de datos','Equipos eléctricos y electrónicos','Ciencias aplicadas II','Comunicación y sociedad II','Digitalización básica','Proyecto de demostración II']}),
        ('SMR','Sistemas Microinformáticos y Redes','Grado medio',2,'Instalación y mantenimiento de equipos, sistemas y redes.',
         {1:['Montaje y mantenimiento de equipos','Sistemas operativos monopuesto','Aplicaciones ofimáticas','Redes locales','Itinerario personal para la empleabilidad I','Inglés profesional'],
          2:['Sistemas operativos en red','Seguridad informática','Servicios en red','Aplicaciones web','Itinerario personal para la empleabilidad II','Sostenibilidad aplicada al sistema productivo']}),
        ('CIB','Ciberseguridad en Entornos de las Tecnologías de la Información','Curso de especialización',1,'Protección de sistemas, redes y datos frente a incidentes de seguridad.',
         {1:['Incidentes de ciberseguridad','Bastionado de redes y sistemas','Puesta en producción segura','Análisis forense informático','Hacking ético','Normativa de ciberseguridad']})
    ]
    teachers=d.rows('SELECT id FROM teachers ORDER BY id')
    if not teachers:
        teachers=[{'id':d.insert('teachers',{'name':'Docente de demostración'})}]
    palette=['#007bc4','#168451','#7044c5','#c66c13','#bb3d71','#16828f']
    for abbr,name,category,duration,description,curriculum in examples:
        code=f'DEMO-{abbr}'
        if d.one('SELECT id FROM cycles WHERE lower(abbr)=lower(?) OR lower(name)=lower(?) OR lower(code)=lower(?)',(abbr,name,code)):
            continue
        cid=d.insert('cycles',dict(abbr=abbr,name=name,code=code,category=category,duration_years=duration,color='#007bc4',description=description))
        for year,modules in curriculum.items():
            for group in ('A · Mañana','B · Tarde'):
                d.insert('cohorts',dict(cycle=cid,year=year,name=group))
            for i,module_name in enumerate(modules):
                module_code=f'{code}-{year}{i+1:02d}'
                if d.one('SELECT id FROM modules WHERE code=?',(module_code,)):
                    continue
                mid=d.insert('modules',dict(name=module_name,code=module_code,year=year,weekly=3+i%3,teacher=teachers[i%len(teachers)]['id'],color=palette[i%len(palette)]))
                d.run('INSERT INTO module_cycles(module,cycle,year) VALUES (?,?,?)',(mid,cid,year))
    d.run('INSERT INTO migrations VALUES (5003)')


def normalize_seed_labels(d):
    """Rename generated sample identifiers without changing IDs or associations."""
    import re
    if not d.one('SELECT version FROM migrations WHERE version=5002') or d.one('SELECT version FROM migrations WHERE version=5004'):
        return
    cycle_codes={'IFB':'D1IFC001100','SMR':'D2IFC000100','CIB':'E3IFC005000'}
    codes={
        'IFB':['MP3029','MP3030','AM3163','AM3161','MP3159','IFB106','MP3016','MP3015','AM3164','AM3162','IFB205','MP3160'],
        'SMR':['MP0221','MP0222','MP0223','MP0225','MP1709','MP0156','MP0224','MP0226','MP0227','MP0228','MP1710','MP1708'],
        'CIB':['MP5021','MP5022','MP5023','MP5024','MP5025','MP5026']}
    for abbr,new in cycle_codes.items():
        if not d.one('SELECT id FROM cycles WHERE code=?',(new,)):
            d.run('UPDATE cycles SET code=? WHERE code=? AND abbr=?',(new,'DEMO-'+abbr,abbr))
    for m in d.rows("SELECT id,code,name FROM modules WHERE code LIKE ? ORDER BY id", ("DEMO-%",)):
        match=re.fullmatch(r'DEMO-([A-Z]+)-(\d)(\d{2})',m['code'])
        generic=re.fullmatch(r'DEMO-(\d+)-(\d+)-(\d+)',m['code'])
        name=m['name']; new=None
        if match and match[1] in codes:
            abbr,year,num=match.groups();idx=(int(year)-1)*6+int(num)-1
            if not 0<=idx<len(codes[abbr]):continue
            new=codes[abbr][idx]
            if name=='Proyecto de demostración I':name='Tutoría y orientación profesional'
            elif name=='Proyecto de demostración II':name='Proyecto intermodular de aprendizaje colaborativo'
            if d.one('SELECT id FROM modules WHERE code=? AND id<>?',(new,m['id'])):new=new+'-'+abbr
        elif generic:
            cid,year,num=generic.groups();cycle=d.one('SELECT abbr FROM cycles WHERE id=?',(int(cid),));abbr=cycle['abbr'] if cycle else 'IFC'
            new=f'{abbr}{year}{int(num):02d}'
            if re.fullmatch(r'Módulo de demostración \d+\.\d+',name):
                choices=['Tecnologías digitales','Comunicación técnica','Competencias profesionales','Proyecto integrado','Orientación laboral','Taller de informática']
                name=choices[(int(num)-1)%len(choices)]
        if not new:continue
        base=new;ix=2
        while d.one('SELECT id FROM modules WHERE code=? AND id<>?',(new,m['id'])):
            new=f'{base}-{ix}';ix+=1
        d.run('UPDATE modules SET code=?,name=? WHERE id=?',(new,name,m['id']))
    for u in d.rows("SELECT id,email FROM users WHERE role='student' AND email LIKE ? ORDER BY id", ("%.demo%@centro.test",)):
        match=re.fullmatch(r'([a-z0-9.]+)\.demo(\d+)\.(\d+)@centro\.test',u['email'])
        if not match:continue
        base=match[1];email=base+'@centro.test';i=2
        while d.one('SELECT id FROM users WHERE email=? AND id<>?', (email,u['id'])):
            email=f'{base}{i}@centro.test';i+=1
        d.run('UPDATE users SET email=? WHERE id=?',(email,u['id']))
    d.run('UPDATE teachers SET name=? WHERE name=? AND NOT EXISTS (SELECT id FROM teachers WHERE name=?)',('Lucía Martínez','Docente de demostración','Lucía Martínez'))
    d.run('INSERT INTO migrations VALUES (5004)')


def seed_demo_modalities(d):
    """Give the sample cycles different delivery modes once: both, distance only or on-site only."""
    if os.getenv('DEMO_DATA','1').lower() in ('0','false','no') or d.one('SELECT version FROM migrations WHERE version=5006'):
        return
    from academic import ensure_cohorts
    both,distance=('D3IFC000300','D3IFC000200'),('D3IFC000100','E3IFC005000')  # DAW, DAM / ASIR, CIB
    for code in both+distance:
        cycle=d.one('SELECT id FROM cycles WHERE code=?',(code,))
        if not cycle:continue
        cid=cycle['id']
        # A cycle whose modes were already changed by an administrator is left as it is.
        if [m['modality'] for m in d.rows('SELECT modality FROM cycle_modalities WHERE cycle=?',(cid,))]!=['Presencial']:continue
        if code in distance:
            # Same cohorts with another mode: enrolments and timetables are preserved.
            d.run("UPDATE cycle_modalities SET modality='A distancia' WHERE cycle=?",(cid,))
            d.run("UPDATE cohorts SET modality='A distancia',name=name || ' · A distancia' WHERE cycle=?",(cid,))
            continue
        d.run('INSERT INTO cycle_modalities VALUES (?,?)',(cid,'A distancia'))
        ensure_cohorts(d,cid)
        # Some generated students (never Lucía) study at distance; both modes share the timetable.
        for u in d.rows("SELECT u.id,u.cohort FROM users u JOIN cohorts g ON g.id=u.cohort WHERE g.cycle=? AND u.role='student' AND u.dni LIKE ? ORDER BY u.id",(cid,'8100%'))[::3]:
            target=d.one("SELECT o.id FROM cohorts g JOIN cohorts o ON o.cycle=g.cycle AND o.year=g.year AND o.group_id=g.group_id AND o.turn_id=g.turn_id WHERE g.id=? AND o.modality='A distancia'",(u['cohort'],))
            if not target:continue
            d.run('UPDATE users SET cohort=? WHERE id=?',(target['id'],u['id']))
            for table in ('student_cohorts','enrollments'):
                d.run(f'UPDATE {table} SET cohort=? WHERE student=? AND cohort=?',(target['id'],u['id'],u['cohort']))
    d.run('INSERT INTO migrations VALUES (5006)')


def seed_teacher_dnis(d):
    """Repair the original demo teachers, never invent identifiers for arbitrary imported staff."""
    if os.getenv('DEMO_DATA','1').lower() in ('0','false','no'):
        return
    names=('Ana Varela','Martín Castro','Iria Souto','Pablo Rey','Lucía Martínez','Docente de demostración')
    letters='TRWAGMYFPDXBNJZSQVHLCKE'
    for i,name in enumerate(names):
        teacher=d.one("SELECT id FROM teachers WHERE name=? AND (dni IS NULL OR trim(dni)='')",(name,))
        if not teacher:continue
        n=90000000+i
        while True:
            dni=f'{n:08d}'+letters[n%23]
            if not d.one('SELECT id FROM teachers WHERE upper(dni)=?',(dni,)) and not d.one('SELECT id FROM users WHERE upper(dni)=?',(dni,)):break
            n+=len(names)
        d.run('UPDATE teachers SET dni=? WHERE id=?',(dni,teacher['id']))
