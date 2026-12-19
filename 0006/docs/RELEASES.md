# Бета-сборки Operator Complex: две сохраняемые линии

Для скачивания **готового приложения**, а не исходников, используйте [GitHub Releases](https://github.com/Hazernit/operator-complex-python/releases) → **Assets**. Не скачивайте `Source code (zip)` вместо приложения.

| Линия | Исходники | Первая бета | Что сохранить |
| --- | --- | --- | --- |
| **Technical** | [`develop/technical`](https://github.com/Hazernit/operator-complex-python/tree/develop/technical) (исходно snapshot 0.3) | [`v0.3.0-beta.1`](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.3.0-beta.1) | Отображение технических данных и старое операторское представление для сравнения |
| **New Interface** | [`main`](https://github.com/Hazernit/operator-complex-python/tree/main) (0.4) | [`v0.4.0-beta.1`](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.4.0-beta.1) | Переработанный workspace, система дизайна, асинхронный импорт |

Версии **не равнозначны и не заменяют одна другую**. В рабочем плане предстоит сравнить информационные панели и технические элементы, выбрать удачные решения и затем интегрировать их, не смешивая код без ревью. Историческая ветка `version/v0.3` и тег `snapshot/v0.3` сохраняются неизменными.

## Установка

**Windows 10/11 x64**: скачайте ZIP с названием `Windows-x64`, распакуйте **полностью**, запустите `.exe` или `Start-*.bat` из извлечённой папки. DLL, Python и Qt находятся рядом — **не переносите отдельно один EXE**.

**macOS Apple Silicon (macOS 14.4+)**: скачайте `macOS-arm64.zip`, распакуйте, откройте `.app` двойным щелчком. Intel Mac не поддерживается в этих сборках. Подпись пока не Developer ID / нотариализация, поэтому ОС может предупредить о неизвестном разработчике. Не отключайте защиту системы глобально.

Каждый Release включает `SHA256SUMS.txt` для сверки скачанного архива. В обоих приложениях используется **локальная симуляция**, а не физические роботы.

## Самый первый выпуск (вручную, проверенные архивы)

В первый выпуск входят **четыре уже подготовленные сборки**, по две на каждую линию. Для публикации используется отдельный локальный комплект `OperatorComplex-dual-beta.1-release-kit.zip` и `publish-both-betas.sh`. Он проверяет контрольные суммы, репозиторий, коммиты и отсутствие тегов, затем создаёт **два независимых** prerelease. Через Git пласты бинарников не проходят.

**Оба первоначальных выпуска опубликованы 19 октября 2026 года:** [Technical 0.3 Beta 1](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.3.0-beta.1) и [New Interface 0.4 Beta 1](https://github.com/Hazernit/operator-complex-python/releases/tag/v0.4.0-beta.1). У каждого — два ZIP (Windows/macOS) и `SHA256SUMS.txt`; их загрузка через первоначальный скрипт **уже выполнена**. Повторно запускать `publish-both-betas.sh` для этих тегов не нужно.

**Оговорка по качеству:** первоначальный Windows-архив создавался вне Windows и **не тестировался на реальном Windows x64**, а macOS `.app` ad-hoc signed. Это бета, не стабильный выпуск. Не переименовывайте этот факт в «проверено» без теста самих ZIP на двух системах.

## Последующие обновления — GitHub Actions

Автоматизированный workflow: [Desktop beta packages](../.github/workflows/desktop-betas.yml).

Ветка `main` содержит инструменты сборки, ветка `develop/technical` — развиваемый технический прототип. Для новой беты:

1. Внести изменения в соответствующую ветку через обычный PR; прогнать тесты и утвердить код.
2. Перейти в **Actions → Desktop beta packages → Run workflow**.
3. Выбрать `edition`: `technical` или `new-interface`; указать **новый** tag вида `v0.3.0-beta.2` или `v0.4.0-beta.2` (или `v0.3.1-beta.1` после bump).
4. CI сам собирает переносимые дистрибутивы на **Windows 2022 x64** и **macOS 15 Apple Silicon**, запускает `--verify-bundle` и `--smoke-test` именно для готовых пакетов, проверяет ZIP, формирует SHA-256 и публикует **GitHub prerelease**.
5. Если хотя бы один сборочный job падает, **Release не создаётся**. Одинаковый тег нельзя повторно создать/перезаписать. Новый выпуск — новый тег.

В отличие от первых архивов, будущие сборки использует `PyInstaller` на целевой ОС, из исходников текущей редакции, с Python 3.12, PySide6-Essentials 6.12.0 и PyInstaller 6.16.0. Формат внутренней папки может отличаться от первой Beta 1, но полученный пакет тестируется отдельно.

Это **автоматическая доставка новой версии**, а **не автообновление уже установленного приложения**. Автообновление UI, подписи Authenticode/Developer ID, проверка лицензий, SBOM и интеграционные проверки — отдельные этапы. Не заявлять наличие автообновления в текущей бете.

## Автоматические DEV-сборки из main

[Desktop dev releases](../.github/workflows/desktop-dev.yml) запускается после успешных Python tests для каждого push/merge в main и собирает ровно проверенный commit. Результат — отдельный prerelease в [GitHub Releases](https://github.com/Hazernit/operator-complex-python/releases), без перезаписи Beta/Stable и без отметки Latest.

Версия берётся из `pyproject.toml`, а не номера этапа миграции. Формат тега: `v0.4.0-dev.20261207T143700Z.r12.a1.2e01c55a199e` (пример: UTC, номер запуска, номер попытки, первые 12 символов SHA). Имя пакета: `OperatorComplex-<tag>-new-interface-<platform>.<extension>`.

| Платформа | Пакет |
| --- | --- |
| Windows x64 | ZIP с EXE и BAT |
| macOS Apple Silicon | ZIP с APP |
| Linux x64 (Ubuntu 24.04) | TAR.GZ с исполняемым файлом и зависимостями |

Все три извлечённых пакета проходят проверку ресурсов, версии, тега, SHA исходников и smoke-test, затем создаётся SHA256SUMS.txt. При сбое любой платформы публикация не выполняется. Linux не гарантирует совместимость со старыми дистрибутивами. Intel Mac и ARM Windows/Linux пока не заявлены. Старые ручные Beta workflows сохраняются без изменения. Сборки остаются неподписанными Windows / ad-hoc macOS, без автообновления.

## Контракт выпуска исполняемых компонентов

- Перед push: `python scripts/release_preflight.py` (Python 3.12+). Это проверка структуры, версий и контрактов, **не доказательство сборки**.
- В каждом PR выполняется реальная native-сборка для всех настроенных платформ; PR не публикует релиз. После успешных тестов push в main сборка повторяется для точного SHA и публикуется.
- Текущий Python runtime всегда включён. Для одного `.csproj` Launcher с явными `Version` и `TargetFramework` CI выполняет self-contained `dotnet publish` и проверяет извлечённый файл командами `--verify-bundle` и `--smoke-test`. CI устанавливает SDK из `global.json` при наличии этого файла и использует `TargetFramework` для выбора SDK в проектах без `global.json`. Версия Launcher берётся из `.csproj`. В поставляемый `launcher.manifest.json` из шаблона подставляется версия desktop из `pyproject.toml`, которую CI сверяет после распаковки. Несколько проектов требуют явного контракта.
- Для любого другого распространяемого компонента (C#, Go, C++, Rust, Node и др.) добавьте release.component.json рядом с его исходниками в launcher/installer/backend/frontend/adapters/simulation/infrastructure. Укажите версию, цели, команды сборки и проверки; CI обнаружит контракт автоматически. Новые toolchains при необходимости добавляются в workflow. Случайные бинарники, временные файлы и тестовые EXE не публикуются.
- Имена: OperatorComplex-<runtime-dev-tag>-<component>-v<component-version>-<OS>-<arch>.zip/.tar.gz; для runtime версия уже в tag, поэтому дополнительный v не дублируется. Каждый архив имеет RELEASE_INFO.json, самостоятельный EXE идентифицируется версионным именем; релиз имеет SHA256SUMS.txt. План ожидаемых файлов вычисляется до сборки; пропущенный или лишний файл блокирует выпуск.
- Поддерживаемые native targets: Windows-x64, macOS-arm64, Linux-x64. Для самостоятельного Windows Setup.exe используйте format: exe в контракте Windows-x64, output должен содержать один EXE без соседних зависимостей. CI публикует его напрямую под стандартным версионным именем, проверяя именно этот EXE. Полноценная установка/удаление требует реального smoke/integration сценария, а не только запуска. Не выдавать launcher за установщик.
- Если новая версия меняет архитектуру или точку входа Python, сначала обновить release contract/packager; не скрывать ошибку и не удалять старые Beta.
- Перед каждым push/PR сообщать: READY (проверки и реально выполненная сборка на указанных ОС), BLOCKED (точные ошибки и исправления) или UNVERIFIED (что не запускалось). Никогда не обещать сборку на непроверенной ОС. См. AGENTS.md.

Пример контракта: [release.component.example.json](release.component.example.json).
