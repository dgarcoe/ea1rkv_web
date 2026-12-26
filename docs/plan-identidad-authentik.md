# Identidad del radioclub: Wagtail, Authentik y QuendAward Plus

Propuesta para pruebas, sin cambios de producción. Base: [modo LDAP de Plus](https://github.com/dgarcoe/QuendAward_Plus/blob/HEAD/docs/ldap.md), [alternativa OIDC](https://github.com/dgarcoe/QuendAward_Plus/blob/HEAD/docs/authentik.md), vistas de documentos y permisos de members. Confirmar en el VPS qué modo está activo antes de configurar nada.

## Decisión propuesta

Conservar la pantalla propia de cada aplicación. Authentik mantiene una cuenta por persona y verifica las credenciales por LDAPS. SCIM aprovisiona y desactiva el perfil local de cada aplicación. Las sesiones son independientes: iniciar sesión en la web no inicia sesión en Plus. No compartir cookies, contraseñas almacenadas ni tablas entre aplicaciones. Si se prioriza entrar una sola vez o usar MFA interactivo, elegir OIDC para ambas antes de implementar el login; requiere redirección y revisar los identificadores por proveedor. No encadenar LDAP y OIDC como alternativas automáticas.

| Grupo de Authentik | Área de socios | QuendAward | Administración |
|---|---|---|---|
| urv-socios | Sí | No | No |
| quendaward-operadores | No | Sí | No |
| Ambos | Sí | Sí | No |
| Ninguno | No | No | Sin derechos derivados |

No todos los socios operan ni todo operador invitado es socio. Mantener gestión de indicativos y coordinadores en Plus, y permisos editoriales y superusuarios en Wagtail. El administrador técnico local existente debe seguir entrando por /admin/ aunque falle Authentik. Probarlo antes del piloto. No activar un backend LDAP global que afecte al administrador.

## Alta, cambios y baja

1. La solicitud de la web solo inicia la revisión. Ni confirmar el correo ni cambiar el estado del formulario concede acceso. Tras la admisión, el administrador busca primero la identidad existente en Authentik y le asigna urv-socios. Añade quendaward-operadores solo si procede. No enviar DNI, domicilio, actas ni autorizaciones a Plus.
2. En modo LDAP usar la pareja identificador estable del directorio + uid de Authentik. Comprobar que externalId de SCIM y uid LDAP coinciden para una cuenta piloto. El id del recurso SCIM es local. No vincular por email, indicativo ni nombre; revisar conflictos manualmente. Admitir socios sin indicativo mediante usuario estable; acordar el cambio al obtenerlo sin perder el uid. Plus mantiene su requisito de indicativo.
3. Mantener un perfil de socio separado del usuario editorial, con vínculo único, estado activo y versión de acceso. No crear credenciales locales de socio. Cambiar correo o indicativo actualiza el perfil sin cambiar su identidad. No convertir automáticamente los correos históricos de descargas en cuentas.
4. Retirar un grupo revoca solo su aplicación. Desactivar la identidad revoca ambas tras sincronización. Invalidar sesiones mediante versión de acceso y verificar perfil activo en cada petición privada. Una reactivación exige nuevo login. Preservar QSOs e historial. Medir retraso real de SCIM, alertar de sincronización fallida y prever bloqueo local urgente; una baja aún no recibida no es instantánea.

## Entregas y aceptación

### 1. Inventario y piloto aislado
- Respaldar base, documentos y configuración; ensayar restauración. Inventariar cuentas, duplicados, roles, modo de Plus, emisor y certificados sin exportar secretos. Verificar acceso técnico de emergencia en ambas aplicaciones.
- Crear aplicación de prueba para Wagtail, grupo urv-socios y proveedor SCIM independiente. No ampliar el proveedor de operadores ni tocar sus tokens. Prever proveedor LDAP restringido a socios, base DN propia, TLS verificado y red interna. No publicar LDAP en Internet.
- Usar cuatro personas ficticias correspondientes a la tabla. Comparar uid con un operador piloto ya vinculado. No cambiar el dominio/emisor existente durante el piloto.

### 2. Aprovisionamiento sin acceso público
- Implementar en Django una ruta propuesta /integraciones/scim/v2/ con secreto exclusivo, desactivada por defecto. Contrastar descubrimiento, Users, filtros, paginación, POST, PUT, PATCH active y DELETE con el proveedor real. Reintentos idempotentes, bajas lógicas, conflictos 409, registros sin credenciales ni datos del formulario. Excluir grupos y cuentas técnicas.
- Aceptación: sincronizar dos veces sin duplicados, renombrar, retirar grupo y reactivar. Ninguna operación modifica usuarios administrativos. Comparar resultados con Authentik antes de abrir acceso.

### 3. Área privada y documentos
- Formulario propio en los tres idiomas. Limitar intentos, proteger con CSRF, rotar sesión y usar errores genéricos. Exigir perfil activo y vínculo verificado; denegar nuevos accesos si falla LDAP. Mantener separada la sesión editorial.
- Sustituir la comprobación compartida de members/views.py en listado y descarga, incluido el visor PDF. Validar siempre la revisión publicada. Comprobar que Nginx no sirve archivos privados directamente. Revisar si sigue siendo necesaria la declaración por descarga antes de retirarla. No confundir la cuenta con el registro de correos de descargas.
- Durante el piloto usar documentos de prueba. En el corte invalidar las sesiones antiguas de contraseña común sin dejar esa vía como alternativa. Verificar acceso directo denegado tras baja, cierre de sesión y reactivación, incluso con una URL guardada.

### 4. Despliegue gradual
- Variables independientes para sincronización y acceso. Primero sincronizar, después habilitar el piloto y por último cambiar el área de socios. Mantener Plus operativo sin modificaciones; evitar el corte durante actividades. No conectar bases de datos.
- Vigilar fallos de login, conflictos, desfase de bajas y errores de descarga. En caso de incidencia cerrar el área privada, mantener la web pública y /admin/, pausar el proveedor nuevo y recuperar la versión anterior sin borrar vínculos ni reabrir automáticamente la contraseña compartida.
- En una fase posterior valorar un panel personal con acceso a Plus. No importar roles ni exponer datos de operadores mediante consultas directas a su base.
