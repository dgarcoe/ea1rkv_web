# Equipo editorial del blog (piloto)

Independiente de socios y operadores. No activar en producción: falta el login LDAP. No asociar usuarios preexistentes por nombre o correo. No cambiar el administrador local.

1. Crear los grupos urv-blog-redactores y urv-blog-editores. Crear aplicación y proveedor SCIM separados para el blog, restringidos a la unión de ambos grupos. Sin sincronización de grupos, ni cuentas técnicas.
2. En pruebas, con los índices de blog creados, ejecutar migrate. Configurar MEMBER_SCIM_ISSUER igual que en socios, BLOG_SCIM_ENABLED=true y BLOG_SCIM_TOKEN exclusivo (openssl rand -hex 32). Recrear web. Aplicar las restricciones HTTPS y de red del piloto de socios.
3. URL base https://pruebas.ea1rkv.com/integraciones/blog/scim/v2 y Bearer del blog. Conservar userName, externalId y active como en piloto-scim.md. Añadir mapeo de usuario para el atributo estándar userType:

       names = set(request.user.groups.values_list("name", flat=True))
       for role in ("urv-blog-editores", "urv-blog-redactores"):
           if role in names:
               return {"userType": role}
       return {"userType": ""}

4. Verificar el mapeo en la instalación real con cuentas ficticias. Enviar cambios de rol mediante PUT completo; PATCH solo admite active. Comprobar que retirar el último grupo envía baja y que cambiar de grupo actualiza userType. Un valor desconocido o ausente en PUT desactiva la cuenta editorial. No basta con apagar el proveedor para revocar permisos existentes.
5. Cada cuenta gestionada tiene nombre interno único y contraseña inutilizable. Los grupos locales reservados SCIM: urv-blog-redactores y SCIM: urv-blog-editores no deben modificarse manualmente. El primero puede crear y editar contenido propio, el segundo también editar y publicar en los árboles de blog existentes en todos los idiomas. Repetir PUT tras crear índices nuevos. No se asignan permisos sobre colecciones. Para revisión formal configurar en Wagtail un flujo de aprobación del grupo editor en cada índice.
