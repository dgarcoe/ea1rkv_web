# Filtro local de comentarios

Se activa al desplegar y aplicar las migraciones, sin claves ni servicios externos.
Los comentarios legítimos siguen pendientes de aprobación. El honeypot y el límite
de frecuencia existentes se mantienen.

El filtro marca como Spam los comentarios con cinco o más enlaces, publicidad
habitual de spam acompañada de un enlace, o repeticiones exactas (normalizando
mayúsculas y espacios) de los últimos 500 comentarios en Spam. No bloquea por
idioma ni por mencionar marcas, indicativos o temas de radio. No reclasifica los
comentarios antiguos automáticamente.

En «Comentarios del blog», el listado habitual oculta Spam. Para revisarlo, utiliza
el filtro Estado → Spam. Cambia el estado a Pendiente o Aprobado para recuperar un
comentario. El motivo del filtro aparece al editarlo; también puedes marcar como
Spam otros comentarios manualmente.

Sólo se eliminan comentarios que llevan más de 30 días marcados como Spam. La
limpieza se intenta una vez al día al visitar el blog o su listado de moderación.
Si no hay visitas, se ejecutará en la siguiente visita; no necesita otro contenedor.
También puede ejecutarse manualmente o mediante cron:

```sh
docker exec -u app ea1rkv_web python manage.py purge_comment_spam
```

La aprobación o recuperación cancela la eliminación. Si vuelves a marcar un
comentario como Spam, empiezan otros 30 días. No se eliminan pendientes, aprobados
ni rechazados.
