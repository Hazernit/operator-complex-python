# Отчёт и обновление README

## Публичный отчёт

[Открыть отчёт](https://github.com/Hazernit/operator-complex-python/tree/weekly-reports) · [Скачать PDF](https://github.com/Hazernit/operator-complex-python/raw/refs/heads/weekly-reports/report.pdf?download=1) · [Запуски Weekly project report](https://github.com/Hazernit/operator-complex-python/actions/workflows/weekly-report.yml)

После push в рабочую ветку с этим workflow GitHub Actions заново собирает сводку из публичных данных. Генератор всегда берётся из `main`. Служебные ветки `old`, `weekly-reports` и `docs/readme-gallery-*` исключены. Повторный запуск после завершения проверок уточняет статусы. При одновременных push очередь объединяет ожидающие запуски, каждый берёт свежий `main`.

Неделя начинается в понедельник в 00:00 по Москве и заканчивается в воскресенье. Номер недели определяется по ISO 8601. На 00:07 понедельника назначен отдельный запуск, даже если коммитов нет. Расписание GitHub и кеш изображения в README могут задержать обновление. Для ручного пересчёта выберите **Weekly project report → Run workflow → main**.

В сводке видны принятые изменения по первой линии истории `main`, последние запуски проверок за неделю и все открытые PR в `main` на момент сборки. Изменения в рабочих ветках без PR не считаются принятыми. Ссылки в PDF открывают исходные PR, коммиты и проверки. Личные отчёты по [#25](https://github.com/Hazernit/operator-complex-python/issues/25) остаются в согласованном канале.

Ветка `weekly-reports` содержит только `README.md`, `report.pdf` и `week.svg`. Они обновляются одним коммитом. При ошибке сборки остаётся предыдущая публикация. Основная ветка при пересчёте не меняется.

## Снимки и согласование

[README gallery](https://github.com/Hazernit/operator-complex-python/actions/workflows/readme-gallery.yml) запускается по понедельникам в 09:17 МСК. Владелец также может выбрать **Run workflow → main**. Снимки Desktop создаёт Qt в режиме offscreen, веб-панели — Chromium на локальной сборке. Для Launcher берётся проверенный файл `launcher/screenshots/launcher-waiting-39.png`. Когда появятся новые окна, добавьте сценарии съёмки и подписи в `scripts/readme_gallery.py` и соответствующий скрипт захвата.

1. Если появились изменения, бот создаст отдельную ветку и PR. Открытый PR останется нетронутым. В сводке запуска есть ссылка для сравнения, в том числе на случай ошибки открытия PR.
2. Откройте ссылку на README в описании PR. Проверьте снимки, подписи и вкладку **Files changed**. Бот меняет только область между маркерами `readme-gallery:start` и `readme-gallery:end` и файлы в `docs/readme-gallery/`.
3. Если GitHub показывает **Approve workflows to run**, разрешите запуск проверок. После успешных проверок владелец может принять и слить PR либо закрыть его без публикации. Автоматического одобрения и слияния нет.
4. После изменения README в `main` предыдущая редакция и её снимки сохраняются в [ветке old](https://github.com/Hazernit/operator-complex-python/tree/old) под номерами `0001`, `0002` и далее. Индекс содержит ссылки на исходные коммиты. В архиве сохранены исходные байты README, поэтому внешние ссылки, включая заголовок текущей недели, остаются динамическими. Повторный запуск восстанавливает пропущенные редакции по истории `main`. Изменённая вручную нумерация останавливает публикацию архива.

Для открытия PR используется встроенный `GITHUB_TOKEN` и [разрешение на создание PR в настройках Actions](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository#preventing-github-actions-from-creating-or-approving-pull-requests). Только задача предложения галереи запрашивает `pull-requests: write`. Захват окон и проверки в PR работают с доступом на чтение.

## Локальная проверка

В Python 3.12 с установленным `reportlab==4.4.9` и шрифтами DejaVu Sans выполните `python -m unittest discover -s scripts -p 'test_project_docs.py' -v`. При необходимости задайте `REPORT_FONTS` как каталог с файлами `DejaVuSans.ttf` и `DejaVuSans-Bold.ttf`. Тесты создают временный локальный Git-репозиторий.

Из свежей копии `main` команда `python scripts/weekly_report.py` с настроенным GitHub CLI создаёт файлы в `output/weekly/` без публикации. Для просмотра новой галереи повторите шаги задачи `capture`. Проверьте `git diff -- README.md` и локальные PNG перед предложением изменений.
