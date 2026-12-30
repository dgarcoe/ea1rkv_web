# Junta · Cuentas y permisos

Piloto en la rama de integración. Preparar [portal](portal-socios.md), [socios SCIM](piloto-scim.md) y [blog SCIM](blog-scim.md). El responsable inicial necesita una identidad activa sincronizada y su UID en CLUB_BOARD_UIDS. No se asigna junta desde esta pantalla.

En Authentik crear una cuenta de servicio específica y un token API exclusivo. Dar visibilidad de los usuarios que deben comprobarse (incluidos operadores invitados para evitar duplicados), creación de usuarios internos y lectura/adición/retirada de miembros solo en los cuatro grupos gestionados. No dar superusuario, cambios de contraseña, edición global de usuarios ni gestión de grupos privilegiados. Usar grupos directos sin padres, sin roles administrativos. Comprobar los permisos efectivos con cuentas ficticias. No reutilizar el token SCIM. No subir secretos al repositorio.

Configurar en el .env del piloto (ejemplos de URL, verificar prefijo y flujo):

    CLUB_DIRECTORY_ENABLED=true
    CLUB_DIRECTORY_URL=https://ea1rfi.es/authentik
    CLUB_DIRECTORY_TOKEN=token_exclusivo
    CLUB_GROUP_MEMBER=uuid_de_urv-socios
    CLUB_GROUP_WRITER=uuid_de_urv-blog-redactores
    CLUB_GROUP_EDITOR=uuid_de_urv-blog-editores
    CLUB_GROUP_OPERATOR=uuid_del_grupo_operadores_de_QuendAward
    CLUB_ACTIVATION_URL=https://ea1rfi.es/authentik/if/flow/flujo-de-recuperacion/

La URL base no lleva /api/v3. Usar UUID de grupo distintos, no nombres. La última URL es opcional: corresponde al inicio público de recuperación de Authentik, nunca a un enlace personal ni a una clave. Comprobar que ese flujo permite establecer contraseña a usuarios recién creados y que funcionan tanto el correo de Django como el de Authentik. La web envía instrucciones y el usuario solicita su propio enlace; no se transmite una contraseña.

En el Compose aislado reconstruir web, aplicar python manage.py migrate y recrear web con las variables anteriores. Comprobar desde el contenedor que se alcanza la API por HTTPS sin redirecciones.

## Operativa en /socios/directory/

1. Buscar el usuario exacto antes de crear. Comprobar con la persona nombre, usuario y correo. Si ya opera en QuendAward, conceder Área de socios a su cuenta existente. No fusionar por correo ni por indicativo.
2. Si no existe, crear la cuenta. La única pertenencia solicitada al crear es socios. Las coincidencias de usuario o correo visibles bloquean el alta; ante duda revisar en Authentik. No hay creación automática desde el formulario público.
3. Actualizar estado hasta que se reciba SCIM. En Gestión de socios completar el número y ficha local. Enviar instrucciones de acceso al correo de la cuenta desde Cuentas y permisos. Los cambios de grupos no crean fichas por sí solos.
4. Activar redacción, edición u operador por separado. Edición prevalece sobre redacción. Para quitar todo el acceso editorial retirar ambos grupos. Verificar los resultados de QuendAward dentro de Plus: el panel comprueba su grupo en Authentik, no su base de datos. No modifica coordinadores ni gestores de indicativos.
5. Para baja inmediata del portal, suspender primero la ficha local. Retirar después los grupos que correspondan. Una baja de socios no da de baja al operador. Para reactivar comprobar también el estado local. No se borran cuentas ni historial.
6. Si una operación falla o queda pendiente, buscar de nuevo antes de repetir: el directorio podría haber completado la petición. El historial indica respuesta de la API, no entrega del correo o finalización de SCIM. En conflictos de reactivación consultar el piloto SCIM. Para cerrar solo esta función poner CLUB_DIRECTORY_ENABLED=false, recrear web y revocar el token.
