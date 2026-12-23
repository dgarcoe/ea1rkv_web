# Avisos por correo de comentarios pendientes

En Wagtail, abre **Configuración → Avisos de comentarios** y selecciona el sitio si hay varios. En **Destinatarios de avisos**, escribe los correos separados por líneas, comas o punto y coma. Guarda los cambios. La lista vacía desactiva los avisos; es independiente de las solicitudes de socios.

Se usa el mismo servidor SMTP y DEFAULT_FROM_EMAIL que para las solicitudes de socios. Los destinatarios reciben copia oculta y un enlace privado al comentario en el administrador. No se envía el contenido del comentario por correo.

Sólo se notifican comentarios nuevos pendientes. El spam, los formularios inválidos y los envíos bloqueados no generan avisos. Aprobar o rechazar no reenvía correos. Los comentarios anteriores no se notifican retroactivamente.

El envío ocurre después de guardar. Si SMTP falla, el comentario permanece pendiente; no hay reintento automático. Consulta los logs del servicio web buscando `Fallo de correo de comentario` o `Aviso de comentario enviado`. La aceptación SMTP no garantiza entrega en la bandeja de entrada: revisa también los registros de Resend.

Despliegue: actualiza la rama y reconstruye los servicios con los mismos archivos Compose que usas habitualmente. La nueva migración `blog.0007` debe aplicarse (el arranque de producción ya ejecuta las migraciones).

Para comprobarlo, configura los destinatarios y envía un comentario de prueba en una entrada con comentarios habilitados. Debe quedar pendiente en **Comentarios del blog** y llegar el aviso. Si la configuración SMTP aún falla para socios, también habrá que corregirla para estos avisos.
