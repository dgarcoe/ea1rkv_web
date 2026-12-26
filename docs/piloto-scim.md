# Piloto de socios: solo sincronización

Consultar [el plan](plan-identidad-authentik.md). Esta entrega no autentica, no habilita documentos y no modifica Plus. No desplegar en producción durante el piloto.

1. Preparar un entorno aislado con base vacía, dominio HTTPS de pruebas y acceso administrativo local comprobado. Anotar modo de Plus, emisor exacto y uid LDAP de prueba, sin copiar secretos. Comprobar que los dos grupos son independientes.
2. En el .env de pruebas configurar MEMBER_SCIM_ISSUER con el identificador de directorio estable (respetar barra final), MEMBER_SCIM_TOKEN con un secreto nuevo generado con openssl rand -hex 32 y MEMBER_SCIM_ENABLED=true. No reutilizar el token de Plus. Recrear web y ejecutar python manage.py migrate. Sin activar o con token inferior a 32 caracteres devuelve 404. Exigir HTTPS y restringir la ruta a Authentik en el proxy. Evitar registrar parámetros de consulta (los filtros pueden contener identificadores).
3. Crear proveedor SCIM independiente en Authentik, URL base https://DOMINIO-DE-PRUEBA/integraciones/scim/v2, autenticación Bearer. Limitar sincronización a personas del grupo piloto urv-socios, excluir cuentas técnicas y desactivar sincronización de grupos. El receptor confía en ese filtro: no valida pertenencia por LDAP. No habilitar si no se puede restringir.
4. Enviar userName, externalId = request.user.uid (64 caracteres hexadecimales minúsculos, comparar con LDAP), active booleano y opcionalmente emails con value. No enviar contraseñas ni datos de solicitudes. Para reemplazos usar PUT completo; PATCH solo admite active booleano. Buscar mediante userName eq "pilot" o externalId eq "…". No vincular por correo.
5. Con las cuatro identidades ficticias de la matriz del plan, sincronizar dos veces y comprobar que solo hay dos perfiles. Verificar en el contenedor web:
   
       python manage.py shell -c 'from ea1rkv.apps.members.models import MemberIdentity as M; print(M.objects.count(), M.objects.filter(active=True).count())'

6. Renombrar, retirar grupo y comprobar 2/1, después reactivar y comprobar 2/2. Medir demora. DELETE mantiene el perfil inactivo; reactivar con PUT al mismo id. Un POST distinto para el mismo uid o nombre ocupado devuelve 409: revisar manualmente. Si el proveedor no envía bajas o no recupera perfiles inactivos, detener el piloto. Confirmar que el administrador y los permisos de Plus no cambian.
7. Para parar, pausar proveedor, poner MEMBER_SCIM_ENABLED=false y recrear web. Los perfiles se conservan. Antes de pasar a acceso privado validar el intercambio real con la versión instalada de Authentik.

Pruebas locales: python manage.py test ea1rkv.apps.members
