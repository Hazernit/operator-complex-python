# Gazebo Sim · проверка отображения TurtleBot3 и выбор базовой среды

19 декабря 2026 г. · [Issue #24](https://github.com/Hazernit/operator-complex-python/issues/24) · база репозитория [`6dd10f5`](https://github.com/Hazernit/operator-complex-python/commit/6dd10f55c583b0c4ed1cbd94c7e354fe7ccc9479)

**Решение для учебного стенда:** сохранить Ubuntu 24.04 LTS / ROS 2 Jazzy / Gazebo Harmonic. **READY** для автономного отображения контрольной сцены на проверенной Ubuntu x64. Ubuntu 26.04 / Lyrical / Jetty имеет на два года более длинный срок поддержки и подходит для сравнительного прогона при планировании миграции. Её отображение, производительность и поставка остаются **UNVERIFIED**. Оснований для ADR о смене стека сейчас нет.

## Что взято из предыдущих проверок

| Материал | Что он подтверждает |
|---|---|
| [Отчёт Ssonamy, PR #133](https://github.com/Hazernit/operator-complex-python/pull/133) | Уже выбраны штатный мир `tb3_sandbox` и TurtleBot3 Waffle из `nav2_minimal_tb3_sim`. На Ubuntu 24.04.5 в WSL2/WSLg автор открыл GUI, зафиксировал его аварийный выход и продолжил проверку штатного моста, телеметрии и движения в серверном режиме. |
| [Независимый прогон, PR #135](https://github.com/Hazernit/operator-complex-python/pull/135) | На нативной Ubuntu 24.04.5 x64 создали ту же сущность и получили `/scan`, `/odom` и `/imu`. GUI в том протоколе не проверялся. [Журнал QA](../qa/linux-2026-12-19/run.txt). |
| [Граница Simulation](../../simulation/README.md) и [ADR-001](../ADR-001-component-architecture.md) | ROS 2 и Gazebo относятся к изолированному учебному сценарию. Открытый [PR #154](https://github.com/Hazernit/operator-complex-python/pull/154) использует другую сцену, маятник, для отдельной работы по #104. |

## Официальные сведения и проверка на 19.12.2026

| Критерий | Ubuntu 24.04 Noble / Jazzy / Harmonic | Ubuntu 26.04 Resolute / Lyrical / Jetty | Источник и вывод |
|---|---|---|---|
| Совместимость | Noble amd64/arm64 — ROS Tier 1. Gazebo Sim 8, штатная связка Jazzy. | Resolute amd64/arm64 — ROS Tier 1. Gazebo Sim 10, штатная связка Lyrical. Lyrical на Noble — Tier 3, сборка из исходников. | Jetty deb доступен и для Noble как отдельный Gazebo. Матрица Gazebo отмечает Jazzy + Jetty как несовместимую комбинацию. Для зависимостей моста, плагинов и SDK сохранять штатную пару. [Матрица Gazebo](https://gazebosim.org/docs/latest/ros_installation/) · [Tier Jazzy](https://www.ros.org/reps/rep-2000.html#jazzy-jalisco-may-2024-may-2029) · [Tier Lyrical](https://docs.ros.org/en/lyrical/Releases/lyrical/supported-platforms.html) · [Jetty deb](https://gazebosim.org/docs/jetty/install_ubuntu/) |
| Срок поддержки | Стандартное обслуживание Ubuntu до 31.05.2029 по release notes. ROS 2 Jazzy и Gazebo Harmonic до мая 2029. | Стандартное обслуживание Ubuntu, ROS 2 Lyrical и Gazebo Jetty до мая 2031. | Для 24.04 взята точная дата из release notes. Ubuntu Pro продлевает покрытие пакетов Ubuntu в рамках программы. Сроки ROS и Gazebo определяют сами проекты. [Noble release notes](https://documentation.ubuntu.com/release-notes/24.04/) · [Ubuntu release cycle](https://ubuntu.com/about/release-cycle) · [ROS REP 2000](https://www.ros.org/reps/rep-2000.html) · [Lyrical release](https://docs.ros.org/en/lyrical/Releases/Release-Lyrical-Luth.html) · [Gazebo EOL](https://gazebosim.org/docs/latest/releases/) |
| Пакеты | `ros-jazzy-ros-gz` ставит Harmonic через Gazebo vendor-пакеты ROS. `ros-jazzy-nav2-minimal-tb3-sim` и `ros-jazzy-xacro` получены из ROS APT. Версии конкретной установки ниже. | Для Resolute amd64 ROS build farm показывает `ros_gz` 3.0.12-1, `gz_sim_vendor` 0.4.8-1, `nav2_minimal_tb3_sim` 1.3.0-1, `xacro` 2.2.0-1. Эти номера относятся к релизам пакетов, версия Sim определяется отдельно. | Наличие пакетов на amd64 подтверждено индексами и для Noble локальным `apt-cache policy`. ROS vendor-путь достаточно подключить через ROS APT. Для отдельного Gazebo OSRF поставляет `gz-harmonic` и `gz-jetty`. [Jazzy deb](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html) · [Harmonic deb](https://gazebosim.org/docs/harmonic/install_ubuntu/) · [Lyrical deb](https://docs.ros.org/en/lyrical/Get-Started/Installation/Ubuntu-Install-Debs.html) · [Индекс Lyrical amd64](https://repo.ros2.org/status_page/ros_lyrical_default.html) |
| Системные требования | Доказательства с Core i9-9900K, 62 GiB доступной ОС физической RAM, RTX 4070 и X11. WSL2-стенд #133 имел 16 GB и Intel Iris Xe. Оба значения описывают стенды. Ubuntu приводит ориентир от 25 GB диска для обычной установки Desktop. [Гайд установки Ubuntu Desktop](https://ubuntu.com/tutorials/install-ubuntu-desktop#2-requirements). | Canonical указывает для комфортного Ubuntu Desktop 26.04 двухъядерный CPU от 2 GHz, 6 GB RAM и 25 GB диска. В Tier 1 Lyrical указан Python 3.14.3 на момент релиза, на проверенном Noble — Python 3.12.3. | Требования Ubuntu относятся к ОС. Минимум CPU/RAM/VRAM, установочный размер и пороги FPS/RTF для урока ещё предстоит измерить. [Требования Resolute](https://documentation.ubuntu.com/release-notes/26.04/#requirements-and-compatibility) · [Зависимости Lyrical](https://docs.ros.org/en/lyrical/Releases/lyrical/supported-platforms.html#dependency-requirements) |
| Графика | Ogre2/OpenGL 4.5 на NVIDIA и Qt/XCB подтверждены журналом. GUI WSLg у #133 открывался, затем завершился с ошибкой. | Ogre2 по умолчанию. Фактический драйвер, GPU гостя, GUI и доступность датчиков на Resolute требуют прогона. | Для Ogre2 Gazebo рекомендует OpenGL выше 3.3, предпочтительно 4.3+. Серверный `-s` убирает GUI. Датчикам с рендером всё равно нужен графический backend, для EGL без X есть отдельный `--headless-rendering`. [Harmonic troubleshooting](https://gazebosim.org/docs/harmonic/troubleshooting/#ubuntu) · [Jetty troubleshooting](https://gazebosim.org/docs/jetty/troubleshooting/#ubuntu) · [EGL](https://gazebosim.org/api/sim/8/headless_rendering.html) |
| Лицензии | Apache-2.0 для Gazebo Sim, `ros_gz` и исходного пакета примера по `LICENSE` и `package.xml`. Атрибуция мира и сеток ниже. | Те же upstream-проекты. При фиксации Jetty/Lyrical сверить уведомления именно выбранных релизов, поставляемых библиотек и ресурсов урока. | При включении зависимостей в дистрибутив нужен перечень компонентов и ресурсов с версиями, лицензиями и уведомлениями. Для материалов из Fuel учитывать условия конкретной модели. [Gazebo Sim LICENSE](https://github.com/gazebosim/gz-sim/blob/gz-sim8/LICENSE) · [ros_gz LICENSE](https://github.com/gazebosim/ros_gz/blob/jazzy/LICENSE) · [SPDX](https://spdx.org/licenses/) |
| Учебная воспроизводимость | Сервер и мост проверены в #133/#135. Этот прогон добавляет независимое подтверждение GUI и отображения Waffle, с закреплёнными ресурсами. | Бинарный пакет примера есть, но версия 1.3.0 отличается от проверенной 1.0.1. Требуется сверить мир, запуск, ресурсы, мост и вывод сцены. | Совпадение имени пакета и наличие APT-записи подтверждают доступность, а результат урока подтверждают запуск и артефакты. Сравнение FPS/RTF, памяти и холодного старта выполняется на сопоставимых стендах. |
| Локальная поставка | Доступность APT-пакетов и запуск из предустановленной среды с одним loopback подтверждены для отдельного учебного сценария. Для поставки нужны закреплённый набор пакетов, проверка графики и управление дочерними процессами на чистой системе. | Ubuntu deb даёт тот же класс пути установки и более долгую поддержку. Переход меняет базовую ОС, ABI Gazebo Sim и системные зависимости. | Путь поставки через отдельный профиль Simulation следует проверять в #100/#101, включая установку, обновление, откат, отсутствие внешней сети после установки и завершение принадлежащих сессии процессов. |

Таблица Gazebo рекомендует 26.04/Lyrical/Jetty для новых установок. Для текущего учебного сценария уже есть подтверждения на двух средах, команды и зафиксированные ресурсы Jazzy. Преимущество Jetty по сроку поддержки само по себе не подтверждает выигрыш по воспроизводимости, графике или сопровождению поставки.

## Стенд и запуск контрольной сцены

- Ubuntu 24.04.5 LTS, ядро `7.0.0-44-generic`, `x86_64`, нативная система. Xorg/X11, Qt 5.15.13 (`5.15.13+dfsg-1ubuntu1`), `xcb`. NVIDIA RTX 4070 (12 282 MiB), драйвер `620.73.04`, OgreNext `2.3.3`, `GL_VERSION 4.5.0 NVIDIA 620.73.04` и `GL_RENDERER NVIDIA GeForce RTX 4070/PCIe/SSE2`.
- ROS 2 Jazzy `ros-base 0.11.0-1noble.20261105.164630`, Gazebo Harmonic `gz-sim 8.15.0` (`gz-sim-vendor 0.0.13-1noble.20261031.125555`), `gz-gui 8.4.0`, `gz-rendering 8.3.0`, SDFormat `14.9.0`.
- `ros-jazzy-ros-gz-sim 1.0.25-1noble.20261105.125630`, `ros-jazzy-ros-gz-bridge 1.0.25-1noble.20261105.093704`, `ros-jazzy-xacro 2.1.1-1noble.20261025.230251`, `ros-jazzy-nav2-minimal-tb3-sim 1.0.1-1noble.20261105.143350`. Полные версии vendor-пакетов и контрольные суммы записаны в [протоколе](gazebo-display-baseline-2026-12-19/run.txt).

Для подготовленного Ubuntu Noble настройте [официальный ROS APT](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html#set-up-your-system) и установите зависимости. На проверяемом стенде пакеты уже были установлены.

```bash
sudo apt update
sudo apt install ros-jazzy-ros-base ros-jazzy-ros-gz \
  ros-jazzy-nav2-minimal-tb3-sim ros-jazzy-xacro
```

Перед запуском в каждом терминале задайте **одинаковые** ROS domain и Gazebo partition, свободные на вашем стенде. Пути ниже соответствуют установке через ROS APT. Для стенда с X11 задайте `QT_QPA_PLATFORM=xcb`.

```bash
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=124 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export GZ_PARTITION=issue24-tb3
share="$(ros2 pkg prefix nav2_minimal_tb3_sim)/share/nav2_minimal_tb3_sim"
export GZ_SIM_RESOURCE_PATH="$share/models:$(dirname "$share")"
```

1. В терминале 1 создайте SDF во временном каталоге и оставьте окно и сервер работать. В `tb3_sandbox.sdf.xacro` версии 1.0.1 значение `headless` по умолчанию равно `true`. Явное `headless:=false` включает `SceneBroadcaster`.

   ```bash
   export QT_QPA_PLATFORM=xcb
   world_dir="$(mktemp -d)"
   xacro "$share/worlds/tb3_sandbox.sdf.xacro" headless:=false -o "$world_dir/tb3_sandbox.sdf"
   gz sim -v 4 -r "$world_dir/tb3_sandbox.sdf"
   ```

2. Когда `gz service -l` из второго терминала покажет `/world/default/create`, загрузите штатную модель и мост.

   ```bash
   ros2 launch nav2_minimal_tb3_sim spawn_tb3.launch.py
   ```

3. Из третьего терминала проверьте сущность и по одному сообщению каждого типа. При завершении нажмите Ctrl+C сначала в терминале моста, затем в терминале Gazebo.

   ```bash
   gz model --list
   timeout 12s ros2 topic echo --once --no-daemon /scan sensor_msgs/msg/LaserScan
   timeout 12s ros2 topic echo --once --no-daemon /odom nav_msgs/msg/Odometry
   timeout 12s ros2 topic echo --once --no-daemon /imu sensor_msgs/msg/Imu
   ```

В контрольном прогоне был отдельный Linux network namespace с единственным `lo` и пустой таблицей маршрутов, созданный через `unshare --user --map-root-user --net` и `ip link set lo up`. Сеанс использовал существующий локальный X11 через Unix-сокет. Три терминала при таком повторе должны находиться в одном namespace. Локальные ресурсы загрузились, `gz model --list` показал `turtlebot3_world` и `turtlebot3_waffle`, команда создания вернула `Entity creation successful`. Три чтения ROS завершились с кодом 0. Для крупного плана использован сервис `/gui/move_to/pose` камеры пользователя с результатом `data: true`. Gazebo и launch завершены SIGINT по собственным группам, обе вышли с кодом 0. Контрольный сеанс длился около 20 секунд. Команды движения модели не отправлялись.

| Общий вид мира | TurtleBot3 Waffle внутри полигона |
|---|---|
| ![Окно Gazebo со сценой tb3_sandbox и деревом сущностей](gazebo-display-baseline-2026-12-19/tb3-native-overview.png) | ![Окно Gazebo с приближённой моделью TurtleBot3 Waffle](gazebo-display-baseline-2026-12-19/tb3-native-waffle.png) |

Снимки сделаны с клиентского окна Gazebo на том же стенде. Полные команды, ответы, фрагменты журналов и версии сохранены в [run.txt](gazebo-display-baseline-2026-12-19/run.txt).

### Диагностика и происхождение ресурсов

- `Unable to find uri[model://turtlebot3_world]` при статической проверке `gz sdf -k` воспроизведено. С `SDF_PATH="$share/models"` валидатор нашёл модель и вернул код 255 с `Non-unique names detected in <link name='symbol'>` для пар collision/visual исходной сцены. Gazebo открыл сцену с `GZ_SIM_RESOURCE_PATH` и отобразил обе сущности. Строгая валидация остаётся ограничением пакета 1.0.1, если #30 сделает её критерием комплекта.
- В рантайме зафиксированы предупреждения об EGL/DRI2, устаревших Ogre material scripts и `gz_frame_id` вне схемы SDF. При наличии только loopback Gazebo Transport сообщил, что выбрал `127.0.0.1`. Подтверждение успешного рендера дают фактический OpenGL renderer и кадры. [Руководство по переносу материалов](https://gazebosim.org/api/sim/8/migrationsdf.html#materials).
- Мир `worlds/tb3_sandbox.sdf.xacro`, робот `urdf/gz_waffle.sdf.xacro` и launch сверены побайтно с upstream-тегом `1.0.1`, коммит `6b64127f0e0d677ecdaa458bce57b89119cb08ee`. SHA-256 исходного мира `466ebfb9f3dc39c46829a01c405543091d428839c15697d80ddb8fab6dff7771`, сгенерированного GUI SDF `fa4c0d0b6b299c11bb813de64d451cd5f0f9e9b5205823a163e07f6e7c4ec745`. Модель мира 1.0 атрибутирована Taehun Lim (ROBOTIS), общие сетки TurtleBot3 2.0 — Will Son (ROBOTIS) по `model.config`. PR содержит ссылки на источник и PNG эксперимента. Для перепаковки самих сеток и других зависимостей нужна проверка уведомлений и происхождения пофайлово. [Тег и LICENSE](https://github.com/ros-navigation/nav2_minimal_turtlebot_simulation/tree/1.0.1) · [Мир](https://github.com/ros-navigation/nav2_minimal_turtlebot_simulation/blob/1.0.1/nav2_minimal_tb3_sim/models/turtlebot3_world/model.config) · [Общие сетки](https://github.com/ros-navigation/nav2_minimal_turtlebot_simulation/blob/1.0.1/nav2_minimal_tb3_sim/models/turtlebot3_model/model.config).

## Передача результатов

| Задача | Что можно взять из #24 | Где остаётся проверка |
|---|---|---|
| [#30](https://github.com/Hazernit/operator-complex-python/issues/30) | `tb3_sandbox` + Waffle как контрольный пример, upstream-тег, SHA, команды, два кадра, диагностика и атрибуция. | Отдельный версионированный комплект задания, учёт лицензий всего комплекта и независимый повтор по его инструкции. |
| [#98](https://github.com/Hazernit/operator-complex-python/issues/98) | Тот же хеш исходного мира и проверяемые признаки успеха. Для сравнения зафиксировать renderer гостя или хоста, модель, кадры и телеметрию. | На Mac Apple Silicon нужен отдельный сравнительный стенд. Homebrew-бинарник Harmonic для macOS Sequoia arm64 сам по себе даёт только путь установки Gazebo. Официальное руководство предупреждает о нестабильности GUI. Нативный ROS/Gazebo, VM, QEMU, локальный вывод и подписанный комплект остаются **UNVERIFIED**. [Harmonic на macOS](https://gazebosim.org/docs/harmonic/install_osx/) · [Ограничения GUI](https://gazebosim.org/docs/latest/getstarted/#macos). |
| [#100](https://github.com/Hazernit/operator-complex-python/issues/100) | Ubuntu x64 как эталон. Подтверждены отдельный локальный сеанс и выход его групп процессов в стендовом запуске. Для проверки готовности доступны `/world/default/create`, наличие модели и первые сообщения ROS. | Проверить контракт провайдера, пять циклов, отказ графики, изоляцию чужого сеанса, чистую установку и откат. Windows WSL2/WSLg остаётся кандидатом, нативный Jetty на Windows имеет экспериментальную поддержку. [WSLg](https://learn.microsoft.com/en-us/windows/wsl/tutorials/gui-apps) · [Jetty на Windows](https://gazebosim.org/docs/jetty/install_windows/). |

**UNVERIFIED в этом дополнении:** практический прогон Jetty/Lyrical, долгий тест GUI, минимальные ресурсы и измерение FPS/RTF, Ubuntu arm64, Windows/macOS, чистая установка и поставка профиля Simulation. Интеграция с Desktop и Runtime Manager принимается в связанных задачах. Nav2/SLAM в контрольный графический сценарий не входили.
