# Deploy

Production-развёртывание намеренно не включено в этап 0.

На этапе 4 здесь появятся:

- production Dockerfiles и docker-compose.prod.yml;
- конфигурация Caddy и автоматические TLS-сертификаты;
- Litestream и S3-репликация SQLite;
- скрипты backup, restore и restore-test;
- bootstrap VPS и CI/CD-деплой с проверкой health endpoint.

Для локальной разработки используйте корневой docker-compose.dev.yml.
