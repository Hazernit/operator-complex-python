# Установка Operator Complex на Windows x64

Если в [DEV-выпуске](https://github.com/Hazernit/operator-complex-python/releases) есть Setup.exe, скачайте его целиком и сверьте хеш с одноимённой строкой в `SHA256SUMS.txt`. Сборка для PR доступна через Actions. Файлы разных тегов не объединяйте.

Для учебной работы с локальными моделями и записями достаточно одного файла Setup.exe. В комплект входят Launcher, Desktop, Python, Qt, WebEngine и среда .NET. Не нужны команды BAT, отдельная установка SDK или загрузка компонентов при установке.

1. В [Desktop dev releases](https://github.com/Hazernit/operator-complex-python/actions/workflows/desktop-dev.yml) выберите проверяемый PR и нужный SHA. В списке артефактов найдите `installer-<тег>-Windows-x64`. Распакуйте ZIP в новую папку. GitHub может запросить вход.
2. Убедитесь, что доверяете исходникам именно этого PR. Сравните SHA-256 файла, например через `Get-FileHash .\*-Setup.exe -Algorithm SHA256` в PowerShell, со значением из соседнего файла `.sha256`. При расхождении прекратите установку.
3. Откройте файл с окончанием `-Windows-x64-Setup.exe`. Выберите локальную папку и при желании ярлык рабочего стола. Установка выполняется для текущего пользователя, по умолчанию в `%LOCALAPPDATA%\Programs\Operator Complex`. Мастер проверяет оба исполняемых файла и ресурсы, добавляет ярлык в меню «Пуск» и предлагает открыть Launcher при завершении.
4. Откройте **Operator Complex**, выберите Desktop и запустите приложение. Для работы без сервера используйте локальный режим. Этот установщик не разворачивает WSL, ROS 2 или Gazebo. Для профиля Simulation под Windows требуется отдельная проверенная Linux-среда.
5. Перед переустановкой или удалением закройте оба окна. Удалите **Operator Complex** через «Параметры» → «Приложения». Храните записи в личной папке. Удаляются зарегистрированные файлы установки и ярлыки. Журналы профиля пользователя сохраняются.

## Если запуск не удался

Проверьте `%LOCALAPPDATA%\OperatorComplex\logs\launcher.log`, `application.log` в той же папке и журнал `Setup Log*.txt` в `%TEMP%`. Не переносите один EXE отдельно от соседних папок. Для проверки конфигурации откройте PowerShell в папке установки и выполните команды по очереди.

```powershell
Start-Process .\launcher\OperatorComplex.Launcher.exe -ArgumentList '--verify-bundle' -Wait -PassThru
Start-Process .\OperatorComplexNewInterface\OperatorComplexNewInterface.exe -ArgumentList '--verify-bundle' -Wait -PassThru
```

Сборка не подписана Authenticode. SHA-256 выявляет изменение файла после сборки, но не удостоверяет личность издателя. SmartScreen и корпоративная политика могут ограничить запуск. При блокировке остановитесь и передайте предупреждение ответственному за выпуск. Публичная подпись потребует доверенного сертификата и защищённого хранения ключа в отдельном контуре выпуска. [Microsoft о SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file), [Microsoft о SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).

## Как проверяется пакет

Ветка PR в [workflow](../../.github/workflows/desktop-dev.yml) использует [Inno Setup 6 из образа Windows 2022](https://github.com/actions/runner-images/blob/main/images/windows/Windows2022-Readme.md). [Отдельный контракт установщиков](../../scripts/native_installer/release.component.json) определяет имена файлов для PR и DEV из main. Тег включает версию Desktop, UTC, номер запуска, попытку и префикс SHA. Версия установщика задаётся отдельно. Проверка сверяет полный SHA, версии обоих компонентов, архитектуру PE и ресурсы.

Нативное испытание требует одноразового профиля Windows. Сценарий откажется работать при наличии одноимённых ярлыков или регистрации. Он выполняет [тихую установку](https://jrsoftware.org/ishelp/topic_setupcmdline.htm), повторную установку, проверку обоих приложений и панели записей, проверку ярлыков и открытие окна через меню «Пуск». Затем он закрывает окно, удаляет комплект и проверяет сохранность контрольной записи. Автоматический запуск в интерактивном мастере проверяется вручную. Результат конкретной сборки подтверждают завершившийся job, файл `verified.json` и журналы в артефакте `installer-qa-<тег>-Windows-x64`. Проверка на Windows Server не заменяет установку на чистой пользовательской Windows 11.
