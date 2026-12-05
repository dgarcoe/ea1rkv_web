# Solicitudes de socios con confirmación de correo

Acceso público: `/hazte-socio/`, botón en la barra superior, presentación de la portada y pie de página. Recoge nombre, correo, dirección, teléfono y DNI/NIE obligatorios; indicativo y mensaje opcionales. Incluye dos autorizaciones independientes, opcionales y desmarcadas: imagen en fotografías/vídeos y nombre/indicativo en listados y publicaciones. Se guarda la decisión de cada casilla y el texto mostrado, junto con el aviso de privacidad.

## Doble confirmación

1. La persona envía el formulario y se guarda como Pendiente de confirmar.
2. Recibe un correo con un enlace firmado y único que caduca en 48 horas. No incluye DNI, dirección ni el contenido de la solicitud.
3. El enlace abre una pantalla donde debe pulsar Confirmar correo. Abrir la URL no modifica datos: así los escáneres automáticos del correo no confirman solicitudes.
4. Se registra la fecha de confirmación y se avisa al club, si hay destinatario configurado. No se crea una cuenta ni se admite automáticamente al socio.

El enlace no permite cambiar los datos. Tras confirmar no vuelve a generar avisos. Reenviar el formulario con los mismos datos dentro de 24 horas reutiliza la solicitud pendiente y genera otro enlace, invalidando el anterior. Fuera de ese plazo se crea una solicitud nueva. Se limita a un correo por dirección cada cinco minutos y se mantiene el límite por origen del formulario. Si no recibe el mensaje, debe comprobar spam y volver a enviar el formulario respetando ese intervalo.

## Administración y configuración

Menú lateral **Consultas para asociarse**: sólo superusuarios activos. Muestra la verificación del correo, fecha, notas, estado de seguimiento y estado de los avisos. Las solicitudes anteriores aparecen como Anterior: sin verificar; no se les atribuye confirmación retroactiva ni se envían correos al migrar.

**Configuración → Información para nuevos socios**: destinatario del aviso interno y texto de protección de datos. La migración actualiza el texto configurado al facilitado por el club el 05/12/2026, en gallego. Las solicitudes anteriores conservan sus propios textos históricos. En Configuración → Información para nuevos socios hay tres grupos: Español, Galego y English. Cada uno permite editar título, presentación, instrucciones, botón, textos de las tres casillas, nota de autorizaciones opcionales y aviso de privacidad. La página muestra la versión correspondiente al idioma activo. El aviso gallego existente se conserva y se añaden traducciones iniciales al español e inglés. Cada nueva solicitud guarda el aviso y las autorizaciones exactos mostrados en ese idioma; editar los textos después no cambia los registros históricos. Los nombres de campos y mensajes de error/confirmación siguen usando las traducciones del sistema.

Configura SMTP real en `.env`: EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend, EMAIL_HOST, EMAIL_PORT, EMAIL_USE_TLS, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD y DEFAULT_FROM_EMAIL. Usa WAGTAILADMIN_BASE_URL=https://ea1rkv.com para los enlaces de confirmación y administración. Recrea web tras cambiar el entorno. Con backend de consola no se envía correo real: se escribe en logs. El destinatario vacío sólo desactiva avisos internos; los correos de confirmación al solicitante siguen siendo necesarios.

Si falla el correo de confirmación, se conserva la solicitud sin verificar y se muestra un error que invita a reintentarlo. Si falla el aviso interno después de confirmar, la confirmación se conserva y el administrador puede consultar la solicitud. No hay reintentos automáticos de avisos internos. El estado sent significa que el backend aceptó el mensaje, no garantiza entrega en bandeja.

Incluye CSRF, honeypot, enlaces firmados con caducidad y comprobación de token. No almacena la IP. Las solicitudes son privadas, no se incorporan al directorio público. Los datos forman parte de las copias de seguridad de la base de datos. Los administradores pueden eliminar las solicitudes que ya no deban conservarse.

## Despliegue

Actualiza con git pull --ff-only y reconstruye usando tus mismos ficheros Compose con up -d --build. Las migraciones y traducciones se aplican en el flujo de producción existente. No hacen falta nuevos servicios ni cambios en nginx. Para comprobar el circuito completo, envía una solicitud con un correo propio, verifica que llega la confirmación y que el aviso al club sólo sale después de confirmarla.


## Confirmación de correo temporalmente desactivada

Por defecto `MEMBERSHIP_REQUIRE_EMAIL_CONFIRMATION=False`: el formulario guarda la solicitud sin enviar correos ni exigir confirmación. Se revisa en **Consultas para asociarse**, incluyendo el filtro de pendientes de confirmar. El correo sigue sin verificar; no se marca como confirmado ni se admite automáticamente al solicitante. Tampoco se envía aviso al club en este modo. Las solicitudes anteriores se conservan.

Las instrucciones predeterminadas se actualizan en los tres idiomas. Si se personalizaron, se respetan: revisar el texto en Configuración → Información para nuevos socios para retirar referencias a la confirmación.

Para reactivar el flujo, configurar SMTP y pasar `MEMBERSHIP_REQUIRE_EMAIL_CONFIRMATION=True` al contenedor web (mediante su `env_file` o `environment`), recreándolo. Esto afecta a nuevos envíos; no manda correos retroactivamente.
