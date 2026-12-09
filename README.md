# TicketFlow

Plataforma de gestión de incidencias de soporte técnico para varias organizaciones.

**Módulos implementados:** 1. Autenticación y sesiones. 2. Organizaciones, usuarios y roles.

**Pila:** Python 3.15.3, FastAPI, SQLAlchemy 2 sobre SQLite en memoria, Jinja2, Pydantic v2 y pytest.

## Puesta en marcha

```bash
python3.15 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

TICKETFLOW_LOG_EMAILS=true uvicorn --factory ticketflow.main:create_app --reload
```

| Dirección | Contenido |
|---|---|
| <http://127.0.0.1:8000/app> | Panel web |
| <http://127.0.0.1:8000/docs> | Documentación interactiva de la API |

Pruebas (los avisos se tratan como errores):

```bash
pytest
```

## Usuarios de prueba

Se cargan al arrancar desde `fixtures/organizations.json` y `fixtures/users.json`. Son credenciales de demostración: arranca con `TICKETFLOW_LOAD_FIXTURES=false` en cualquier entorno expuesto.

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
| `TICKETFLOW_FIXTURES_DIR` | `fixtures/` | Carpeta con los datos de prueba. |
| `TICKETFLOW_LOAD_FIXTURES` | `true` | Cargar los datos de prueba al arrancar. |
| `TICKETFLOW_COOKIE_SECURE` | `false` | Enviar las cookies solo por HTTPS. Actívalo en producción. |
| `TICKETFLOW_LOG_EMAILS` | `false` | Escribir los correos en el log. Solo para desarrollo: incluyen los códigos. |
| `TICKETFLOW_SCRYPT_N` | `16384` | Coste del hash de contraseñas (potencia de dos). |

## API de autenticación

Base: `/api/v1/auth`. Los endpoints protegidos requieren `Authorization: Bearer <token>`.

| Método y ruta | Cuerpo (JSON) | Respuesta |
|---|---|---|
| `POST /register` | `email`, `full_name`, `password` | `201` usuario; `409` correo ya registrado |
| `POST /login` | `email`, `password` | `200` `access_token`, `token_type`, `expires_in`; `401` |
| `POST /logout` (protegido) | — | `204` |
| `GET /me` (protegido) | — | `200` usuario; `401` |
| `POST /password-recovery` | `email` | `202`, exista o no la cuenta |
| `POST /password-recovery/confirm` | `email`, `code`, `new_password` | `204`; `400` código no válido |

Los datos mal formados devuelven `422`, sin repetir en la respuesta los valores enviados.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"client@example.com","password":"Client-Demo-2026"}'
```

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

### API

Todos los endpoints requieren `Authorization: Bearer <token>`, salvo aceptar una invitación. `{org}` y `{user}` son identificadores numéricos.

| Método y ruta (bajo `/api/v1`) | Cuerpo | Respuesta |
|---|---|---|
| `POST /organizations` | `name` | `201`; `409` nombre repetido |
| `GET /organizations` | — | `200` lista |
| `GET /organizations/{org}` | — | `200` |
| `POST /organizations/{org}/deactivate` | — | `200` |
| `GET /organizations/{org}/users` | — | `200` lista |
| `POST /organizations/{org}/invitations` | `email`, `role` | `201` (sin el token); `409` no invitable |
| `POST /invitations/accept` | `token`, `full_name`, `password` | `200` usuario; `400` invitación no válida |
| `PATCH /organizations/{org}/users/{user}/role` | `role` | `200` usuario |
| `POST /organizations/{org}/users/{user}/deactivate` | — | `200` usuario |
| `POST /organizations/{org}/users/{user}/reactivate` | — | `200` usuario |

Sin permiso se responde `403`; un recurso inexistente o ajeno, `404`; y `409` si la operación choca con una regla (por ejemplo, sobre la propia cuenta).

### Invitaciones

El correo contiene un enlace a `/app/invitations/accept?token=...` de un solo uso y con caducidad. Al aceptarlo, la persona indica su nombre y su contraseña.

- Se puede invitar a un correo nuevo o a una cuenta activa registrada por su cuenta y sin organización. En el segundo caso, aceptar sustituye su contraseña y cierra sus sesiones, porque el enlace demuestra quién es dueño del correo.
- Invitar otra vez al mismo correo desde la misma organización anula el enlace anterior.
- Si varias organizaciones invitan al mismo correo, se queda con la primera que acepte.

## Panel web

| Ruta | Página |
|---|---|
| `/app/register` | Registro |
| `/app/login` | Inicio de sesión |
| `/app/recover` | Solicitud del código |
| `/app/recover/confirm` | Código y nueva contraseña |
| `/app` | Datos del usuario y cierre de sesión (requiere sesión) |
| `/app/users` | Usuarios de la organización y formulario de invitación. El administrador global elige antes la organización |
| `/app/invitations/accept` | Aceptación de una invitación |

Crear y desactivar organizaciones, cambiar roles y desactivar usuarios se hace por la API.

## Comportamiento de seguridad

- **Registro:** siempre crea un usuario con rol `client` y sin organización; no se pueden elegir.
- **Correo:** se guarda en minúsculas y no distingue mayúsculas.
- **Contraseñas:** de 8 a 128 caracteres, almacenadas con scrypt y sal aleatoria.
- **Tokens:** JWT firmados (HS256) que caducan. Cada uno tiene un registro en base de datos, de modo que el cierre de sesión lo revoca de inmediato.
- **Código de recuperación:** 8 caracteres, de un solo uso, con caducidad y límite de intentos. Se guarda solo su HMAC. Pedir uno nuevo invalida el anterior, y cambiar la contraseña cierra todas las sesiones.
- **Panel:** la sesión viaja en una cookie `HttpOnly` y `SameSite=Lax`, y todos los formularios llevan protección CSRF.

## Correo

`EmailSender` (en `ticketflow/services/email.py`) es la interfaz de envío. La única implementación, `InMemoryEmailSender`, guarda los mensajes en su lista `outbox`; no se envía ningún correo real. Las pruebas la inyectan con `create_app(email_sender=...)`.

## Arquitectura

```
ticketflow/
  main.py          creación de la aplicación y arranque
  config.py        configuración desde variables de entorno
  database.py      SQLite en memoria
  security.py      hashes, tokens y códigos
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
- **Enlaces en los logs:** el token de invitación viaja en la dirección, así que el log de accesos del servidor lo registra.
