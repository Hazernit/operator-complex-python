# Как вести задачи Operator Complex

[Active в Issues](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+state%3Aopen+%28category%3Aplanned+OR+category%3Astarted%29) · [Backlog](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+state%3Aopen+category%3Abacklog) · [Вехи](https://github.com/Hazernit/operator-complex-python/milestones) · [Карта объединений](TEAM_ROADMAP.md#consolidated-issues)

В [Operator Complex — Development Board](https://github.com/users/Hazernit/projects/2) открывается текущая работа. Доска публичная. Не добавляйте закрытые материалы, персональные контакты и секреты, в том числе в черновики.

| Что нужно увидеть | Представление |
| --- | --- |
| Текущий пул | [Active Sprint](https://github.com/users/Hazernit/projects/2/views/2) |
| Все карточки по статусам | [Full Board](https://github.com/users/Hazernit/projects/2/views/3) |
| Версии с релизной вехой | [Roadmap](https://github.com/users/Hazernit/projects/2/views/4) |
| Открытые задачи каждого участника | [By Assignee](https://github.com/users/Hazernit/projects/2/views/5) |
| Результаты и проекты решений на проверке | [QA & Review](https://github.com/users/Hazernit/projects/2/views/6) |
| Исследования без обязательной версии | [Research](https://github.com/users/Hazernit/projects/2/views/7) |

## Ежедневная проверка Team Lead

1. Сравните Active с [пулом по метке](https://github.com/Hazernit/operator-complex-python/issues?q=is%3Aissue+is%3Aopen+label%3A%22pool%3Aactive%22) по номерам. Разберите блокеры и очередь ревью до выдачи новой работы. Ориентир — 15–20 активных карточек. Считайте каждую общую задачу один раз.
2. В By Assignee сверьте ответственных, включая независимого проверяющего. Согласуйте изменения ролей и приоритетов в самой Issue. P0 самый срочный, P3 самый низкий. У задачи должна быть ровно одна метка приоритета и одна `stage:…`.
3. Проверьте критерии, доказательства, открытые подзадачи и зависимости. У частичного PR оставьте ссылку на недостающий результат. У #117 проверяют проект решения. Это не разрешает реализацию. Для #86 и других постоянных задач фиксируйте итоги каждой итерации без закрытия общей карточки.
4. В [Issue management](https://github.com/Hazernit/operator-complex-python/actions/workflows/issue-management.yml) проверьте последний запуск, особенно строки `UNVERIFIED`, `MANUAL`, `WARNING` и `ERROR`. По умолчанию события и расписание только показывают различия. Во время ручных исправлений можно приостановить запись переменной Actions `ISSUE_AUTOMATION_PAUSED=true`. Эта переменная не отключает собственные правила GitHub.
5. Перед выпуском сверьте состав Milestone с принятой версией. Закрывайте веху только после приёмки. Не подставляйте примерные даты ради заполнения шкалы Roadmap. Номер этапа не меняет версию приложения.

## Как работать с Issue

Меняйте статус под заголовком Issue. Если GitHub сбросил статус после назначения, а метка показывает более поздний этап (или активная метка расходится с Backlog), сверка отмечает `MANUAL` и сохраняет прогресс до решения Team Lead. При нерешённых зависимостях уже активная задача без явного блока тоже требует ручного решения, а не автоматического отката. В [нативном Active](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/filtering-and-searching-issues-and-pull-requests#filtering-by-issue-status) участвуют категории `planned` и `started`. Метки служат для сверки и фильтров. Смена только метки статуса не запускает работу.

| Статус Issue | Когда использовать | Метки | Колонка |
| --- | --- | --- | --- |
| Backlog | Будущая работа или зависимость | `pool:backlog`, `status:backlog` | Backlog |
| Backlog | Есть явное препятствие. Запишите причину и условие разблокировки | те же и `status:blocked` | Blocked |
| Todo | Согласованы исполнитель, границы и условия старта | `pool:active`, `status:todo` | Todo |
| In progress | Разработка действительно началась | `pool:active`, `status:in-progress` | In progress |
| In review | Результат с доказательствами готов к ревью | `pool:active`, `status:review` | In review |
| Done | Team Lead подтвердил все критерии | `status:done`, без пула | Done |

- Для частичного PR используйте `Refs #номер`. Если нужен автоматический переход по одной активной задаче, поставьте первой строкой описания `Work: #номер` с реальным номером. Открытый черновик переводит задачу в In progress, готовый PR — в In review. Если остаются только черновики с этим маркером, статус возвращается в In progress. Учитываются PR в main из этого репозитория от исполнителя задачи. Обычные упоминания, включая `Refs`, не меняют статус.
- GitHub самостоятельно реагирует на [связанные PR и назначения](https://docs.github.com/en/issues/tracking-your-work-with-issues/learning-about-issues/about-issue-statuses). Связь через Development или закрывающее ключевое слово может закрыть Issue после merge. Для частичной работы используйте указанный выше маркер без такой связи.
- Для остановки добавьте `status:blocked` и поставьте Backlog. Удалите блокирующую метку только после устранения причины. Перетаскивание в Blocked само по себе не устанавливает блокировку. Для `requires-approval` дождитесь отдельного записанного решения Team Lead. Только после разрешения на конкретный объём Team Lead снимает эту метку. Наличие исполнителя, релиза или PR разрешением не считается.
- Для будущей карточки из `pool:backlog` применяйте `activate`. Перенос в Todo вручную может быть отменён при сверке, поскольку GitHub также ставит Todo при назначении. Участник может переводить уже включённую в пул задачу между открытыми рабочими статусами.

## Переход между версиями

[Правила](../.github/issue-policy.json) перечисляют проверенные входы для 37 версионных задач из исходного резерва. При добавлении задач обновляйте список через PR. Пустой список зависимостей допустим только после проверки. Отсутствие номера в списке исключает автоматический старт. Поле `manual_only` используют при частичных критериях и дополнительных решениях, например для #101 и #103. В `approval_review` указано исключение только для проверки предложения #117.

Автоматическая выдача Todo требует одновременно следующих условий.

- Предыдущая версия имеет опубликованный стабильный релиз с тегом вида `v0.5` или `v0.5.0`. Его веха закрыта без открытых задач, более ранние вехи тоже закрыты. Черновики, prerelease, DEV, RC и ночные сборки не подходят.
- У задачи есть исполнитель, открытая веха следующего этапа и совпадающая метка `stage:`. Для исследований `stage:research` и постоянной работы `stage:ongoing` вехи не назначаются.
- Нет блокеров GitHub, ручного запрета, требования согласования и незавершённых входов. Дубликат и закрытие без выполнения не засчитываются. При отсутствии сводки зависимостей запись останавливается.
- Есть место до 20 активных задач. Сначала выбираются более высокие приоритеты, затем меньшие номера. При превышении лимита Team Lead разбирает пул вручную. Нижняя граница не требует запуска неподготовленной работы.

## Запуск и приёмка

После принятия [workflow](../.github/workflows/issue-management.yml) в main события Issues, закрытие вехи, публикация релиза и расписание (дважды в час) запускают **read-only preview**. Это также резервная проверка PR с маркером Work. Запуски PR всегда только тестируют и читают данные, без токена записи или секрета проекта.

Автоматическая запись по событиям отключена по умолчанию; только владелец после проверки нескольких preview может явно включить переменную репозитория `ISSUE_AUTOMATION_AUTO_APPLY=true`. До этого автоматизация не изменяет Issues или Project. Запись после opt-in перечитывает текущие состояния и применяет только различия. При сбое она останавливается, уже выполненные изменения сохраняются. `ISSUE_AUTOMATION_PAUSED=true` имеет приоритет над автоматической и ручной записью.

В Actions → Issue management → Run workflow выбирайте main. Сначала оставьте `dry_run` включённым и проверьте журнал. Для применения создайте новый запуск с выключенным `dry_run`. Ручная запись доступна только Hazernit с исходным запуском на main; повтор старого решения через Re-run не применяется. Операции `activate` и `accept` записывают только выбранную Issue и соответствующую карточку, не применяя остальные расхождения. При допуске свободное место проверяется по фактическому активному пулу, а не по ещё не применённым переносам.

| Операция | Действие |
| --- | --- |
| `reconcile` | Сверить пул, статусы, этапы и доступные поля доски. Номер не нужен |
| `activate` | Допустить конкретную подготовленную задачу вне автоматической очереди. Нужны номер, исполнитель, свободное место и выполненные зависимости |
| `accept` | Подтвердить все критерии конкретной задачи и закрыть её как Done. Требует In review, активного пула, выполненных чек-листов и подзадач, отсутствия блокировки и согласования в ожидании |

Перед `accept` приложите результаты проверки к Issue. Один merge никогда не является командой приёмки скрипту. Если задача закрылась снаружи или GitHub сохранил Done до сбоя записи меток, проверьте причину закрытия и критерии. Только при подтверждённом результате добавьте `status:done` и выполните `reconcile`. Сценарий не переоткрывает задачи, не меняет дубликаты и не переносит старые закрытия в вехи.

### Локальная сверка

Нужны Python 3.11+ и авторизованный GitHub CLI. Проверяйте аккаунт через `gh auth status`. Локальная запись и ручные решения разрешены только владельцу Hazernit; dry-run сверки доступен с правами чтения. Для личного проекта нужен доступ `project`. Секреты не помещайте в код, отчёты и команды с аргументами.

```bash
python scripts/issue_management.py --dry-run --board
python scripts/issue_management.py --apply --board
python -m unittest discover -s tests -p test_issue_management.py
python -m unittest discover -s tests -p test_setup_development_board.py
```

Без `--board` скрипт работает только с Issues. Флаг `--bootstrap` предназначен для первичного переноса согласованной разметки в статусы, создания вех и настройки цветов. Не используйте его для регулярной сверки. Команда `python scripts/setup_development_board.py --dry-run` проверяет структуру и карточки. Только после проверки используйте `--apply`. Если в ходе работы изменились статусы или данные, заново изучите расхождения перед повтором.

## Настройки владельца в GitHub

1. В [Settings → General](https://github.com/Hazernit/operator-complex-python/settings) → Features → Issues отключите [Auto-close issues with merged linked pull requests](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/managing-auto-closing-issues). Проверьте уже открытые PR на закрывающие формулировки.
2. На [доске](https://github.com/users/Hazernit/projects/2) откройте **… → Workflows**. Выключите **Auto-close issue**. Уберите конфликтующие переходы в Done по merge или добавлению. После первоначальной сверки включите **Statuses → Sync with issue status**. Для новых Issue настройте Auto-add to project с репозиторием `Hazernit/operator-complex-python` и фильтром `is:issue is:open`. Сохраните изменения. [Настройка встроенных правил](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-built-in-automations).
3. Встроенная синхронизация передаёт последующие изменения в обе стороны для совпадающих названий. **Перемещение в Done закрывает Issue даже при отключённом Auto-close.** Обратное перемещение способно её переоткрыть. Не используйте эти перемещения вместо приёмки. У Blocked нет нативной пары. Для него, Priority и Target Version нужна сверка с API доски. Внешний скрипт только приводит карточку к перечитанному состоянию Issue, второй обработчик обратной записи не нужен.
4. Для разрешённой записи дополнительных полей в Actions используйте отдельно выпущенный и ограниченный по времени токен с правом записи в личный Project и чтения публичного репозитория. Добавьте его как [Actions secret](https://github.com/Hazernit/operator-complex-python/settings/secrets/actions) с именем `OPERATOR_PROJECT_TOKEN`. Обычный [GITHUB_TOKEN не управляет личной доской](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/automating-projects-using-actions). Можно оставить секрет пустым и выполнять `--board` локально. Не копируйте персональную сессию gh в Actions.
5. В [Issues → Views](https://github.com/Hazernit/operator-complex-python/issues/views) выберите **New view** или **+**, укажите название и запрос, затем **Save view**. Для общего вида выберите видимость репозитория, если GitHub предлагает этот выбор. В меню **…** выберите **Pin**, если доступно.

| Сохранённый вид Issues | Запрос |
| --- | --- |
| Active Sprint | `is:issue state:open (category:planned OR category:started)` |
| Full Board | `is:issue` |
| Roadmap | `is:issue state:open -no:milestone` |
| By Assignee | `is:issue state:open assignee:@me` (личный список, для группировки всех см. доску) |
| QA & Review | `is:issue state:open status:"In review"` |
| Research | `is:issue state:open label:"stage:research"` |
