# Учебная Simulation

[Issue #104](https://github.com/Hazernit/operator-complex-python/issues/104) · [Dashboard v2](../docs/dashboard-v2.md) · [Целевой UX](../docs/UNIFIED_DESKTOP_SIMULATION_UX.md)

## Проверка учебной среды на примере TurtleBot3

[Урок Waffle](gazebo/README.md) позволяет открыть стандартный полигон, записать
одометрию, данные IMU, сканы LiDAR и положения колёс через односторонний мост ROS 2.
[Зафиксированную выборку](../docs/qa/gazebo-5-50/waffle.json) можно проверить
обычным Python без запуска симулятора. [Протокол № 5 и № 50](../docs/qa/gazebo-5-50/README.md)
содержит два повтора, снимки, известные ограничения и порядок независимой проверки.
[Упражнение colcon](learning/README.md) проверяет обмен тремя учебными строками.

## Учебный порт в 3D

[БПЛА, грузовой робот и катер](gazebo/FLEET.md) движутся в одном мире Gazebo Harmonic.
Можно осмотреть сцену, приостановить время, получить синхронные показания трёх
виртуальных датчиков и сохранить занятие. Для выбора геометрии предусмотрен
[локальный каталог моделей](gazebo/fleet_models.json).

## Маятник

Одна локальная сцена для Ubuntu x64 с Gazebo Harmonic. Груз на шарнире стартует
с отклонением и колеблется под действием физики Gazebo. В Desktop видны
горизонтальное отклонение X, координата Y, время получения показания в UTC и состояние
источника. Масштаб индикатора от −1 до +1 м. На схеме положение груза рассчитано по
измеренной координате X и длине подвеса из SDF. Физику рассчитывает Gazebo.
Внизу показаны последние 100 отсчётов по порядку поступления. Повторный ответ
с тем же курсором не добавляет точку. При потере связи линия прерывается.
Рядом с графиком журнал отмечает запрос на запуск, получение первых данных,
потерю и восстановление телеметрии, завершение занятия и ошибки. Время указано
в UTC. Последние 100 событий доступны и после возврата к выбору занятия
в том же окне Desktop.
Нормальный результат в первые секунды — смена знака X, размах более 0,4 м и Y вблизи
нуля. [Сцена SDF](../backend/simulation/pendulum.sdf) содержит все свои ресурсы.

### Запуск из Desktop

Подготовьте Python, совместимый с установленными модулями Gazebo Transport 13 и
Gazebo Msgs 10. Установите Gazebo Harmonic и соответствующие Python-модули.
Для поставки Gazebo через ROS 2 Jazzy на Ubuntu 24.04 активируйте окружение поставщика
командой `source /opt/ros/jazzy/setup.bash` перед открытием Desktop. По умолчанию сцена использует
Gazebo Transport напрямую. Запуск ROS-узлов в этом режиме не требуется.

Из корня репозитория в подготовленном Python 3.12:

```sh
python -m pip install . './backend[simulation]'
gz sim --force-version 8 --versions
python -c 'from gz.transport13 import Node; from gz.msgs10.odometry_pb2 import Odometry'
python main.py
```

1. В боковой панели откройте **3D-симуляция** и нажмите **Учебная сцена Gazebo**.
2. Нажмите **Запустить маятник**. Статус Simulation появится после первого свежего
   показания, а схема и график начнут показывать отклонение груза.
3. Нажмите **Завершить занятие**, вернитесь к локальным моделям и записям или
   закройте Desktop. Любой из этих способов завершает процессы занятия.

Для распакованного Desktop укажите абсолютный путь к подготовленному Python через
`OPERATOR_SIMULATION_PYTHON`. Установите Backend с расширением `simulation` в это
окружение. В исходниках по умолчанию используется Python, запустивший Desktop.
Опция нужна только для Gazebo. Локальные модели и TXT доступны без Backend,
Gazebo, ROS 2, Docker, PostgreSQL и дополнительных модулей Python.

### Как идут данные

Desktop запускает локального провайдера в отдельной группе процессов. Он
создаёт собственную сессию Gazebo Transport на loopback и подписывается на
`/model/lesson_pendulum/odometry`. Когда
[OdometryPublisher Gazebo 8](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1OdometryPublisher.html)
публикует координаты, провайдер записывает их с `source: "simulation"` в репозиторий
Dashboard v2. Desktop читает снимки `GET /api/v2/vehicles` через локальный случайный
порт и передаёт их `DashboardV2Client`. Публикация WebSocket доступна потребителям v2.
У этой сцены в Desktop опрос REST-снимков каждые 160 мс.

Если провайдер недоступен или показание устарело, Desktop снимает маркер и сообщает
почему. Следующий успешный старт получает отдельный `stream_id`. При штатном
закрытии Desktop закрывает канал дочернего процесса, после чего провайдер останавливает
Gazebo и локальный API. Если провайдер завис, Desktop завершает выделенную группу
этого занятия. Это временная граница для одной сцены до подключения Runtime Manager
из [#99](https://github.com/Hazernit/operator-complex-python/issues/99).

### Канал ROS 2 для маятника

На Ubuntu 24.04 x64 можно передать одометрию этой же сцены через ROS 2 Jazzy.
Для подготовленной установки Harmonic через ROS APT нужны `ros-jazzy-ros-gz-bridge`,
`ros-jazzy-rclpy`, `ros-jazzy-nav-msgs` и `ros-jazzy-rmw-fastrtps-cpp`.
Выберите Python 3.12 с доступом к системным зависимостям ROS, например окружение,
созданное с `/usr/bin/python3 -m venv --system-site-packages`. Установите в него
Desktop и Backend по инструкции выше. Проверьте окружение и запустите приложение.

```bash
source /opt/ros/jazzy/setup.bash
python -c 'import rclpy, nav_msgs.msg, ament_index_python, fastapi'
OPERATOR_PENDULUM_TRANSPORT=ros2 python main.py
```

Откройте **Учебная сцена Gazebo → Запустить маятник**. Провайдер сам запускает
`parameter_bridge` из пакета `ros_gz_bridge`. Из Gazebo поступает только одометрия,
которую мост публикует как `nav_msgs/msg/Odometry` в отдельном топике
`/operator/lesson_<stream_id>/odometry`. Для этого процесса заданы Fast DDS, область
обнаружения `LOCALHOST` и отдельное имя раздела Gazebo. Обратного моста команд нет.
Ограничение обнаружения не заменяет сетевую изоляцию стенда.

Backend принимает только новые отметки времени симулятора и конечные координаты X и Y.
В Dashboard v2 передаётся время получения в UTC. В обоих вариантах UI показывает
`Simulation · Gazebo · Dashboard v2`. Отличить путь через ROS можно по запуску
`parameter_bridge` и сообщению `Creating GZ->ROS Bridge` в диагностике.
При отказе моста занятие останавливается и сообщает причину. Для нового сеанса
нажмите **Запустить маятник**. Автоматического перехода к другому источнику нет.
Для прямого транспорта снимите переменную или выберите `gazebo`.

## Проверка

```sh
python -m pip install './backend[simulation,test]'
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 QT_QPA_PLATFORM=offscreen \
  python -m pytest -q -s tests/integration/gazebo_pendulum_smoke.py
```

Тест реально открывает сцену из окна Desktop, проверяет три запуска с разными
курсорами, изменение координат, поток v2 и завершение процессов. В первом цикле
он временно останавливает только свой локальный провайдер, проверяет потерю связи
и продолжение после восстановления. Обычная регрессия Desktop дополнительно
проверяет возврат к открытой TXT-записи при недоступном Gazebo.

С включённым ROS 2 выполните также проверку отказа моста и повторного запуска.
Тест предназначен для Linux с `/proc` и поддержкой `pidfd`. Он завершает только
мост, который запустил проверяемый провайдер и чей топик соответствует текущей сессии.

```bash
OPERATOR_PENDULUM_TRANSPORT=ros2 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 QT_QPA_PLATFORM=offscreen \
  python -m pytest -q -s tests/integration/gazebo_pendulum_smoke.py tests/integration/ros2_pendulum_smoke.py
```

Пауза физики, сохранение результата занятия, встроенный 3D-просмотр и полный
каталог остаются в [#104](https://github.com/Hazernit/operator-complex-python/issues/104).
Установка полного профиля и перенос на Windows/macOS требуют отдельных проверок.

## Отдельная проверка отображения TurtleBot3

- [Отображение контрольной сцены TurtleBot3 на Ubuntu](../docs/research/gazebo-display-baseline-2026-12-19.md) — команды, версии, скриншоты, ограничения и выбор базового стека для #24.
- [Первичное исследование Jazzy/Harmonic](../docs/research/ros2-jazzy-gazebo-harmonic-tb3.md) — опыт WSL2, мост ROS–Gazebo и проверка штатной телеметрии.

[Стек проекта](../docs/TECH_STACK.md) · [Архитектура](../docs/SYSTEM_ARCHITECTURE.md)
