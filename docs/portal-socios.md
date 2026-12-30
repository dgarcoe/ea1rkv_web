# Portal de socios y junta · piloto

Solo en la rama de integración y en una instancia aislada con datos ficticios. El modo predeterminado mantiene el acceso antiguo. Preparar primero [SCIM de socios](piloto-scim.md). La junta también debe estar en urv-socios. No usar el proveedor de operadores.

1. Preparar un proveedor LDAPS interno en Authentik con acceso limitado a urv-socios, Direct bind y Direct search del propio registro. Comprobar que cn es el usuario y uid coincide exactamente con externalId de SCIM. No requiere cuenta de búsqueda global. El certificado debe cubrir el nombre usado desde web. Solo admite contraseña sin desafío interactivo; no desactivar MFA de cuentas existentes para probarlo.
2. En el .env de pruebas configurar, sustituyendo los ejemplos:

       CLUB_PORTAL=true
       CLUB_LDAP_HOST=socios-ldap.internal
       CLUB_LDAP_PORT=636
       CLUB_LDAP_BASE=dc=socios,dc=internal
       CLUB_LDAP_CA=/run/certs/socios-ca.pem
       CLUB_BOARD_UIDS=uid_de_64_caracteres
       CLUB_PASSWORD_URL=https://ea1rfi.es/authentik/if/user/

   Montar la CA de pruebas como solo lectura en web, u omitir CLUB_LDAP_CA si la CA ya es de confianza. Verificar la URL HTTPS de ajustes de Authentik; puede requerir autenticación de nuevo. El enlace se oculta si se omite. Usar el mismo MEMBER_SCIM_ISSUER que en el piloto. CLUB_BOARD_UIDS contiene los uid del directorio separados por comas, nunca los UUID locales ni los indicativos. Verificar cada titular antes de añadirlo. El acceso a gestión incluye los datos de contacto.
3. Reconstruir web con requirements/base.txt, ejecutar python manage.py migrate y actualizar estáticos en pruebas. Verificar HTTPS, cookies seguras y límites de peticiones del proxy para el login. No compartir caché de páginas privadas. La aplicación limita los intentos por usuario. Probar /socios/, /gl/socios/ y /en/socios/.
4. El primer UID autorizado puede entrar en Gestión de socios sin ficha para crear la suya. Seleccionar una identidad sincronizada, asignar número único, nombre e indicativo opcional. Probar también un usuario ordinario. La admisión es local: no crea cuentas en Authentik. Las suspensiones locales invalidan sesiones del portal y no cambian QuendAward ni el blog. Para retirar permisos de junta quitar el UID y recrear web. Para bloquear también el acceso personal, suspender después la ficha o desactivar en Authentik y comprobar SCIM.
5. Validar lectura de PDF, enlace directo, cambios de contacto y baja. Las sesiones duran ocho horas. Los eventos de acceso al fichero (incluidas vistas previas), altas, suspensiones y cambios de contacto se registran en PortalEvent. Los documentos publicados existentes son comunes a todos los socios con ficha activa. No subir actas exclusivas de junta. La gestión de ficheros sigue en Wagtail.
6. Si se detiene el piloto, cerrar primero el acceso externo. CLUB_PORTAL=false recupera el sistema anterior, incluida la contraseña compartida si sigue configurada. No usarlo para bloquear el portal en producción. No borrar los volúmenes.
