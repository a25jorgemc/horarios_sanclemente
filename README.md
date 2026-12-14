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

La alumna debe cambiar la contraseña la primera vez que entra. A partir de ahí, `AlumnoPrueba2026` deja de valer y se usa la nueva.

## Si no puedes entrar con los usuarios de prueba

Los usuarios de prueba solo se crean la primera vez que arranca la base de datos. Si en ese equipo ya se había iniciado la aplicación, la base anterior conserva sus usuarios. Puede que la alumna ya cambiase su contraseña o que la cuenta esté bloqueada por intentos fallidos.

Para dejar el administrador y la alumna con las credenciales de la tabla, sin borrar ningún otro dato, ejecuta desde la carpeta del proyecto (igual en Windows y en Linux):

```bash
docker compose up -d --build
docker compose exec app python -m reset_demo_access
```

Debe mostrar `Acceso restablecido` para las dos cuentas. Entra de nuevo con los datos de la tabla.

Otras situaciones:
- **`env file ... .env not found`**: ocurre al ejecutar `docker compose up` sin haber usado antes `iniciar.sh` o `iniciar.cmd`. Ejecuta el script de inicio, o crea el archivo con `cp .env.example .env` (Linux) o `copy .env.example .env` (Windows).
- **Empezar de cero:** `docker compose down -v` y vuelve a iniciar. Esto borra todos los datos.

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
