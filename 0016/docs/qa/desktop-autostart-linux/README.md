# Автономный Desktop через Launcher · Ubuntu 24.04 x64

19.12.2026 · Ubuntu 24.04.5 LTS, x86_64, нативные X11-окна в отдельном сеансе Xephyr/Openbox. База нативного прогона — `66dbafd80514fd0ed75a5f8ce39c7d177e0cdcfd`, локальный коммит сборки — `4163b07de9a23d814b6c60991fb57b1a7891f79f`. Launcher 0.1.0, Desktop 0.4.0, .NET SDK 10.0.405, Python 3.12.16, PySide6 6.12.1, PyInstaller 6.22.3. Дерево проверенного кода — `f8810100e132215281d22fc755f518c37a2d940b`. Ветка PR обновлена после #129, который меняет документацию и галерею. Код Launcher и Desktop после приёмки совпадает с проверенным.

[Предыдущая приёмка и дефекты DEV r115](../linux-2026-12-19/README.md) · [PR #135](https://github.com/Hazernit/operator-complex-python/pull/135) · [#39](https://github.com/Hazernit/operator-complex-python/issues/39) · [#102](https://github.com/Hazernit/operator-complex-python/issues/102)

## Результат

**READY для запуска автономного Desktop в проверенном Linux-комплекте.** Из распакованного архива Launcher открыт без аргументов. Нативный клик открыл экран инициализации, три проверки завершились, а Desktop подтвердил готовность. Launcher вышел с кодом 0. Окно Desktop осталось видимым и отдельно закрылось с кодом 0. Пять последовательных запусков комплекта и пять запусков из исходников с явной точкой входа повторили этот результат. Пятый запуск каждой серии выполнен с блокировкой IPv4/IPv6-сокетов.

| Сценарий | Фактический результат |
| --- | --- |
| Пробелы, кириллица и внешний рабочий каталог | Комплект, исходный `main.py` и временная папка использовали пути с пробелами и кириллицей. Запуск из соседнего рабочего каталога прошёл |
| Протокол готовности | В каждом успешном запуске наблюдался один JSON v1 с `event=ready`. UUID совпал с аргументом дочернего процесса. После выхода Desktop освобождал профиль. Временный каталог попытки исчезал после передачи |
| Повторное открытие | Второй Launcher завершился с кодом 4 без окна. При работающем Desktop прямой повторный запуск завершился с кодом 4. Новый Launcher после нажатия кнопки показал `desktop-running`. PID и окно уже открытого Desktop сохранились |
| Отсутствует исполняемый файл или ресурс | Удаление точки входа дало `missing-bundle`. Отсутствующий `config/demo_platforms.json` в архиве дал `early-exit` и `FileNotFoundError`. После восстановления файла кнопка «Повторить» открыла Desktop |
| Таймаут и отмена | Управляемая локальная фикстура без ready. При отмене и двух таймаутах были разные UUID. Фикстура завершена, временные файлы удалены. Новые попытки запускались из того же окна |
| После аварийного выхода Desktop | Собственный тестовый Desktop завершён через SIGKILL. Следующий запуск в том же профиле восстановился и штатно закрылся |

[Приветствие](welcome.png) · [Инициализация из комплекта](initialization.png) · [Desktop после выхода Launcher](desktop.png) · [Журнал нативных проверок](run.txt)

## Сборка и воспроизведение

Команды выполнялись на Ubuntu. Два штатных архива собраны локально из одного состояния исходников.

```sh
python scripts/release_preflight.py
python scripts/package_desktop.py --source . --out "$desktop_out" --edition new-interface --tag "$tag" --source-sha "$sha"
python scripts/release_preflight.py --tag "$tag" --build-extras Linux-x64 --out "$launcher_out"
```

Тег сборки `v0.4.0-dev.20261219T184345Z.r0.a1.4163b07de9a2`. SHA-256 архивов приведены в журнале. Сборочный стенд предоставлял Ubuntu-библиотеку `libxcb-cursor.so.0` из `libxcb-cursor0`. PyInstaller включил её в `_internal`. При нативном запуске архива `LD_LIBRARY_PATH` был пуст. Исходникам на этом стенде путь к системной библиотеке Qt предоставлен отдельно.

1. Распакуйте оба архива в одну папку вместе со всеми ресурсами. Из любого текущего каталога откройте `launcher/OperatorComplex.Launcher` через файловый менеджер или абсолютный путь к бинарнику без аргументов.
2. Нажмите «Запустить приложение». Дождитесь экрана инициализации и передачи окна. Закройте Desktop. Повторите в том же профиле.
3. Для прогона из исходников используйте [команду Launcher с явными путями](../../../launcher/README.md#linux-x64).
4. Для проверки офлайн запустите в изолированном сеансе без IP-сети. В этом прогоне seccomp возвращал `EPERM` при создании `AF_INET` и `AF_INET6` сокетов. Фильтр унаследовали Launcher и Desktop, а X11 продолжил работать через Unix-сокет.

Локальные проверки прошли. `pytest -q tests` — 474, `unittest discover -s tests -v` — 309, `dotnet test tests/launcher/OperatorComplex.Launcher.Tests.csproj -c Release` — 38. Наборы Python пересекаются. Проверены preflight, исходный smoke Desktop, `--verify-bundle` и `--smoke-test` обоих распакованных компонентов.

## Границы приёмки

- **Windows x64 и macOS 15 arm64 — UNVERIFIED.** Контракт путей сверен с `scripts/package_desktop.py` и DEV workflow. Launcher использует пользовательский именованный mutex .NET, Desktop — `QLockFile` в локальном профиле. Установка, запуск окон и офлайн-передача на этих ОС требуют проверки по #89. [Документация .NET](https://learn.microsoft.com/en-us/dotnet/api/system.threading.namedwaithandleoptions.currentsessiononly?view=net-10.0) · [Документация Qt](https://doc.qt.io/qt-6/qlockfile.html) · [#89](https://github.com/Hazernit/operator-complex-python/issues/89)
- **UNVERIFIED** для интерактивного Wayland, чистой установки ОС, обновления, отката и готового установщика. Проверялись локальные учебные данные и текущая структура распакованных DEV-архивов.
- Блокировки действуют для одного пользователя Launcher и одного локального профиля Desktop. При открытом Desktop Launcher может показать сообщение о занятой сессии, фокус переводится средствами ОС. Runtime Manager, выбор установленного профиля и жизненный цикл Simulation остаются в дорожной карте. #39 и #102 требуют остальной приёмки. [#99](https://github.com/Hazernit/operator-complex-python/issues/99) · [#100](https://github.com/Hazernit/operator-complex-python/issues/100) · [#102](https://github.com/Hazernit/operator-complex-python/issues/102)
