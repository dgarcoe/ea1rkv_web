En Recursos y en el blog, selecciona el texto y usa el enlace a un documento de Wagtail. Si ocupa todo un párrafo, se muestra una tarjeta. Usa «Título | Descripción» como texto del enlace para añadir una descripción. Si el enlace forma parte de una frase se conserva como enlace normal.

En la biblioteca de cada indicativo se usan el título y la descripción del elemento. Los PDF públicos muestran una miniatura; si no se pueden leer, sigue disponible la descarga. El tamaño se muestra cuando está disponible. En socios, Visualizar requiere la identificación habitual y cuenta como acceso al documento. No se crean miniaturas públicas de archivos privados.

Docker incorpora PDF.js al construir la imagen y lo sirve desde los estáticos del sitio. Sin Docker, reproduce la etapa pdfjs de docker/Dockerfile y copia assets/vendor/pdfjs a ea1rkv/static/vendor/pdfjs antes de collectstatic.
