# Урок 1. Передача трёх строк в ROS 2 Jazzy

[Задача #49](https://github.com/Hazernit/operator-complex-python/issues/49) · [Протокол базовой среды](../../docs/research/ros2-jazzy-gazebo-harmonic-tb3.md)

Пакет `operator_text_lesson` 0.1.0 проверяет, как два узла в одном процессе обмениваются
записанной последовательностью `std_msgs/msg/String`. Получатель должен увидеть все три строки
по порядку за восемь секунд. Для каждого запуска создаётся новый топик. В тесте задано
`ROS_AUTOMATIC_DISCOVERY_RANGE=OFF`. Он не ищет другие процессы, не использует
оборудование, Gazebo, Backend или Desktop. Пакет выполняет упражнение при `colcon test`
и не добавляет исполняемые файлы в дистрибутив приложения.

## Воспроизведение

Для Ubuntu 24.04 x64 с настроенным репозиторием [ROS 2 Jazzy](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html)
установите отсутствующие зависимости в учебной среде.

```bash
sudo apt install cmake python3-colcon-common-extensions python3-pytest \
  ros-jazzy-ament-cmake ros-jazzy-ament-cmake-pytest ros-jazzy-rclpy \
  ros-jazzy-std-msgs ros-jazzy-rmw-fastrtps-cpp
```

Запустите из корня репозитория в Bash. Для каждого повтора нужен пустой каталог сборки.
Исходники остаются на месте. Временный каталог содержит `build/`, `install/` и `log/`.

```bash
source /opt/ros/jazzy/setup.bash
src="$PWD/simulation/learning/src"
ws="$(mktemp -d)"
echo "$ws"
(
  set -e
  cd "$ws"
  colcon build --base-paths "$src" --packages-select operator_text_lesson \
    --cmake-args -DPython3_EXECUTABLE=/usr/bin/python3
  colcon test --base-paths "$src" --packages-select operator_text_lesson \
    --event-handlers console_direct+ --return-code-on-test-failure
  colcon test-result --verbose
)
```

Успешный запуск показывает `Получено 3 из 3: ['01 Начало', '02 Измерение', '03 Конец']`,
`1 passed` и `1/1 Test` в CTest. Сводка colcon может учитывать также обёртку CTest.
Ноль найденных тестов означает, что проверка не состоялась.

| Симптом | Что проверить |
| --- | --- |
| `No module named catkin_pkg` или `pytest` | В журнале CMake должен быть указан системный `/usr/bin/python3`. После смены интерпретатора создайте новый каталог сборки |
| `ignoring unknown package` | Обе команды colcon должны получить один и тот же абсолютный `--base-paths` |
| Ошибка UDP или `getifaddrs` | Проверьте разрешение на локальные сокеты в изолированной среде. Не расширяйте область обнаружения ROS |

Контрольный прогон 20.12.2026 на Ubuntu 24.04.5 x64 использовал Python 3.12.3, CMake 3.28.3,
colcon-core 0.21.3, ament_cmake 2.5.7, rclpy 7.1.13 и pytest 7.4.4. В отдельном сетевом
пространстве только с `lo` получены все три строки. Проверен новый каталог сборки на уже
подготовленной ОС. Для приёмки нужны повтор другим участником и установка на чистом стенде.
Для нового учебного кода не выбрана отдельная лицензия (`NOASSERTION`).
