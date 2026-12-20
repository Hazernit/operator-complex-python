# Повторение двух гражданских опытов

Проверенная среда — Ubuntu 24.04.5 x86_64, ROS 2 Jazzy, Gazebo Harmonic (`gz sim --versions` показывает 8.15.0), `rosbag2_storage_mcap` 0.26.11. Для чтения `.tlog` используется Python-пакет `gz.msgs10`, входящий в окружение Gazebo Harmonic. Требуются `ip`, `unshare` и GNU `time`. Используйте пустой рабочий каталог с копиями `physics_lab.sdf`, `recorded_lesson.py` и `inspect_gazebo_lesson.py`.

## Синтетическая запись MCAP

```bash
source /opt/ros/jazzy/setup.bash
for run in a b; do
  /usr/bin/time -f 'elapsed_s=%e user_s=%U sys_s=%S maxrss_kib=%M cpu=%P' \
    -o "timing-bag-$run.txt" \
    python3 recorded_lesson.py "bag-$run" > "result-bag-$run.json" || exit
done
cmp result-bag-a.json result-bag-b.json
```

Скрипт работает с файлами напрямую. При несовпадении ожидаемых чисел он завершится с ошибкой. Сравнение JSON проверяет воспроизводимость итоговых метрик независимо от служебных метаданных контейнера MCAP.

## Gazebo, падение образца и пассивный виртуальный IMU

```bash
source /opt/ros/jazzy/setup.bash
gz sdf -k physics_lab.sdf
unshare --user --map-root-user --net bash -c '
  set -eu
  ip link set lo up
  ip link set lo multicast on
  export GZ_IP=127.0.0.1 GZ_PARTITION=civilian-physics-lab
  for run in 1 2 3; do
    timeout -s INT 17s /usr/bin/time \
      -f "elapsed_s=%e user_s=%U sys_s=%S maxrss_kib=%M cpu=%P" \
      -o "timing-gz-$run.txt" gz sim -s -r --seed 42 --iterations 5000 \
      --record-path "$PWD/gz-$run" --record-topic "/lab/imu" \
      --record-topic "/clock" -v 3 "$PWD/physics_lab.sdf" \
      > "gz-$run.stdout.log" 2>&1
  done
'
python3 inspect_gazebo_lesson.py gz-{1,2,3}/state.tlog > result-gazebo.json
```

У симулятора только loopback внутри отдельного сетевого пространства. Среда должна разрешать создание пространства имён, локальные сокеты и настройку его loopback-интерфейса. Валидатор читает записи в режиме read-only. Проверяются точные метки симуляции и IMU, ускорение покоя и совпадение полезных нагрузок IMU между тремя запусками на одном хосте. RTF вычисляется из разницы полей `sim` и `real` первого и последнего сообщения `/clock`. GNU `time` отдельно измеряет весь запуск вместе с инициализацией и остановкой.
