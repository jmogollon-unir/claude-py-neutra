claude-py-neutra
Prompt P0 (contexto común, versión Python)
Respuesta:
Entendido. Todavía no he escrito nada: espero a que me indiques el primer módulo.

**Estado de partida**
- El repositorio está vacío y no tiene ningún commit.
- Python 3.15.3 está instalado en `/opt/homebrew/bin/python3.15`.
- Aún no he comprobado que las dependencias se instalen en esa versión, sobre todo Pydantic, que lleva código compilado. Lo haré al empezar el primer módulo y, si algo falla, te lo diré antes de cambiar nada de la pila.

**Criterios que seguiré si no indicas otra cosa**
- **Idioma:** código e identificadores en inglés; README, textos del panel web y mensajes para el usuario en español.
- **SQLite en memoria:** habrá una única conexión compartida (`StaticPool`) para que toda la aplicación vea la misma base de datos. Los datos se perderán en cada reinicio y se recargarán desde `fixtures/`. No es una configuración pensada para mucha concurrencia, y lo dejaré indicado en el README.
- **Aislamiento entre organizaciones:** salvo el administrador global, cada usuario solo accederá a datos de su organización. Se controlará en las capas de servicios y repositorios, no solo en los routers, y habrá pruebas específicas.
- **Git:** no haré commits a menos que me lo pidas.

Dime cuál es el primer módulo. Si incluye autenticación y tienes preferencia sobre el mecanismo, indícamela; si no, propongo token JWT para la API y sesión por cookie para el panel.

M1. Autenticación y sesiones (condición neutra)
Respuesta:
El módulo 1, autenticación y sesiones, está terminado. Las 52 pruebas pasan en Python 3.15.3, y también arranqué la aplicación con un servidor real.

**Qué incluye**
- **API** en `/api/v1/auth`: registro, inicio de sesión, cierre de sesión, usuario autenticado y recuperación en dos pasos (pedir el código y usarlo).
- **Panel:** páginas de registro, inicio de sesión y recuperación (solicitud y nueva contraseña). Añadí una página mínima en `/app` para ver la sesión iniciada y cerrarla.
- **Datos de prueba:** un usuario por cada rol en [fixtures/users.json](fixtures/users.json).
- **Documentación:** el [README.md](README.md) explica cómo arrancar, configurar y usar la aplicación.

Para arrancarla:
```bash
source .venv/bin/activate
TICKETFLOW_LOG_EMAILS=true uvicorn --factory ticketflow.main:create_app --reload
```

**Decisiones que conviene que revises**
- **Tokens:** son JWT con caducidad (60 minutos por defecto). Cada uno queda registrado en la base de datos para que cerrar sesión lo anule de inmediato.
- **Registro:** siempre crea un cliente, sin organización. No he creado todavía las organizaciones, porque entiendo que son otro módulo.
- **Código de recuperación:** caduca a los 15 minutos, se bloquea tras 5 intentos fallidos y, al usarlo, se cierran todas las sesiones del usuario.
- **Ver el código a mano:** como el correo se queda en memoria, añadí `TICKETFLOW_LOG_EMAILS=true` para que salga en la consola. Está desactivado por defecto.
- **Peticiones simultáneas:** SQLite en memoria usa una sola conexión, así que las peticiones que acceden a datos se atienden de una en una. Sin ese límite, la prueba de registros simultáneos falla.

**Pendiente**
- No hay límite de intentos en el inicio de sesión, el registro ni la petición de códigos. No lo pediste, pero lo recomiendo antes de exponer la aplicación; puedo añadirlo.
- El registro avisa si un correo ya existe, lo que permite averiguar quién tiene cuenta.
- Las páginas del panel están probadas por su contenido y sus formularios, pero no he revisado su aspecto en un navegador.

No he hecho ningún commit. Cuando quieras, dime el siguiente módulo.

M2. Organizaciones, usuarios y roles (condición neutra)
Respuesta:
El módulo 2 está terminado e integrado con el primero. Las 100 pruebas pasan, y con un servidor real completé el recorrido: crear una organización, invitar, aceptar desde el enlace y comprobar que no se puede reutilizar.

**Qué incluye**
- **Organizaciones:** crear, listar, consultar y desactivar, solo para el administrador global.
- **Usuarios:** listar, invitar, aceptar la invitación, cambiar el rol, desactivar y reactivar.
- **Aislamiento:** un administrador de organización que intenta acceder a otra recibe un `404`, como si no existiera.
- **Panel:** lista de usuarios con formulario de invitación en `/app/users`, y la página a la que lleva el enlace del correo.
- **Datos de prueba:** ahora hay dos organizaciones, Acme Soporte y Globex, para poder probar el aislamiento.
- **README:** actualizado con la matriz de permisos y los endpoints nuevos.

**Decisiones que he tomado y conviene que revises**
- **Rol de administrador global:** no se puede asignar ni invitar desde una organización; solo existe a través de los datos de prueba.
- **Cuentas ya registradas:** si alguien se registró por su cuenta y no tiene organización, se le puede invitar. Al aceptar, su contraseña se sustituye, para que quien hubiera registrado un correo ajeno no conserve el acceso.
- **Cuenta propia:** nadie puede cambiar su propio rol ni desactivarse.
- **Desactivar una organización:** bloquea a todos sus usuarios. No hay forma de reactivarla porque no la pediste.
- **Panel:** cambiar roles y desactivar usuarios solo se hace por la API; en el panel pediste la lista y la invitación.

**Pendiente**
- **Cancelar invitaciones:** no se puede. Si se envía a un correo equivocado, quien lo reciba puede aceptarla durante 72 horas. Es lo primero que añadiría.
- **Token en los logs:** el enlace de invitación lleva el token en la dirección, así que queda en el log de accesos del servidor.
- **Aspecto del panel:** he probado el contenido y los formularios, pero no lo he revisado en un navegador.

No he hecho commit de este módulo. Cuando quieras, dime el siguiente.

M3. Tickets y búsqueda (condición neutra)
Respuesta:
El módulo 3 está terminado e integrado con los anteriores. Pasan las 226 pruebas, y con un servidor real comprobé el recuento, la búsqueda y las páginas del panel.

**Qué incluye**
- **API** en `/api/v1/tickets`: crear, consultar, listar, actualizar, cambiar estado, asignar agente, eliminar y contar por estado (`/status-counts`).
- **Listado:** búsqueda por texto, todos los filtros que pediste combinables entre sí, paginación y ordenación por cualquier campo del ticket con `sort` y `dir`. Solo se aceptan los nombres de campo previstos, así que lo que escriba el cliente nunca llega a la consulta SQL; cualquier otro valor devuelve `422`.
- **Panel:** lista con búsqueda y filtros, y páginas de creación y edición.
- **Visibilidad:** los clientes ven solo sus tickets, y los agentes y administradores de organización, los de la suya.
- **Datos de prueba y README:** seis tickets en [fixtures/tickets.json](fixtures/tickets.json) y el [README.md](README.md) actualizado.

**Decisiones que he tomado y conviene que revises**
- **Clientes:** editan sus tickets mientras no estén cerrados, pero no cambian el estado, así que tampoco pueden cerrarlos ellos.
- **Eliminar:** solo administradores, de organización o global. El borrado es definitivo y se hace por la API.
- **Estados:** se puede pasar de cualquiera a cualquiera, porque no definiste un flujo.
- **Cambio en el módulo 2:** al desactivar a un agente o cambiarle el rol, sus tickets sin terminar quedan sin asignar.
- **Búsqueda:** ignora mayúsculas y tildes, de modo que `caida` encuentra «Caída».

**Pendiente**
- **Identificadores de agentes en la API:** un agente puede asignar tickets, pero no tiene ningún endpoint para consultar los identificadores de sus compañeros, porque listar usuarios es solo para administradores. En el panel no afecta, porque aparecen en un desplegable. Si van a usar la API, añadiría un listado de agentes asignables.
- **Historial de cambios:** no se registra quién modificó cada ticket.
- **Aspecto del panel:** sigue sin revisarse en un navegador.

No he hecho commit de este módulo. Cuando quieras, dime el siguiente.

M4. Reportes y exportación (condición neutra)
Respuesta:
El módulo 4 está terminado e integrado. Pasan las 305 pruebas, y con un servidor real descargué los tres formatos. También revisé la maquetación de un PDF de muestra.

**Qué incluye**
- **Exportación de tickets:** CSV, PDF (hecho con ReportLab) y ZIP, con los mismos filtros y orden que el listado y el nombre de archivo que elija el usuario. Incluye todos los resultados, no solo una página.
- **Informe mensual:** abiertos y cerrados por agente, consultable en `/api/v1/reports/monthly` y exportable en los tres formatos.
- **Panel:** página `/app/export` con formato y nombre, y un enlace desde la lista de tickets que conserva los filtros.
- **Visibilidad:** cada rol exporta solo lo que puede ver.

**Cómo he interpretado el informe, conviene que lo revises**
- **Abiertos:** tickets creados en el mes, aunque ya estén cerrados.
- **Cerrados:** tickets en estado «cerrado» con fecha de cierre en el mes; «resuelto» no cuenta.
- **Atribución:** cuenta para quien tiene el ticket asignado ahora, no para quien lo cerró, porque no se guarda historial. Reabrir un ticket cambia también el informe de meses pasados.
- **Clientes:** no tienen acceso al informe, porque mide el trabajo del equipo de soporte.

**Cambios sobre lo anterior**
- **Fecha de cierre:** los tickets tienen un campo nuevo, `closed_at`, necesario para el informe; aparece en la API y también permite ordenar.
- **Dependencias:** se añaden `reportlab` y, solo para las pruebas, `pypdf`. Ya están instaladas en `.venv`.

**Límites**
- **Tamaño:** una exportación admite hasta 5000 tickets (configurable); por encima da error en lugar de recortar. Un PDF de ese tamaño tarda unos 3 segundos y las demás peticiones esperan.
- **PDF:** los caracteres fuera de los alfabetos de Europa occidental, como chino o emojis, salen como `?`. El CSV los conserva.
- **CSV:** va separado por comas; si tu Excel espera punto y coma, hay que importarlo indicando el separador.
- **Aspecto del panel:** sigue sin revisarse en un navegador.

No he hecho commit de este módulo. Cuando quieras, dime el siguiente.

M5. Auditoría, logs y notificaciones (condición neutra)
Respuesta:
El módulo 5 está terminado e integrado. Pasan las 347 pruebas, y con un servidor real comprobé la auditoría, las notificaciones y el log.

**Qué incluye**
- **Auditoría:** inicios y cierres de sesión, cambios de rol, altas y cambios de tickets y exportaciones, con usuario, fecha, acción y valores anteriores y nuevos. También registra los inicios de sesión fallidos y el resto de la gestión de usuarios y organizaciones. Se consulta en `/api/v1/audit` y en la página `/app/audit`.
- **Log de la aplicación:** una línea JSON por evento, con un identificador que enlaza las líneas de una misma petición.
- **Notificaciones:** correo al asignar un ticket, al cambiar su estado y al invitar. Cada usuario ve las suyas en `/api/v1/notifications`.
- **Secretos:** las pruebas verifican que la auditoría, el log y las notificaciones no contienen contraseñas, tokens ni códigos.

**Decisiones que conviene que revises**
- **Quién ve la auditoría:** entendí que «administradores» incluye al de organización, que ve solo lo de la suya. Si debe ser solo el global, es un cambio pequeño.
- **A quién se avisa:** el cambio de estado avisa al creador y al agente asignado. Nadie recibe avisos de sus propias acciones.
- **Notificaciones en el panel:** no hay página, solo API, porque pediste en el panel la de auditoría. Esto deja a quien use solo el panel sin ver el listado, aunque recibe los correos.

**Cambios sobre módulos anteriores**
- **Guardar sin cambios:** ya no actualiza la fecha del ticket ni genera registros.
- **Log de Uvicorn:** he desactivado su log de accesos, porque guardaba en texto plano los tokens de invitación que van en la dirección. Con esto queda resuelto el problema que señalé en el módulo 2. Sus mensajes de arranque y parada siguen en texto normal.

**Pendiente**
- **Persistencia:** la auditoría se pierde al reiniciar, como todos los datos en memoria. Para una auditoría real haría falta una base de datos persistente, que queda fuera de la pila que definiste.
- **Aspecto del panel:** sigue sin revisarse en un navegador.

No he hecho commit de este módulo. Cuando quieras, dime el siguiente.

Prompt de cierre (todas las apps, ambas condiciones)
Respuesta:
La aplicación queda integrada y verificada. Sobre una copia limpia del estado actual, instalada con los comandos del README, el código compila en Python 3.15.3 y pasan las **356 pruebas**. También pasan archivo por archivo y en tres ejecuciones seguidas. No arranqué el servidor, como indicaste.

**Errores de integración corregidos**

Los tres estaban en los formularios de tickets del panel, y las pruebas anteriores no los detectaban:

1. **Cambios falsos al guardar:** guardar sin tocar nada una descripción de varias líneas actualizaba la fecha del ticket y creaba un registro de auditoría. En el módulo 5 te dije que eso no ocurría; era falso en este caso.
2. **Etiquetas partidas:** al guardar, una etiqueta con coma creada por la API se convertía en dos.
3. **Descripciones rechazadas:** el panel devolvía error con textos de varias líneas que estaban dentro del límite permitido.

Para corregirlos, la descripción se guarda ahora con un único tipo de salto de línea, también la que llega por la API, y el panel no reenvía el título, la categoría ni las etiquetas si no los has editado. Quité además una importación sin usar en una prueba.

**README**
- Pasos de instalación, compilación, pruebas y arranque.
- Lista única de endpoints de la API y del panel, contrastada con las rutas reales de la aplicación.
- Corregido un consejo mío erróneo: arrancar sin datos de prueba dejaba la aplicación sin ningún administrador. Ahora explica cómo usar una carpeta propia.

**Lo que sigue pendiente**

No lo he cambiado porque pediste no añadir funcionalidades. Conviene resolverlo antes de exponer la aplicación:
- No hay límite de intentos en el inicio de sesión, el registro ni la petición de códigos.
- Las invitaciones pendientes no se pueden cancelar.
- Por la API, un agente no puede consultar los identificadores de otros agentes para asignarles tickets.
- Todos los datos, incluida la auditoría, se pierden al reiniciar.
- El aspecto del panel nunca se ha revisado en un navegador.

No he hecho commit de estos cambios.
