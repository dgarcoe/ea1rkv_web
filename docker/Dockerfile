# Development Dockerfile for EA1RKV Wagtail site
FROM node:22-alpine AS pdfjs
WORKDIR /pdf
RUN npm pack pdfjs-dist@5.4.624 --ignore-scripts --silent > archive.txt \
    && tar -xzf "$(cat archive.txt)" \
    && mkdir -p assets/vendor/pdfjs \
    && cp package/LICENSE assets/vendor/pdfjs/ \
    && for file in pdf pdf.worker; do sed '/sourceMappingURL=/d' package/build/$file.mjs > assets/vendor/pdfjs/$file.js; done

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    gcc \
    libjpeg62-turbo-dev \
    zlib1g-dev \
    libwebp-dev \
    postgresql-client \
    git \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/dev.txt

# Application code
COPY . .
COPY --from=pdfjs /pdf/assets /opt/pdf-assets

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
