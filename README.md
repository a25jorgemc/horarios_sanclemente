# Gestión de Horarios · IES San Clemente (v37)

Aplicación web de gestión académica y horarios personales. El administrador gestiona ciclos, módulos, profesores, alumnado, aulas y horarios. El alumnado consulta sus módulos matriculados, personaliza su horario y lo exporta a PDF.

## 1. Instalación

**Requisitos:** Docker y Docker Compose; conexión a Internet para descargar las imágenes la primera vez.

1. Descomprime el proyecto en una carpeta.
2. En Windows, abre Docker Desktop y ejecuta `iniciar.cmd`. En Linux, desde la carpeta del proyecto, ejecuta `bash iniciar.sh`.
3. Los scripts crean `.env` a partir de `.env.example` si no existe, construyen los contenedores y esperan a que estén disponibles. También puedes hacerlo manualmente:

   ```bash
   docker compose up --build -d --wait
   ```

4. Abre <http://localhost:8080>. Para consultar los correos de prueba, abre <http://localhost:8025> (Mailpit).

| Rol de demostración | Usuario | Contraseña inicial |
| --- | --- | --- |
| Administrador | `admin@centro.test` | `AdminPrueba2026` |
| Alumna | `lucia.fernandez@centro.test` | `AlumnoPrueba2026` |

La alumna cambia su contraseña al entrar por primera vez. Los profesores son registros académicos y no tienen acceso propio. Los valores de demostración no deben utilizarse en producción. `DEMO_DATA=0` desactiva los datos adicionales de demostración en una instalación nueva; no borra los existentes. Con `DEMO_DATA=1`, una instalación nueva publica los horarios completos de 2.º DAW y 2.º DAM para que Lucía pueda consultar sus cuatro módulos y exportar el PDF.

En una base de demostración antigua sin editar, ejecuta `docker compose exec app python -m demo_schedule` para completar y publicar los horarios iniciales. El comando conserva las sesiones y sus identificadores, recoloca el bloque inicial de DAM para evitar la coincidencia de las dos matrículas y comprueba aulas, profesores, solapamientos y carga semanal, y rechaza horarios modificados o ya publicados. No se ejecuta automáticamente sobre bases existentes.

## 2. Uso básico

1. **Ciclos:** crea la oferta académica con al menos un grupo, un turno y una modalidad. Añade los grupos y turnos adicionales desde su gestión.
2. **Módulos:** vincula cada módulo a uno o más ciclos, indicando el curso en cada asociación y el número de sesiones semanales.
3. **Profesores:** asigna los módulos que imparte cada docente. Un módulo solo admite un profesor; un profesor puede impartir varios módulos.
4. **Alumnos:** registra DNI, datos personales, correo y una o varias matrículas. Cada matrícula tiene ciclo, curso, grupo, turno, modalidad y módulos. En segundo pueden incluirse módulos pendientes de primero. El filtro y la vista de tabla/tarjetas facilitan la búsqueda. En los cuatro catálogos, el botón verde Ver abre una consulta de solo lectura, con los datos y asociaciones del registro y sin controles de modificación. En los cuatro catálogos puedes introducir cualquier número entero de 1 a 9999 registros por página, escribiéndolo o usando las flechas; se recuerda la preferencia por cuenta y catálogo.
5. **Horarios:** selecciona ciclo, curso, grupo y turno. Configura hora inicial, duración de franjas, aulas y recreos. El horario es compartido por las modalidades presencial y a distancia del mismo grupo y turno. Añade sesiones y publica cuando estén completas las sesiones semanales de todos los módulos.
6. **Área de alumnado:** selecciona al menos un módulo para ver el horario personal, personaliza sus colores y exporta las sesiones publicadas a PDF.

### Edición del horario

- Pulsa una sesión para editarla o eliminarla. Arrastra una sesión o un bloque de sesiones consecutivas del mismo módulo/docente para moverlo. La franja que sujetas conserva su posición relativa dentro del bloque; si no cabe, atraviesa un recreo o existe un conflicto de grupo, aula o profesor, no se mueve ninguna sesión. Durante el arrastre y al rechazar un movimiento, los conflictos de aula o profesor identifican el ciclo, curso, grupo y turno que ocupan esa franja. Una coincidencia de alumnado también detiene el arrastre; puede revisarse desde la edición normal. Escape cancela el arrastre.
- Puedes configurar tantos recreos como posiciones libres permita el horario, de 5 a 60 minutos. Personaliza duración y posición por día, edita o elimina desde el menú de cada recreo, o mueve todos los días activos mediante el tirador lateral.
- Se validan las horas reales, incluidas las variaciones de los recreos. Modificar sesiones o configuración crea cambios pendientes: el alumnado conserva la última versión publicada hasta que publiques la nueva versión completa.
- La ayuda contextual muestra una explicación breve al pasar el ratón y una ampliación al pulsar, también disponible en móvil.
- Carga preventiva: tras 200 ms se muestran esqueletos al iniciar o indicadores en acciones pendientes. Tras 1,8 s aparece un aviso de espera prolongada. Los botones de envío se desactivan inmediatamente para evitar duplicados; la interfaz se restaura al terminar o fallar. No se muestran porcentajes ficticios: la API no transmite avance por lotes.

## 3. Credenciales y correo electrónico

- Al crear un alumno, la opción **Notificar el alta por correo electrónico** está marcada inicialmente. El servidor genera una contraseña temporal aleatoria individual, guarda únicamente su hash con sal (scrypt) y envía al correo del alumno el usuario, la contraseña temporal, la URL de acceso y una ligazón de un solo uso para establecer otra contraseña.
- Si desmarcas la notificación, la cuenta se crea sin enviar las credenciales. Más adelante puedes usar **Restablecer contraseña** para enviar unas nuevas, o el alumno puede solicitar recuperación.
- Desde Editar alumno, **Restablecer contraseña** genera otras credenciales temporales, invalida la contraseña, las sesiones y los enlaces anteriores, y envía un correo. Cambiar el correo del alumno también renueva sus credenciales. Si falla el envío SMTP, la operación de alta con notificación o restablecimiento se revierte.
- El primer acceso obliga a cambiar la contraseña temporal. La nueva debe tener entre 8 y 128 caracteres, al menos una mayúscula y un número. El administrador no dispone de un campo, listado ni API para consultar contraseñas; solo puede reiniciarlas. El enlace de alta/restablecimiento caduca en 24 horas y el de recuperación en 30 minutos; los enlaces se invalidan al usarse.
- La sesión de acceso normal caduca tras una hora de inactividad. Las peticiones y la interacción con la página renuevan su vigencia, sin recargar formularios. Los intentos fallidos se limitan por origen y combinación origen/correo, no bloqueando una dirección de correo globalmente. El acceso limita exclusivamente los fallos: 200 por IP y 8 por combinación IP/correo cada 10 minutos. Los bloqueos se comprueban antes de verificar la contraseña. La recuperación limita 60 solicitudes por IP y 3 por combinación IP/correo cada 15 minutos. Solicitar otro enlace no invalida los anteriores ni el enlace de alta; al cambiar la contraseña se invalidan todos. Una IP compartida aún puede sufrir un bloqueo temporal si acumula suficientes fallos.
- **Mailpit es exclusivamente para pruebas locales:** su buzón contiene los mensajes de prueba y permite ver sus credenciales temporales. En producción, utiliza un SMTP real con acceso restringido, TLS, `APP_URL` HTTPS, credenciales de despliegue propias y no expongas Mailpit. Configura en `.env`: `APP_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY` (`ssl` o `starttls`), `SMTP_USER`, `SMTP_PASSWORD` y `MAIL_FROM`.

## 4. Integridad referencial: eliminar y desvincular

Las operaciones se ejecutan en transacciones. Los identificadores y claves foráneas mantienen las relaciones; editar un nombre o color no borra los registros vinculados.

| Operación | Consecuencia |
| --- | --- |
| Eliminar alumno | Se eliminan su cuenta, matrículas, preferencias, sesiones de acceso y enlaces de recuperación. Se conservan módulos y horarios compartidos. |
| Eliminar profesor | Se eliminan sus sesiones lectivas y asociaciones; los módulos permanecen sin profesor y las matrículas siguen existiendo. |
| Cambiar profesor de un módulo | Conserva las sesiones, matrículas, horas, aulas y publicaciones. Se comprueba la disponibilidad del sustituto tanto en el borrador como en la última publicación; cualquier conflicto revierte toda la operación. |
| Retirar un módulo de un profesor | Se eliminan las sesiones dependientes de esa asignación y se retira la publicación completa de los horarios afectados. El módulo y las matrículas se mantienen. Usa Cambiar profesor para conservar las sesiones. |
| Eliminar aula | Se eliminan las sesiones impartidas en ella; no se eliminan profesores ni módulos. |
| Eliminar módulo | Se eliminan sus vínculos con ciclos y profesores, sus matrículas de módulo y sus sesiones. No se eliminan las cuentas. |
| Desvincular módulo de ciclo o cambiar su curso | Se retiran las matrículas de módulo y sesiones que dejan de ser compatibles. Los demás ciclos y las cuentas se conservan. |
| Eliminar ciclo | Requiere confirmación si tiene datos vinculados. Se eliminan grupos, turnos, horarios, matrículas de ese ciclo y módulos exclusivos. Los módulos compartidos y alumnos matriculados en otros ciclos se conservan; se elimina la cuenta de quienes no tienen otra matrícula. |
| Eliminar grupo, turno o modalidad; reducir cursos | Si existen alumnos matriculados, se bloquea hasta cambiar las matrículas. Sin alumnado se eliminan las estructuras y horarios dependientes; al retirar una modalidad se intenta conservar el horario compartido en otra modalidad si es posible. |
| Reducir sesiones semanales | Si ya hay más sesiones asignadas, se bloquea hasta eliminar las sobrantes manualmente. |
| Eliminar sesión o recreo | Eliminar sesión no altera matrículas. Eliminar recreo conserva las sesiones y recalcula sus horas; se impide si provoca conflictos de recursos. |

La última publicación se guarda de forma independiente de las sesiones y los recreos en edición. Si falta alguna sesión del borrador, no se puede publicar, pero el alumnado conserva la publicación anterior. Una eliminación o desvinculación de aula, docente o módulo que invalide esa publicación retira la copia publicada afectada; las demás sesiones del borrador se conservan. Se comprueba también que las publicaciones de distintos grupos no entren en conflicto. La migración 014 crea las tablas de publicación y conserva las publicaciones completas anteriores. Los horarios que ya estaban incompletos antes de migrar no se publican automáticamente.

## 5. Actualización y mantenimiento

1. Haz una copia de seguridad antes de actualizar. Por ejemplo, con PostgreSQL en marcha: `docker compose exec -T db pg_dump -U horarios horarios > backup.sql` (en Windows, usa una terminal que preserve el archivo de texto).
2. Copia los archivos nuevos sobre la carpeta original, manteniendo `.env`, el nombre del proyecto y el volumen `pgdata`. Durante la construcción, `scripts/fetch_assets.py` instala Inter Variable desde la versión fijada de Fontsource; conserva un archivo local válido si ya existe. El navegador lo sirve desde `/static/inter.woff2` sin conexión externa. Para ejecutar sin Docker, ejecuta primero `python scripts/fetch_assets.py`.
3. Ejecuta `docker compose up --build -d --wait`. Las migraciones se aplican automáticamente; la migración 014 de publicaciones independientes se aplica si aún no está instalada; la v39 no añade migraciones. Comprueba `docker compose logs app db`.
4. Para detener: `docker compose down`. **No utilices `docker compose down -v`** salvo que quieras eliminar la base de datos. Si hay un conflicto de puertos (8080 o 8025), usa `docker ps` para localizarlo y detén solo el contenedor correspondiente o modifica el puerto publicado en `compose.yaml`.

## 6. Estructura y pruebas

- Python: `app.py` (API, autorización y CSRF), `security.py` (autenticación y correo), `catalog.py`, `academic.py`, `teaching.py`, `scheduling.py` (reglas académicas y horarios), `db.py` y `migrations/` (PostgreSQL/SQLite de pruebas), `export.py` (PDF).
- Frontend: HTML, CSS, Bootstrap y JavaScript en `static/`, sin compilación. Docker Compose inicia aplicación, PostgreSQL y Mailpit. Gunicorn atiende peticiones concurrentes; las consultas de datos usan transacciones de lectura independientes y las escrituras académicas conservan la protección transaccional contra carreras de asignación.
- Pruebas de integración: desde la carpeta del proyecto, con Python y `requirements.txt` instalados, `python -m unittest discover -s tests`. Para pruebas con PostgreSQL de desarrollo, dentro del contenedor: `docker compose exec -e TEST_POSTGRES=1 app python -m unittest discover -s tests` (esquema desechable).
- Prueba de interfaz específica: con Playwright y Chromium instalados, `python -m tests.v31_browser` (arrastre de sesiones) y `python -m tests.v32_browser` (carga preventiva, con latencia controlada), además de `python -m tests.v33_browser` (consulta, paginado, accesibilidad y eje de horarios) `python -m tests.v34_browser` (asociaciones compactas y acciones de alumnos) y `python -m tests.v35_browser` (publicación pendiente, ayudas, comprobaciones de contraseña y vista móvil), y `python -m tests.v36_browser` (paginado numérico y centrado de ayudas) y `python -m tests.v37_browser` (consultas de solo lectura, leyenda, hover de recreo y publicación completa con cambios pendientes), además de `python -m tests.v38_browser` (validación de nombres y estados sin horario). El modo `OFFLINE_DOM=1` utiliza la interfaz real con un adaptador HTTP de pruebas cuando el navegador no puede navegar al servidor local.

### Ajustes de interfaz

- En las tablas de profesores, ciclos y módulos se muestra una sola asociación y, cuando hay más, el botón `+N más` abre la lista completa. Las tarjetas conservan su contador.
- El resumen de matrícula muestra ciclo y grupo sin turno; el turno sigue disponible en los filtros, el detalle de solo lectura y la edición.
- El botón verde **Ver** abre la consulta de alumnos, profesores, ciclos y módulos sin modificar datos. Las ayudas de cabecera son pequeñas y elevadas, con una zona de interacción mayor que el icono; Acciones no necesita interrogación. En móvil se muestran tarjetas por defecto, salvo preferencia guardada.
