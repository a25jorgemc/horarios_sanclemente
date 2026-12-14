# Gestión de Horarios · IES San Clemente

Aplicación web para gestionar ciclos, módulos, profesores, alumnado, aulas y horarios. El alumnado consulta su horario personal y lo exporta a PDF.

## Puesta en marcha

Requisitos: Docker y Docker Compose.

```bash
bash iniciar.sh            # Linux
iniciar.cmd                # Windows (con Docker Desktop abierto)
# o manualmente:
docker compose up --build -d --wait
```

- Aplicación: <http://localhost:8080>
- Correos de prueba (Mailpit): <http://localhost:8025>

| Rol | Usuario | Contraseña inicial |
| --- | --- | --- |
| Administrador | `admin@centro.test` | `AdminPrueba2026` |
| Alumna | `lucia.fernandez@centro.test` | `AlumnoPrueba2026` |

Estas credenciales son solo para demostración. `DEMO_DATA=0` en `.env` crea una instalación sin datos de ejemplo.

**Si la alumna no puede entrar:**
- La contraseña `AlumnoPrueba2026` solo vale para el primer acceso, porque la app obliga a cambiarla. Después, usa la nueva.
- Los usuarios de prueba se crean solo con una base de datos vacía, con el correo de `.env`. Una base anterior conserva sus usuarios y contraseñas.
- Para dejar las dos cuentas de prueba como en el README, sin tocar el resto de datos: `docker compose exec app python -m reset_demo_access`. Con la app parada, primero `docker compose up -d`. También quita los bloqueos por intentos fallidos.
- También puedes entrar como administrador y usar **Alumnos → Editar → Restablecer contraseña**. Las credenciales nuevas llegan a Mailpit (<http://localhost:8025>).
- Para empezar de cero, ejecuta `docker compose down -v` y vuelve a iniciar. Esto borra todos los datos.

## Uso

1. **Ciclos:** crea el ciclo con su modalidad y su primer grupo y turno.
2. **Módulos:** asócialos a uno o varios ciclos, con su curso y sus sesiones semanales.
3. **Profesores:** asigna los módulos que imparte cada uno.
4. **Alumnos:** registra sus datos y matrículas. Al crearlos se les envían las credenciales por correo.
5. **Horarios:** elige ciclo, curso, grupo y turno, añade las sesiones y publica el horario.
6. **Alumnado:** selecciona sus módulos, consulta su horario y lo exporta a PDF.

Los estados de carga se muestran siempre durante al menos 800 ms para que sean visibles. Para mostrarlos solo en esperas reales, pon `MIN_VISIBLE=0` en `static/loading.js`.

## Configuración

Variables en `.env` (se crea a partir de `.env.example`): `APP_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, `DEMO_DATA`. En producción usa un SMTP real, HTTPS y no expongas Mailpit.

## Mantenimiento

- Copia de seguridad: `docker compose exec -T db pg_dump -U horarios horarios > backup.sql`
- Actualizar: copia los archivos nuevos (conserva `.env`) y ejecuta `docker compose up --build -d --wait`. Las migraciones se aplican solas.
- Detener: `docker compose down`. No uses `-v`, ya que borra la base de datos.

## Estructura y pruebas

- Backend Python: `app.py` (API), `security.py`, `catalog.py`, `academic.py`, `teaching.py`, `scheduling.py`, `db.py`, `export.py` y `migrations/`.
- Frontend: HTML, CSS y JavaScript sin compilación en `static/`.
- Pruebas: `python -m unittest discover -s tests -t . -p 'test_*.py'`
- Pruebas de interfaz (requieren Playwright y Chromium): `python -m tests.<nombre>_browser`
