# Operator Complex для Ubuntu 24.04 x64

Если в [DEV-выпуске](https://github.com/Hazernit/operator-complex-python/releases) есть DEB, скачайте его целиком и сверьте хеш с одноимённой строкой в `SHA256SUMS.txt`. Сборка для PR доступна через Actions. Файлы разных тегов не объединяйте.

Пробный пакет [#59](https://github.com/Hazernit/operator-complex-python/issues/59) устанавливает
Desktop и Launcher из одного DEV-выпуска. Он рассчитан на Ubuntu 24.04 amd64 с графическим сеансом
и glibc 2.39. Python, Qt 6 и среда .NET входят в комплект. Системные библиотеки перечислены в
`Depends` и проверяются менеджером пакетов. Для локальных моделей и записей не нужны сервер,
Docker, ROS 2 или Gazebo. [Дополнительная учебная сцена](../../simulation/README.md) требует отдельной настройки.

## Как установить

1. В [Desktop dev releases](https://github.com/Hazernit/operator-complex-python/actions/workflows/desktop-dev.yml)
   выберите успешный запуск для нужного SHA. При наличии артефакта `installer-<тег>-Linux-x64` распакуйте его и откройте
   каталог с одним файлом `.deb` и его `.deb.sha256`. Для скачивания артефакта GitHub может потребоваться вход.
2. Убедитесь, что доверяете источнику. В этом каталоге выполните `sha256sum -c ./*.deb.sha256` и
   продолжайте только при результате `OK`. Контрольная сумма позволяет проверить целостность,
   пакет не подписан.
3. Откройте DEB через графический менеджер пакетов или выполните `sudo apt install ./*.deb`.
   Перед подтверждением проверьте список зависимостей. При отсутствии библиотек APT может запросить сеть.
4. В меню приложений откройте **Operator Complex**, нажмите **Запустить приложение**.
   После передачи управления окно Launcher закроется. Если Desktop уже открыт, перейдите к нему через панель задач.
   Прямой вход доступен по пути `/opt/operator-complex/OperatorComplexNewInterface/OperatorComplexNewInterface`.
5. Для удаления закройте приложение и выполните `sudo apt remove operator-complex` или используйте
   тот же графический менеджер. Записи храните в личной папке. Установщик не добавляет скрипты
   удаления профилей и не устанавливает системные службы.

При ошибке запуска проверьте `~/.local/share/OperatorComplex/logs/launcher.log`
и `~/.local/state/OperatorComplex/application.log`. Для диагностики комплекта запустите
`/opt/operator-complex/launcher/OperatorComplex.Launcher --verify-bundle` и прямой вход
Desktop с тем же флагом.

## Сборка и проверка для разработчика

Используйте checkout нужного выпуска и Python 3.12. Поместите два штатных архива Linux x64
и исходный `SHA256SUMS.txt` из одного доверенного [DEV-выпуска](https://github.com/Hazernit/operator-complex-python/releases)
в каталог `packages`. Сборщик сверяет SHA-256, формат путей и ссылок, версии, тег, префикс SHA,
архитектуру, точки входа, ресурсы и целевую версию в манифесте Launcher. Проверенные исполняемые
файлы сохраняют соседнее расположение. Повторный запуск требует нового каталога вывода.

Из корня репозитория для контрольного примера:

```sh
tag=v0.4.0-dev.20261219T204624Z.r197.a1.e2ec6f046ed4
python3 scripts/release_preflight.py --tag "$tag"
python3 -m unittest discover -s tests -p test_linux_installer.py -v
python3 scripts/build_linux_installer.py --packages packages --tag "$tag" --out ubuntu-deb
dpkg-deb --info ubuntu-deb/*.deb
python3 installer/linux/check_deb.py ubuntu-deb/*.deb
```

Сборка использует `dpkg-deb`, проверка требует `fakeroot` и `desktop-file-utils`.
Для дополнительной проверки окон нужны Xvfb, xauth, Openbox, xdotool и ImageMagick.

```sh
xvfb-run -a -s '-screen 0 1600x1000x24' bash -ec '
  openbox &
  manager=$!
  trap "kill $manager" EXIT
  python3 installer/linux/check_deb.py ubuntu-deb/*.deb --handoff qa/handoff
'
```

Проверяйте только доверенный пакет. Программа проверки запускает оба установленных приложения.
Каждый запуск создаёт временный корень и профиль. В него копируются версии и списки файлов
системных зависимостей из базы dpkg. Системная база и домашняя папка пользователя не меняются.
Вариант с `--handoff` требует новый каталог для снимков и журналов.
В [workflow](../../.github/workflows/desktop-dev.yml) задача `linux-deb` получает уже проверенную пару архивов
именно из текущего запуска. Контрольные суммы для сборщика вычисляются после скачивания.
Проверенный DEB доступен семь дней как отдельный артефакт. Состав GitHub Release не меняется.

## Границы проверки

| Среда | Что проверено |
| --- | --- |
| Ubuntu 24.04.5 x64, DEV r197, `e2ec6f046ed4` | В отдельном корне dpkg пройдены установка и удаление. Проверены ярлык, ресурсы, smoke обеих программ, сохранение контрольной записи. На Xvfb/Openbox после нажатия кнопки получено `checks=3/3 outcome=ready`, Launcher завершился с кодом 0, окно Desktop осталось видимым |
| Чистая установка Ubuntu и обычный графический сеанс | Требуется независимая проверка установки через GUI, запуска из системного меню с отключённой сетью, Wayland и удаления. В тесте ярлык проверяется по полям, Launcher запускается по его пути внутри тестового корня |
| Другие дистрибутивы и архитектуры | Не проверены. Пакеты и версии системных библиотек рассчитаны на Ubuntu 24.04 amd64 |
| Профиль Simulation, обновление и откат | Требуют отдельной приёмки по #101, #103 и #106 |
