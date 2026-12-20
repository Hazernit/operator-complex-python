# Infrastructure — учебный DevOps

## Контейнер вспомогательного API

[Dockerfile](../backend/Dockerfile) упаковывает локальный Dashboard v1 с
синтетическими данными и каталогом учебных записей в памяти. Он запускает один
worker Uvicorn под UID/GID 10001. Desktop запускается самостоятельно и Docker
ему не нужен. Сервисы PostgreSQL, ROS 2 и Gazebo в образ не входят.

Запускайте команды из корня репозитория в Linux с Docker Engine. Порт на хосте
привязан к loopback. У API нет аутентификации, используйте его в локальной
учебной среде.

```sh
docker build --pull --tag operator-complex-backend:local backend
docker run --detach --rm --name operator-complex-backend \
  --read-only --cap-drop ALL --security-opt no-new-privileges=true \
  --publish 127.0.0.1:8000:8000 operator-complex-backend:local
docker inspect --format '{{.State.Health.Status}}' operator-complex-backend
```

После появления статуса `healthy` проверьте ответы и остановите контейнер.

```sh
curl -fsS http://127.0.0.1:8000/api/v1/vehicles
curl -fsS http://127.0.0.1:8000/api/v1/recordings
docker stop operator-complex-backend
```

Для проверки готовности Docker обращается к существующему `GET /api/v1/vehicles`.
Этот запрос проходит через хранилище учебного снимка и проверку его формы.
Подготовленный образ запускается без скачивания зависимостей. Записи в памяти
связаны с одним сеансом и сбрасываются при перезапуске.

В [CI контейнера](../.github/workflows/backend-container.yml) образ запускается
без сети за пределами loopback и с файловой системой только для чтения. Проверка
ждёт статуса `healthy`, проверяет UID, REST, ответы 404/405/422 и штатное сообщение
WebSocket о недоступном курсоре. Каталог проверяется из установленного пакета.
CI не публикует образ в реестре.

## Версии и контекст сборки

Базовый образ Python 3.12.16 на Debian Bookworm закреплён по digest в Dockerfile.
Прямые и транзитивные зависимости закреплены по версиям и SHA‑256 бинарных
пакетов для Linux amd64/arm64. CI проверяет Linux x64. Инструменты сборки wheel
закреплены в отдельном файле и не копируются в финальное окружение приложения.

- [Зависимости приложения](../backend/requirements-container.lock)
- [Зависимости сборки](../backend/requirements-container-build.lock)
- [Разрешённые файлы контекста](../backend/.dockerignore)

При обновлении зависимостей сверяйте lock-файлы с
[`backend/pyproject.toml`](../backend/pyproject.toml). Для нового пакета
зафиксируйте подходящие wheels и их SHA‑256. Сборка проверяет хеши и
совместимость установленных зависимостей. Для нового модуля или ресурса
проверьте включение в контекст и в wheel. Секреты и локальные данные в контекст
не добавляйте.

## Дальнейшие задачи

Ответственный за инфраструктуру — [@Hazernit](https://github.com/Hazernit).
Docker Compose ведётся в [#62](https://github.com/Hazernit/operator-complex-python/issues/62).
Кластер, Helm, наблюдаемость, проверка обновлений и откатов относятся к следующим
этапам. Kubernetes не требуется для локального Desktop.

[Дорожная карта технологий](../docs/TECH_STACK.md) · [Инструкции Backend](../backend/README.md)
