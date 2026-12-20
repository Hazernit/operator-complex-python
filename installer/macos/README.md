# Установка Operator Complex на Mac с Apple Silicon

Если в [DEV-выпуске](https://github.com/Hazernit/operator-complex-python/releases) есть DMG, скачайте его целиком и сверьте хеш с одноимённой строкой в `SHA256SUMS.txt`. Сборка для PR доступна через Actions. Файлы разных тегов не объединяйте.

1. В [Desktop dev releases](https://github.com/Hazernit/operator-complex-python/actions/workflows/desktop-dev.yml) выберите проверяемый PR и нужный SHA. Скачайте `installer-<тег>-macOS-arm64` и распакуйте ZIP в пустую папку. GitHub может запросить вход.
2. Убедитесь, что доверяете этому PR. В каталоге с DMG проверьте контрольную сумму командой `shasum -a 256 -c ./*.dmg.sha256`. При расхождении остановите установку.
3. Откройте DMG в Finder и перетащите **Operator Complex.app** на значок «Программы». Дождитесь окончания копирования и извлеките образ. Откройте приложение из «Программ» и выберите Desktop.
4. Для завершения закройте Desktop. При передаче управления в Desktop окно Launcher закрывается самостоятельно. Для удаления завершите работу приложения и переместите **Operator Complex.app** из «Программ» в Корзину. Храните записи в личной папке вне приложения.

Launcher и Desktop поставляются вместе со средами .NET, Python, Qt и WebEngine. В локальном режиме можно работать с учебными моделями и записями. DMG не устанавливает виртуальную машину, ROS 2 и Gazebo. Управление Linux-средой Simulation на macOS требует отдельной приёмки.

## Диагностика и подпись

Проверяйте `~/Library/Logs/OperatorComplex/application.log` и журнал `OperatorComplex/logs/launcher.log` в каталоге локальных данных пользователя, обычно `~/.local/share` или `~/Library/Application Support`. Если приложение установлено в системную папку «Программы», проверка комплекта доступна через Терминал.

```sh
app="/Applications/Operator Complex.app"
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/OperatorComplex" --verify-bundle
"$app/Contents/Resources/Runtime/OperatorComplexNewInterface.app/Contents/MacOS/OperatorComplexNewInterface" --verify-bundle
```

Подпись приложения ad hoc служит локальной проверке неизменности. DMG не подписан. Подпись Developer ID и нотарификация отсутствуют. Загруженное приложение может заблокировать Gatekeeper. При блокировке прекратите запуск и передайте текст сообщения ответственному за выпуск. Не отключайте системные проверки. Для публичного распространения потребуется подготовить подписанные компоненты и образ, отправить комплект через `notarytool`, проверить результат и прикрепить ответ Apple. [Подробности у Apple](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution).

## Как проверяется пакет

[Отдельный контракт установщиков](../../scripts/native_installer/release.component.json) определяет версию и имя для артефактов PR и DEV. Выпуск из main требует успешной проверки всех трёх установщиков. [Нативная проверка](../../scripts/build_native_installer.py) сверяет полный SHA, версии, ресурсы и архитектуру arm64. Она создаёт приложение и ad hoc подпись, проверяет образ, монтирует его только для чтения, копирует пакет в отдельную временную папку, извлекает DMG и запускает проверку точки входа, Desktop и панели записей. Затем сценарий проверяет переход из установленного Launcher в Desktop и удаляет временную копию. Системная папка «Программы» при этом не меняется.

Проверяйте результат для конкретного SHA по завершившемуся заданию macOS и файлу `verified.json` в артефакте `installer-qa-<тег>-macOS-arm64`. Проверка скачанного через браузер файла на чистом Mac с Gatekeeper и обычным профилем пользователя остаётся отдельной.
