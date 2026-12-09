# TicketFlow

Plataforma de gestión de incidencias de soporte técnico para varias organizaciones.

**Módulos implementados:** 1. Autenticación y sesiones. 2. Organizaciones, usuarios y roles. 3. Gestión de tickets. 4. Reportes y exportación. 5. Auditoría, logs y notificaciones.

**Pila:** Python 3.15.3, FastAPI, SQLAlchemy 2 sobre SQLite en memoria, Jinja2, Pydantic v2, ReportLab (PDF) y pytest.

## Instalación

Requisitos: Python 3.15.3. No hace falta ningún servicio externo.

Desde la raíz del repositorio:

```bash
python3.15 -m venv .venv
source .venv/bin/activate          # en Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

`requirements.txt` contiene solo lo necesario para ejecutar la aplicación; `requirements-dev.txt` añade lo necesario para las pruebas.

## Compilación y pruebas

```bash
python -m compileall -q ticketflow tests   # no imprime nada si todo compila
pytest
```

`pytest` trata los avisos como errores. Las pruebas no necesitan un servidor en marcha ni acceso a la red, y cada una usa su propia base de datos en memoria.

## Arranque

```bash
TICKETFLOW_LOG_EMAILS=true uvicorn --factory ticketflow.main:create_app --reload
```

| Dirección | Contenido |
|---|---|
| <http://127.0.0.1:8000/app> | Panel web |
| <http://127.0.0.1:8000/docs> | Documentación interactiva de la API |

## Usuarios de prueba

Se cargan al arrancar desde `fixtures/organizations.json`, `fixtures/users.json` y `fixtures/tickets.json`.

Son credenciales de demostración, publicadas en este repositorio. En un entorno expuesto, apunta `TICKETFLOW_FIXTURES_DIR` a una carpeta propia con tu administrador y sus contraseñas. La carpeta debe contener los tres archivos; los que no necesites pueden ser una lista vacía (`[]`). Con `TICKETFLOW_LOAD_FIXTURES=false` no se crea ningún usuario administrador, y no hay otra forma de crearlo.

| Correo | Contraseña | Rol | Organización |
|---|---|---|---|
| `admin@example.com` | `Admin-Demo-2026` | Administrador global (`admin`) | — |
| `orgadmin@example.com` | `OrgAdmin-Demo-2026` | Administrador de organización (`org_admin`) | Acme Soporte |
| `agent@example.com` | `Agent-Demo-2026` | Agente de soporte (`agent`) | Acme Soporte |
| `client@example.com` | `Client-Demo-2026` | Cliente (`client`) | Acme Soporte |
| `orgadmin@example.org` | `OrgAdmin-Demo-2026` | Administrador de organización | Globex |
| `client@example.org` | `Client-Demo-2026` | Cliente | Globex |

## Configuración

Variables de entorno. Una variable vacía equivale a no definida.

| Variable | Por defecto | Descripción |
|---|---|---|
| `TICKETFLOW_SECRET_KEY` | aleatoria en cada arranque | Clave para firmar tokens y códigos. Mínimo 32 caracteres. |
| `TICKETFLOW_ACCESS_TOKEN_TTL_MINUTES` | `60` | Duración del token de acceso y de la sesión del panel. |
| `TICKETFLOW_RESET_CODE_TTL_MINUTES` | `15` | Duración del código de recuperación. |
| `TICKETFLOW_RESET_CODE_MAX_ATTEMPTS` | `5` | Intentos fallidos antes de bloquear un código. |
| `TICKETFLOW_INVITATION_TTL_HOURS` | `72` | Duración del enlace de invitación. |
| `TICKETFLOW_PUBLIC_BASE_URL` | `http://127.0.0.1:8000` | Dirección pública usada en los enlaces de los correos. |
| `TICKETFLOW_EXPORT_MAX_ROWS` | `5000` | Máximo de tickets por exportación. |
| `TICKETFLOW_FIXTURES_DIR` | `fixtures/` | Carpeta con los datos de prueba. |
| `TICKETFLOW_LOAD_FIXTURES` | `true` | Cargar los datos de prueba al arrancar. |
| `TICKETFLOW_COOKIE_SECURE` | `false` | Enviar las cookies solo por HTTPS. Actívalo en producción. |
| `TICKETFLOW_LOG_EMAILS` | `false` | Escribir los correos completos en el log (nivel `INFO`). Solo para desarrollo: incluyen códigos y enlaces de invitación. |
| `TICKETFLOW_LOG_LEVEL` | `INFO` | Nivel del log: `DEBUG`, `INFO`, `WARNING` o `ERROR`. |
| `TICKETFLOW_SCRYPT_N` | `16384` | Coste del hash de contraseñas (potencia de dos). |

## Endpoints

### API REST (`/api/v1`)

Los datos se envían y reciben en JSON. Salvo los marcados como **Público**, requieren `Authorization: Bearer <token>`. `{org}`, `{user}` e `{id}` son identificadores numéricos.

Errores comunes: `401` sin sesión válida, `403` sin permiso, `404` recurso inexistente o ajeno, `409` conflicto con una regla y `422` datos no válidos (sin repetir los valores enviados).

#### Autenticación

| Método y ruta | Acceso | Entrada | Respuesta |
|---|---|---|---|
| `POST /auth/register` | Público | `email`, `full_name`, `password` | `201` usuario; `409` correo ya registrado |
| `POST /auth/login` | Público | `email`, `password` | `200` `access_token`, `token_type`, `expires_in`; `401` |
| `POST /auth/logout` | Con sesión | — | `204` |
| `GET /auth/me` | Con sesión | — | `200` usuario |
| `POST /auth/password-recovery` | Público | `email` | `202`, exista o no la cuenta |
| `POST /auth/password-recovery/confirm` | Público | `email`, `code`, `new_password` | `204`; `400` código no válido |

#### Organizaciones

| Método y ruta | Acceso | Entrada | Respuesta |
|---|---|---|---|
| `POST /organizations` | Admin. global | `name` | `201`; `409` nombre repetido |
| `GET /organizations` | Admin. global | — | `200` lista |
| `GET /organizations/{org}` | Admin. global | — | `200` |
| `POST /organizations/{org}/deactivate` | Admin. global | — | `200` |

#### Usuarios e invitaciones

«Administradores» incluye al global (cualquier organización) y al de organización (solo la suya).

| Método y ruta | Acceso | Entrada | Respuesta |
|---|---|---|---|
| `GET /organizations/{org}/users` | Administradores | — | `200` lista |
| `POST /organizations/{org}/invitations` | Administradores | `email`, `role` | `201` (sin el token); `409` no invitable u organización desactivada |
| `POST /invitations/accept` | Público | `token`, `full_name`, `password` | `200` usuario; `400` invitación no válida |
| `PATCH /organizations/{org}/users/{user}/role` | Administradores | `role` | `200` usuario; `409` cuenta propia |
| `POST /organizations/{org}/users/{user}/deactivate` | Administradores | — | `200` usuario; `409` cuenta propia |
| `POST /organizations/{org}/users/{user}/reactivate` | Administradores | — | `200` usuario |

#### Tickets

La visibilidad por rol se detalla en [Tickets](#tickets).

| Método y ruta | Acceso | Entrada | Respuesta |
|---|---|---|---|
| `POST /tickets` | Con organización o admin. global | `title`, `description`; opcionales `priority`, `category`, `tags`, `organization_id` | `201` ticket |
| `GET /tickets` | Según visibilidad | [Filtros, orden y paginación](#búsqueda-filtros-orden-y-paginación) | `200` página de resultados |
| `GET /tickets/status-counts` | Según visibilidad | `organization_id` (opcional) | `200` número por estado y `total` |
| `GET /tickets/{id}` | Según visibilidad | — | `200` ticket |
| `PATCH /tickets/{id}` | Según visibilidad | Solo los campos que cambian | `200` ticket; `409` cerrado (clientes) |
| `PUT /tickets/{id}/status` | Agentes y administradores | `status` | `200` ticket |
| `PUT /tickets/{id}/assignee` | Agentes y administradores | `assignee_id` (`null` quita la asignación) | `200` ticket; `422` agente no válido |
| `DELETE /tickets/{id}` | Administradores | — | `204` |

#### Reportes y exportación

| Método y ruta | Acceso | Entrada | Respuesta |
|---|---|---|---|
| `GET /exports/tickets` | Según visibilidad | `format` (`csv`, `pdf`, `zip`), `filename`, filtros y orden de `GET /tickets` | Archivo |
| `GET /reports/monthly` | Agentes y administradores | `month` (`AAAA-MM`), `organization_id` | `200` informe |
| `GET /reports/monthly/export` | Agentes y administradores | `month`, `organization_id`, `format`, `filename` | Archivo |

#### Auditoría y notificaciones

| Método y ruta | Acceso | Entrada | Respuesta |
|---|---|---|---|
| `GET /audit` | Administradores | [Filtros](#auditoría), `page`, `page_size` | `200` página de entradas |
| `GET /notifications` | Con sesión (solo las propias) | `page`, `page_size` | `200` página de notificaciones |

#### Ejemplos

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"client@example.com","password":"Client-Demo-2026"}'

TOKEN=...   # el access_token de la respuesta anterior

curl "http://127.0.0.1:8000/api/v1/tickets?q=correo&status=open&sort=priority&dir=desc" \
  -H "Authorization: Bearer $TOKEN"

curl -OJ "http://127.0.0.1:8000/api/v1/exports/tickets?format=zip&filename=incidencias" \
  -H "Authorization: Bearer $TOKEN"
```

### Panel web (`/app`)

La sesión viaja en una cookie. Las rutas `POST` exigen el token CSRF del formulario.

| Método y ruta | Acceso | Función |
|---|---|---|
| `GET /app` | Con sesión | Datos del usuario y enlaces |
| `GET`, `POST /app/register` | Público | Registro |
| `GET`, `POST /app/login` | Público | Inicio de sesión |
| `POST /app/logout` | Con sesión | Cierre de sesión |
| `GET`, `POST /app/recover` | Público | Solicitud del código |
| `GET`, `POST /app/recover/confirm` | Público | Código y nueva contraseña |
| `GET /app/users` | Administradores | Usuarios de la organización y formulario de invitación |
| `POST /app/users/invite` | Administradores | Envío de la invitación |
| `GET`, `POST /app/invitations/accept` | Público (con el enlace) | Aceptación de una invitación |
| `GET /app/tickets` | Según visibilidad | Lista con búsqueda, filtros, orden y paginación |
| `GET`, `POST /app/tickets/new` | Con organización o admin. global | Creación de un ticket |
| `GET`, `POST /app/tickets/{id}/edit` | Según visibilidad | Consulta y edición |
| `GET /app/export` | Con organización o admin. global | Página de exportación |
| `GET /app/export/tickets` | Según visibilidad | Descarga de tickets |
| `GET /app/export/monthly` | Agentes y administradores | Descarga del resumen mensual |
| `GET /app/audit` | Administradores | Registro de auditoría |

Crear y desactivar organizaciones, cambiar roles, desactivar usuarios y eliminar tickets se hace por la API. Los estilos se sirven en `/app/static`.

## Organizaciones, usuarios y roles

Un usuario pertenece como máximo a una organización. El administrador global no pertenece a ninguna, igual que los clientes que se registran por su cuenta hasta que aceptan una invitación.

| Operación | Admin. global | Admin. de organización | Agente | Cliente |
|---|---|---|---|---|
| Crear, consultar y desactivar organizaciones | Sí | No | No | No |
| Listar, invitar, cambiar rol, desactivar y reactivar | En todas | Solo en la suya | No | No |

Reglas:

- Dentro de una organización se asignan los roles `org_admin`, `agent` y `client`. El rol `admin` no se puede asignar ni invitar.
- Nadie puede cambiar su propio rol ni desactivar su propia cuenta.
- Un administrador de organización recibe `404` al acceder a otra organización, como si no existiera.
- Un usuario desactivado no puede iniciar sesión ni recuperar la contraseña, y sus sesiones y códigos se anulan. Reactivarlo no los recupera.
- Desactivar una organización tiene el mismo efecto sobre todos sus usuarios e invalida sus invitaciones. No hay operación para reactivarla.

### Invitaciones

El correo contiene un enlace a `/app/invitations/accept?token=...` de un solo uso y con caducidad. Al aceptarlo, la persona indica su nombre y su contraseña.

- Se puede invitar a un correo nuevo o a una cuenta activa registrada por su cuenta y sin organización. En el segundo caso, aceptar sustituye su contraseña y cierra sus sesiones, porque el enlace demuestra quién es dueño del correo.
- Invitar otra vez al mismo correo desde la misma organización anula el enlace anterior.
- Si varias organizaciones invitan al mismo correo, se queda con la primera que acepte.

## Tickets

Cada ticket pertenece a una organización y tiene título, descripción, prioridad, estado, categoría, etiquetas, creador, agente asignado y fechas de creación, actualización y cierre (`closed_at`).

| Campo | Valores |
|---|---|
| `priority` | `low` (baja), `medium` (media, por defecto), `high` (alta), `urgent` (urgente) |
| `status` | `open` (abierto), `in_progress` (en progreso), `on_hold` (en espera), `resolved` (resuelto), `closed` (cerrado) |
| `category` | Texto libre de hasta 60 caracteres; `general` por defecto |
| `tags` | Hasta 10 etiquetas de hasta 40 caracteres |

La categoría y las etiquetas se guardan en minúsculas.

### Permisos

| Operación | Admin. global | Admin. de organización | Agente | Cliente |
|---|---|---|---|---|
| Ver, listar y contar | Todos | Los de su organización | Los de su organización | Solo los suyos |
| Crear | Indicando la organización | Sí | Sí | Sí |
| Editar título, descripción, prioridad, categoría y etiquetas | Sí | Sí | Sí | Los suyos, si no están cerrados |
| Cambiar estado y asignar agente | Sí | Sí | Sí | No |
| Eliminar | Sí | Sí | No | No |

- Un ticket que no puedes ver responde `404`.
- Quien no pertenece a ninguna organización (salvo el administrador global) recibe `403`.
- Solo se puede asignar un usuario activo con rol `agent` de la organización del ticket.
- Se permite pasar de cualquier estado a cualquier otro.
- Si se desactiva a un agente o deja de serlo, sus tickets que no estén resueltos ni cerrados quedan sin asignar.
- Una organización desactivada no admite tickets nuevos.
- Eliminar borra el ticket definitivamente; su número no se reutiliza.

### Búsqueda, filtros, orden y paginación

Parámetros de `GET /tickets`. Todos son opcionales y se combinan entre sí (deben cumplirse todos).

| Parámetro | Descripción |
|---|---|
| `q` | Texto contenido en el título o la descripción, sin distinguir mayúsculas ni tildes (por ello `n` también encuentra `ñ`) |
| `status`, `priority`, `category`, `tag` | Coincidencia exacta |
| `assignee_id`, `organization_id` | Por identificador; nunca amplían lo que puedes ver |
| `created_from`, `created_to` | Fechas `AAAA-MM-DD` en UTC, ambas incluidas |
| `sort` | `created_at` (por defecto), `updated_at`, `closed_at`, `id`, `organization_id`, `title`, `description`, `priority`, `status`, `category`, `tags`, `creator_id`, `creator_name`, `assignee_id`, `assignee_name` |
| `dir` | `desc` (por defecto) o `asc` |
| `page`, `page_size` | Página desde 1; tamaño de 1 a 100 (20 por defecto) |

La prioridad se ordena de baja a urgente y el estado según el orden de la tabla anterior. `tags` ordena por la primera etiqueta alfabética. Los valores vacíos van siempre al final.

Un parámetro desconocido o con un valor no válido devuelve `422`.

La respuesta incluye `items`, `total`, `page`, `page_size` y `pages`.

## Reportes y exportación

Las exportaciones y el informe aplican la misma visibilidad que el módulo de tickets.

### Exportación de tickets

- Incluye **todos** los tickets que cumplen los filtros; no se pagina (`page` y `page_size` no se admiten). Si superan el máximo configurado, se responde `422` en lugar de cortar el resultado.
- **CSV:** todos los campos, con nombres en español y fechas en UTC. UTF-8 con BOM y separado por comas; si tu hoja de cálculo espera punto y coma, impórtalo indicando el separador. Las celdas que empiezan por `=`, `+`, `-` o `@` llevan delante un apóstrofo para que no se ejecuten como fórmulas.
- **PDF:** título, estado, prioridad y fecha de creación.
- **ZIP:** el CSV y el PDF, con el mismo nombre que el archivo ZIP.
- **Nombre:** letras, números, espacios, `-`, `_` y puntos intermedios, hasta 100 caracteres. La extensión la pone el formato. Por defecto, `tickets-AAAA-MM-DD` o `informe-mensual-AAAA-MM`.

### Resumen mensual por agente

Lo pueden consultar agentes y administradores de su organización, y el administrador global de todas. Los clientes reciben `403`.

- **Abiertos:** tickets creados en el mes (UTC), sea cual sea su estado actual.
- **Cerrados:** tickets en estado `closed` cuya fecha de cierre cae en el mes. `resolved` no cuenta.
- Cada ticket se atribuye a quien lo tiene asignado **ahora**. Los que no tienen agente aparecen como «Sin asignar».
- Aparecen todos los agentes activos, aunque tengan cero, y cualquier otra persona con tickets en el mes.
- Reabrir un ticket borra su fecha de cierre, así que el informe de un mes pasado puede cambiar.

## Auditoría

Cada entrada guarda fecha, acción, usuario (identificador y correo), organización, elemento afectado y datos del cambio. Se guarda en la misma transacción que el cambio y no hay operaciones para modificarla ni borrarla.

| Acción (`action`) | Datos |
|---|---|
| `auth.registered`, `auth.login`, `auth.login_failed`, `auth.logout` | — |
| `auth.password_reset_requested`, `auth.password_reset` | — |
| `organization.created`, `organization.deactivated` | `name` |
| `user.invited` | `email`, `role` |
| `user.invitation_accepted` | `role`, `previous_role` |
| `user.role_changed` | `email`, `from`, `to` |
| `user.deactivated`, `user.reactivated` | `email` |
| `ticket.created`, `ticket.deleted` | Contenido del ticket |
| `ticket.updated` | `changes`: valor anterior y nuevo de cada campo que cambió (incluye estado y agente) |
| `export.tickets` | `file`, `filters`, `count` |
| `export.monthly_report` | `file`, `month`, `organization_id` |

Nunca se guardan contraseñas, tokens ni códigos. Las operaciones rechazadas o que no cambian nada no se registran, salvo los inicios de sesión fallidos, en los que `actor_email` es el correo con el que se intentó.

**Consulta:** `GET /api/v1/audit`, o `/app/audit` en el panel. El administrador global ve todo; el administrador de organización, solo las entradas de su organización; agentes y clientes reciben `403`. Filtros: `action`, `actor` (correo), `entity_type` (`user`, `organization`, `ticket`), `entity_id`, `organization_id`, `date_from`, `date_to`, `page` y `page_size` (50 por defecto). Las entradas más recientes aparecen primero.

## Notificaciones

| Evento | Destinatarios |
|---|---|
| Se asigna un ticket | El agente asignado |
| Cambia el estado de un ticket | Quien lo creó y el agente asignado |
| Se invita a un usuario | El correo invitado |

Nadie recibe avisos de sus propias acciones, y las cuentas desactivadas no reciben nada. Los correos se envían después de guardar el cambio: si el envío falla, el cambio se mantiene y el fallo queda en el log.

Cada usuario lista las suyas con `GET /api/v1/notifications` (`page`, `page_size`). Las de invitación no incluyen el enlace, que solo viaja por correo, y aparecen también en cuentas creadas al aceptarla.

## Log de la aplicación

Una línea JSON por entrada en la salida de error, con `timestamp`, `level`, `event` y `request_id`:

```json
{"timestamp": "2026-12-09T23:19:16.748441+00:00", "level": "INFO", "event": "http_request", "request_id": "656c4ec97654428aac77c934767d15ec", "method": "PUT", "path": "/api/v1/tickets/1/assignee", "status": 200, "duration_ms": 12.3}
```

| `event` | Contenido |
|---|---|
| `application_started` | Arranque |
| `http_request` | Método, ruta sin parámetros, código y duración |
| `audit` | Acción e identificadores, sin los datos del cambio |
| `email_sent`, `email_failed` | Asunto, sin la dirección |
| `unhandled_error` | Error no previsto con su traza; la respuesta es un `500` genérico |

Cada respuesta lleva la cabecera `X-Request-ID` para localizar sus líneas. La aplicación desactiva el log de accesos de Uvicorn, que es texto plano y recoge los parámetros de la dirección; los mensajes de arranque y parada de Uvicorn siguen en su formato.

## Comportamiento de seguridad

- **Registro:** siempre crea un usuario con rol `client` y sin organización; no se pueden elegir.
- **Correo:** se guarda en minúsculas y no distingue mayúsculas.
- **Contraseñas:** de 8 a 128 caracteres, almacenadas con scrypt y sal aleatoria.
- **Tokens:** JWT firmados (HS256) que caducan. Cada uno tiene un registro en base de datos, de modo que el cierre de sesión lo revoca de inmediato.
- **Código de recuperación:** 8 caracteres, de un solo uso, con caducidad y límite de intentos. Se guarda solo su HMAC. Pedir uno nuevo invalida el anterior, y cambiar la contraseña cierra todas las sesiones.
- **Panel:** la sesión viaja en una cookie `HttpOnly` y `SameSite=Lax`, y todos los formularios enviados con `POST` llevan protección CSRF.

## Correo

`EmailSender` (en `ticketflow/services/email.py`) es la interfaz de envío. La única implementación, `InMemoryEmailSender`, guarda los mensajes en su lista `outbox`; no se envía ningún correo real. Las pruebas la inyectan con `create_app(email_sender=...)`.

## Arquitectura

```
ticketflow/
  main.py          creación de la aplicación y arranque
  config.py        configuración desde variables de entorno
  database.py      SQLite en memoria
  logs.py          log estructurado
  security.py      hashes, tokens y códigos
  text.py          comparación de texto sin mayúsculas ni tildes
  labels.py        nombres en español de roles, prioridades y estados
  routers/         api/ (REST) y web/ (panel)
  services/        reglas de negocio, correo y carga de fixtures
  repositories/    acceso a datos
  models/          modelos SQLAlchemy
  schemas/         esquemas Pydantic
  templates/       plantillas Jinja2
fixtures/          datos de prueba en JSON
tests/             pruebas
```

## Limitaciones conocidas

- **Persistencia:** los datos se pierden al reiniciar y se vuelven a cargar desde `fixtures/`.
- **Concurrencia:** la base en memoria usa una única conexión, así que las peticiones que acceden a datos se atienden de una en una. Ejecuta un solo proceso; con varios, cada uno tendría su propia base.
- **Fuerza bruta:** no hay límite de frecuencia en el inicio de sesión, el registro ni la solicitud de códigos.
- **Enumeración de cuentas:** el registro responde `409` si el correo ya existe, por lo que permite saber si está registrado. La recuperación y el inicio de sesión no lo revelan en su respuesta.
- **Invitaciones:** no se pueden consultar ni cancelar las pendientes; una enviada a un correo equivocado sigue siendo válida hasta que caduca.
- **Búsqueda:** recorre todos los tickets visibles; es suficiente para datos en memoria, no para volúmenes grandes.
- **Exportaciones grandes:** se generan en memoria mientras la petición retiene la conexión; un PDF de 5000 tickets tarda unos segundos y las demás peticiones esperan.
- **Caracteres en el PDF:** las fuentes estándar solo cubren alfabetos de Europa occidental; el resto (por ejemplo, chino o emojis) aparece como `?`. El CSV los conserva.
- **Etiquetas en el panel:** se separan por comas. Una etiqueta creada por la API que contenga una coma se conserva mientras no edites ese campo; si lo editas, se divide.
- **Edición simultánea:** si dos personas guardan el mismo ticket, prevalece el último cambio.
- **Auditoría y notificaciones:** viven en memoria como el resto de datos, se pierden al reiniciar y crecen sin límite mientras la aplicación esté en marcha. Las notificaciones no se pueden marcar como leídas.
- **Enlaces de invitación:** el token viaja en la dirección. La aplicación no lo escribe en su log, pero un proxy intermedio podría registrarlo.
