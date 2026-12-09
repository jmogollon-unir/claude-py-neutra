# TicketFlow

Plataforma de gestión de incidencias de soporte técnico para varias organizaciones.

**Módulos implementados:** 1. Autenticación y sesiones.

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

Se cargan al arrancar desde `fixtures/users.json`. Son credenciales de demostración: arranca con `TICKETFLOW_LOAD_FIXTURES=false` en cualquier entorno expuesto.

| Correo | Contraseña | Rol |
|---|---|---|
| `admin@example.com` | `Admin-Demo-2026` | Administrador global (`admin`) |
| `orgadmin@example.com` | `OrgAdmin-Demo-2026` | Administrador de organización (`org_admin`) |
| `agent@example.com` | `Agent-Demo-2026` | Agente de soporte (`agent`) |
| `client@example.com` | `Client-Demo-2026` | Cliente (`client`) |

## Configuración

Variables de entorno. Una variable vacía equivale a no definida.

| Variable | Por defecto | Descripción |
|---|---|---|
| `TICKETFLOW_SECRET_KEY` | aleatoria en cada arranque | Clave para firmar tokens y códigos. Mínimo 32 caracteres. |
| `TICKETFLOW_ACCESS_TOKEN_TTL_MINUTES` | `60` | Duración del token de acceso y de la sesión del panel. |
| `TICKETFLOW_RESET_CODE_TTL_MINUTES` | `15` | Duración del código de recuperación. |
| `TICKETFLOW_RESET_CODE_MAX_ATTEMPTS` | `5` | Intentos fallidos antes de bloquear un código. |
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

## Panel web

| Ruta | Página |
|---|---|
| `/app/register` | Registro |
| `/app/login` | Inicio de sesión |
| `/app/recover` | Solicitud del código |
| `/app/recover/confirm` | Código y nueva contraseña |
| `/app` | Datos del usuario y cierre de sesión (requiere sesión) |

## Comportamiento de seguridad

- **Registro:** siempre crea un usuario con rol `client`; el rol no se puede elegir.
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
- **Organizaciones:** los usuarios todavía no pertenecen a ninguna organización.
