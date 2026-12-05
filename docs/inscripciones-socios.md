# Consultas para asociarse

Página pública: `/hazte-socio/`, enlazada desde la presentación del radioclub y el pie de página como «Hazte socio». No aparece como otra sección de la barra superior.

Sólo solicita nombre y correo obligatorios, indicativo y mensaje opcionales, y confirmar que se ha leído la información de privacidad. No solicita DNI, domicilio, fecha de nacimiento ni autorizaciones de imagen. Es una consulta inicial: el club explica cuotas y condiciones y tramita el alta posteriormente.

En el menú lateral del administrador, **Consultas para asociarse**, los superusuarios activos pueden leer las consultas, añadir notas y marcar Pendiente, Contactado o Cerrado. No se crean cuentas ni se publican datos personales.

En **Configuración → Información para nuevos socios** se configura el correo de avisos y el texto de privacidad. El destinatario vacío desactiva avisos, pero las consultas siempre se guardan. Revisa y adapta el texto de privacidad a la gestión real del club antes de activar el formulario.

Configura en `.env` el SMTP del club: EMAIL_BACKEND, EMAIL_HOST, EMAIL_PORT, EMAIL_USE_TLS, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD y DEFAULT_FROM_EMAIL. Recrea web tras cambiar el entorno. Usa WAGTAILADMIN_BASE_URL=https://ea1rkv.com para el enlace del aviso. El correo contiene sólo referencia y enlace al administrador. No se envían correos automáticos al solicitante. El estado sent significa que el backend aceptó el mensaje, no garantiza recepción; failed indica fallo y not_configured que falta destinatario. Con backend de consola se escribe en logs y no se envía por SMTP.

Las consultas se conservan aunque falle el email. No hay reintentos automáticos; se pueden consultar siempre en el administrador. Incluye CSRF, honeypot, límite de frecuencia y prevención de consultas idénticas desde el mismo correo durante 24 horas. No almacena la IP. Los datos se incluyen en las copias de seguridad de la base de datos. El administrador puede eliminarlos cuando termine el seguimiento.

Despliega con git pull --ff-only y docker compose usando tus ficheros habituales con up -d --build. Las migraciones y traducciones se aplican en el flujo de producción existente.
