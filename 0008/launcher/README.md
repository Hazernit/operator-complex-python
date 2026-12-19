# Launcher — приветственное окно

Ответственный — @Daniil-Ver-S (Frontend). Приветственное окно #38 написано на C#, .NET 10 LTS, Avalonia и XAML. Основной интерфейс работает в существующем PySide6 runtime.

## Пользовательский сценарий
Приветственное окно показывает название Operator Complex, версию desktop, Московский Политех, состав команды и кнопку «Запустить приложение». Руководство выделено сверху. При ширине сетки от 630 DIP карточки располагаются в двух равных колонках, на узком окне переходят в одну. От 1100 DIP ширины окна увеличиваются поля и заголовки, расширяются описания. Список прокручивается, кнопка остаётся внизу. Tab переводит фокус между содержимым и кнопкой. Page Down и Page Up прокручивают список.

[Полный вид окна по #68](screenshots/welcome-68.png) · [Широкое окно](screenshots/wide-68.png) · [Узкое окно](screenshots/narrow-68.png)

Кнопка «Запустить приложение» открывает экран инициализации #39. Launcher перечитывает локальный манифест, проверяет данные приложения и состав команды. Счётчик показывает число завершённых проверок. Во время выполнения шага работает неопределённый индикатор. После отмены или ошибки можно повторить проверку либо вернуться к приветствию.

В штатном комплекте Launcher сам находит Desktop. Ведомость показывает завершённые проверки, а ожидание готовности использует неопределённый индикатор. После подтверждения Launcher закрывается и оставляет Desktop работать. При отсутствующем комплекте, таймауте, отмене или преждевременном выходе можно повторить попытку.

## Локальный запуск Desktop из Launcher

Для запуска из исходников укажите абсолютные пути к Python из окружения с PySide6 и к `main.py`:

```powershell
dotnet run --project launcher/OperatorComplex.Launcher.csproj -- --desktop-executable 'C:\path\to\venv\Scripts\pythonw.exe' --desktop-arg 'C:\path\to\repo\main.py'
```

`--desktop-executable` принимает абсолютный локальный путь и имеет приоритет над автообнаружением. Сохраните штатную папку Desktop с ресурсами. `--desktop-arg` можно повторить для каждого аргумента Desktop. Таймаут по умолчанию составляет 60 секунд. Его можно изменить через `--desktop-ready-timeout-seconds <секунды>` и при автоматическом обнаружении.

Автообнаружение использует папку `launcher` рядом с каталогом Desktop в распакованном выпуске. Launcher проверяет только предусмотренную для текущей ОС точку входа. Поиск через `PATH`, текущую рабочую папку и символические ссылки в пути к Desktop не выполняется.

| ОС | Точка входа относительно общей папки | Нативная приёмка автообнаружения |
| --- | --- | --- |
| Linux x64 | `OperatorComplexNewInterface/OperatorComplexNewInterface` | Ubuntu 24.04 x64, X11 |
| Windows x64 | `OperatorComplexNewInterface/OperatorComplexNewInterface.exe` | UNVERIFIED |
| macOS arm64 | `OperatorComplexNewInterface.app/Contents/MacOS/OperatorComplexNewInterface` | UNVERIFIED |

Пока Launcher открыт, повторный запуск завершается без второго окна. Обычный Desktop удерживает блокировку локального профиля до закрытия, включая запуск напрямую. Если после передачи управления открыть Launcher снова и нажать кнопку, Launcher сообщит об уже открытом Desktop. Откройте его окно через панель задач или закройте его и повторите запуск. В пределах профиля правило действует и для параллельно распакованных копий.

Автообнаружение обслуживает автономный Desktop. Выбор установленного профиля, управление Simulation и наблюдение за сессией относятся к Runtime Manager и провайдерам. [#102](https://github.com/Hazernit/operator-complex-python/issues/102) · [#99](https://github.com/Hazernit/operator-complex-python/issues/99) · [#100](https://github.com/Hazernit/operator-complex-python/issues/100)

По [контракту #39](https://github.com/Hazernit/operator-complex-python/issues/39#issuecomment-7656402786) Launcher добавляет `--launcher-ready-file` и `--launcher-launch-id` в отдельную попытку запуска. Desktop атомарно записывает JSON v1 после показа окна и входа в цикл Qt. Launcher сверяет UUID и состояние дочернего процесса, удаляет временные данные этой попытки и завершает только собственный незавершённый процесс при сбое или отмене. Журнал хранит этапы и коды результата без командных строк и содержимого манифеста.

## Linux x64

**Готовый комплект.** Распакуйте оба Linux-архива одного выпуска в одну папку, сохраняя разрешения и вложенные каталоги. Откройте `launcher/OperatorComplex.Launcher` через «Запустить» в GNOME Files и нажмите «Запустить приложение». Дождитесь открытия Desktop и автоматического закрытия Launcher. Сохраните `launcher.manifest.json` рядом с Launcher и `_internal` рядом с Desktop. Python и .NET входят в соответствующие комплекты.

**Прежние DEV-сборки.** В корне распакованного выпуска используйте явный путь:

```sh
./launcher/OperatorComplex.Launcher \
  --desktop-executable "$PWD/OperatorComplexNewInterface/OperatorComplexNewInterface"
```

Исполняемый файл Desktop также можно открыть напрямую через «Запустить» в GNOME Files.

**Исходники.** Из корня checkout с работающими Python ≥3.11, venv, системными библиотеками Qt и SDK из [global.json](../global.json) выполните:

```sh
sh run-linux.sh --setup-only
dotnet run --project launcher/OperatorComplex.Launcher.csproj -c Release -- \
  --desktop-executable "$PWD/.venv/bin/python" --desktop-arg "$PWD/main.py"
```

Для запуска из любого рабочего каталога сохраняйте аргументы с абсолютными путями и берите в кавычки пути с пробелами. Журнал Launcher по умолчанию находится в `~/.local/share/OperatorComplex/logs/launcher.log` или под `$XDG_DATA_HOME`. Результат `ready` подтверждает передачу управления.

[Приёмка автоматического запуска](../docs/qa/desktop-autostart-linux/README.md) · [Предыдущая приёмка DEV r115](../docs/qa/linux-2026-12-19/README.md). Обычный сеанс Wayland с Launcher остаётся непроверенным.

## Запуск и проверка Launcher

Из корня репозитория с .NET SDK из `global.json`:

```sh
dotnet run --project launcher/OperatorComplex.Launcher.csproj
dotnet test tests/launcher/OperatorComplex.Launcher.Tests.csproj -c Release
dotnet run --project launcher/OperatorComplex.Launcher.csproj -c Release -- --verify-bundle
dotnet run --project launcher/OperatorComplex.Launcher.csproj -c Release -- --smoke-test
```

`--verify-bundle` читает и проверяет манифест из каталога сборки. `--smoke-test` открывает окно на headless-платформе Avalonia, проверяет раскладку групп в широком и узком окне, открытие экрана проверок с клавиатуры, возврат фокуса и обработку отсутствующего манифеста. Обе команды завершаются с ненулевым кодом при ошибке.

## Проверка запуска #39 на Windows

[Launcher ждёт подтверждения Desktop](screenshots/launcher-waiting-39.png) · [Нативное окно Desktop после передачи управления](screenshots/desktop-after-ready-39.png)

Windows 11 x64, .NET SDK 10.0.405, Python 3.12.3, PySide6 6.12.1, PyInstaller 6.22.3. Сервис и обработчики окна проверены через стенд Avalonia, который запускал настоящий локальный Desktop из исходников и из распакованного EXE. В обоих случаях Launcher закрывался после сигнала, а нативное окно Desktop оставалось открытым. Скриншот ожидания получен через headless-рендер Avalonia, второй — из нативного окна распакованного Desktop.

Отдельно проверены неправильный UUID и таймаут, преждевременный выход, отмена закрытием Launcher, отсутствующий EXE и разбитый комплект без обязательного файла конфигурации. Чужие процессы не использовались. Временные каталоги попыток были удалены. Успешный запуск использует локальные ресурсы, физическое отключение сети в этой проверке не выполнялось.

Прошли 34 теста Launcher, 246 тестов Python, release preflight, smoke Desktop, self-contained Launcher Windows x64, Launcher `--verify-bundle` и `--smoke-test`. Результаты нативного запуска на Ubuntu приведены [выше](#linux-x64). Для macOS и автоматической настройки установщиком требуется отдельная проверка. Зависимости и пересечения проверяются в [PR #72](https://github.com/Hazernit/operator-complex-python/pull/72) и [PR #74](https://github.com/Hazernit/operator-complex-python/pull/74).

## Khokhloma Edition

Кисти и шаблоны находятся в [Styles/Khokhloma.axaml](Styles/Khokhloma.axaml). Подключайте этот словарь ресурсов в новых экранах Launcher. Для основного действия используйте `KhokhlomaPrimaryButton` со встроенными состояниями наведения, нажатия, блокировки и клавиатурного фокуса.

| Токены (`Khokhloma…`) | Значение | Назначение |
| --- | --- | --- |
| `Background`, `Surface`, `Border` | `#14110E`, `#211B15`, `#71502C` | Фон, карточки и декоративные границы |
| `Text`, `MutedText`, `Gold` | `#F5DFB3`, `#C5A675`, `#DDB35E` | Основной текст, подписи, заголовки и фокус |
| `Action`, `OnAction`, `OrnamentRed` | `#A92721`, `#FFF3DC`, `#D43A2D` | Основное действие, текст кнопки и ягоды орнамента |

У ошибок, предупреждений и успеха есть отдельные кисти `ErrorText`, `WarningText` и `SuccessText`. Добавляйте к каждому состоянию текстовую подпись. Оригинальный орнамент `KhokhlomaHeaderOrnament` состоит из локальных векторных контуров и располагается отдельно от текста. Smoke проверяет контраст не ниже 4,5:1 для текста и 3:1 для значимой границы кнопки и кольца фокуса.

## Контракт манифеста

Launcher читает `launcher.manifest.json` рядом с исполняемым файлом. `appName`, `subtitle`, `organization` и `version` задают шапку окна. `leadership` содержит руководство, `groups` содержит направления в порядке отображения. Опциональный блок `additionalParticipants` добавляется в конец сетки.

У блока есть `title`, список `members` и необязательные тексты `summary` и `note`. Блоку достаточно списка участников или текста `summary`. Для руководства нужен хотя бы один участник. Участник задаётся полем `name`. `namePending: true` включает общую пометку о неполных ФИО. Длинные тестовые имена хранятся отдельно в `tests/launcher/fixtures/team-groups.json` с отметкой `isDemoTeam: true`.

Для #68 добавлены необязательные подписи групп `titleEn` и `summaryEn`, описание `description`, признак разделителей `separateMembers` и список обязанностей `responsibilities` с полем `text`. Поле `icon` у группы или обязанности выбирает локальный контур из [LauncherIcons.axaml](Styles/LauncherIcons.axaml). Под именем участника выводятся `role` и `additionalRole`, если они заполнены. Для подсчёта участников используются уникальные имена из всех групп с учётом руководства, без учёта регистра и пробелов по краям. Общий блок QA не добавляет участников в счётчик.

Версия Launcher указана в проекте. `version` в манифесте относится к desktop. Пока в исходном шаблоне указана актуальная версия desktop из `pyproject.toml`. Формирование манифеста из `pyproject.toml` и проверка версии при упаковке относятся к #34 и #56.

## Восстановление зависимостей NuGet

`packages.lock.json` фиксирует зависимости для запуска и тестов без RID. При публикации Launcher использует `packages.<RID>.lock.json` для `win-x64`, `osx-arm64` или `linux-x64`. CI восстанавливает пакеты в locked mode.

При согласованном обновлении зависимостей пересоздайте lock-файлы для тестов, обычного запуска и всех трёх платформ. Первая команда обновляет lock тестов и Launcher без RID. Вторую команду повторите с каждым RID.

```sh
dotnet restore tests/launcher/OperatorComplex.Launcher.Tests.csproj --force-evaluate
dotnet restore launcher/OperatorComplex.Launcher.csproj -p:RuntimeIdentifier=win-x64 -p:SelfContained=true --force-evaluate
```

Для проверки тестового графа используйте `dotnet restore tests/launcher/OperatorComplex.Launcher.Tests.csproj --locked-mode`. Для проверки графа публикации используйте `--locked-mode` вместо `--force-evaluate` и передайте тот же RID.

## Требования к фактическому прогрессу
- Отображать только подтверждённые результаты фактической проверки файлов, конфигурации, необходимых зависимостей и готовности пользовательского интерфейса.
- Проценты — по известному объёму данных или числу завершённых проверок с явной подписью; для неизвестной продолжительности использовать неопределённый индикатор.
- Не имитировать прогресс таймером. Не объявлять компонент готовым только потому, что его процесс стартовал.
- Ошибка должна быть видна пользователю; предусмотреть повтор, отмену и локальный журнал без секретов.
- Не требовать обязательной сети, Docker, Kubernetes или внешнего сервера для базового локального desktop-режима.

## Приёмка
Проверка успешного старта и обработки отсутствующего файла, недоступной необязательной зависимости и отмены; проверка настоящего сигнала готовности UI, а не искусственной задержки. Подтвердить запуск на целевых ОС. Старые запускатели и беты сохраняются до проверенной замены.

Сборка/установщик: [installer](../installer/README.md). Общий стек: [TECH_STACK](../docs/TECH_STACK.md).

## Автоматический выпуск

Проект `OperatorComplex.Launcher.csproj` задаёт Version и TargetFramework. CI обнаруживает его, выполняет self-contained publish и запускает `--verify-bundle` и `--smoke-test` на распакованном комплекте. Эти команды не проверяют переход в Desktop. При нескольких проектах используйте release.component.json. См. [контракт выпуска](../docs/RELEASES.md#контракт-выпуска-исполняемых-компонентов).
