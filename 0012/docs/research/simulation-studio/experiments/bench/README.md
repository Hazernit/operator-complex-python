# Повтор лабораторных проверок

Исходники относятся только к исследовательской папке. Нужен отдельный каталог на Ubuntu 24.04 x64 с Jazzy и Gazebo Sim 8.15.0. Проверены системные Python 3.12.3, psutil, Pillow, PyGObject, GdkX11, Gazebo Transport 13 и Msgs 10 с Python, ROS 2 Jazzy с ros_gz_bridge, nav_msgs, std_msgs, rosbag2_py, плагинами MCAP и SQLite3, util-linux, iproute2. Для графики использованы Ogre2, Xvfb, Openbox, xauth, xwininfo, NVIDIA EGL, Mesa и `nvidia-smi`. Скрипт камеры опрашивает NVIDIA даже для Xvfb. На другой машине явно адаптировать сбор метрик и метку драйвера. Не сопоставлять разные профили как одинаковые.

Требуются разрешённые пользовательские сетевые пространства Linux. `local.sh` работает только с loopback, создаёт временный HOME и сохраняет диагностические журналы в нём. Не запускать урок в общем графе ROS. При запрете изоляции остановить соответствующую проверку. Не использовать `python -O`. Скрипты ожидают новые выходные каталоги. Для повтора взять новый временный корень.

## Подготовка из корня репозитория

```bash
ref=860eec395b9305b2a1a648e650086529804fe6c8
base=e2ec6f046ed4832b02e89a9dd049a040bdf7dec2
git cat-file -e "$ref^{commit}" || git fetch origin "$ref"
lab=$(mktemp -d)
mkdir -p "$lab"/{scripts,src168,measure}
cp docs/research/simulation-studio/experiments/bench/*.{py,sh} "$lab/scripts/"
git archive "$ref" simulation/gazebo | tar -xf - -C "$lab/src168"
git show "$base:backend/simulation/pendulum.sdf" > "$lab/measure/pendulum.sdf"
cd "$lab/measure"
source /opt/ros/jazzy/setup.bash
/usr/bin/python3 -m venv --system-site-packages ../venv
../venv/bin/python -m pip install mujoco==4.2.0 mcap==1.7.0
```

При недоступности ветки в локальной истории взять [снимок #168](https://github.com/Hazernit/operator-complex-python/archive/860eec395b9305b2a1a648e650086529804fe6c8.zip). Для автономного комплекта исходники урока уже помещены в `lab/src168`, скрипты в `lab/scripts`, вход в `lab/measure/pendulum.sdf`. Скопировать эту структуру в рабочую папку. Для Python допустим эквивалентный изолированный установщик пакетов. Инструменты доставки и графики не добавляются в продукт.

## Данные и физика

```bash
unshare -Urn bash ../scripts/local.sh /usr/bin/python3 ../scripts/harbor.py ../src168/simulation/gazebo/fleet_lesson.py
unshare -Urn bash ../scripts/local.sh /usr/bin/python3 ../scripts/pendulum.py
../venv/bin/python ../scripts/reference.py --run
/usr/bin/python3 ../scripts/record.py
env -u PYTHONPATH ../venv/bin/python -I ../scripts/offline.py
unshare -Urn bash ../scripts/local.sh bash ../scripts/logplay.sh
unshare -Urn bash ../scripts/local.sh /usr/bin/python3 ../scripts/check_replay.py
```

Ожидаются 20 записей `harbor/results.jsonl`, 20 файлов `gz-*-*.json`, 20 расчётов MuJoCo, 40 строк `pendulum/compare.json`, 420 событий на хранилище. Времена, имена сеансов и хеши новых журналов изменятся. Коды завершения, число событий и допуски важнее совпадения байтов двух независимых запусков. В `samples.json` хранятся время приёма от старта в секундах и тройки «настенные секунды, секунды CPU, сумма RSS в МиБ». В данных маятника `odom` — время модели, X, Z, время приёма. `stats` — время модели, реальное время Gazebo, текущий RTF, итерации и время приёма. У MuJoCo сохраняются время модели и X. Поле `delivery_ratio` относится к окну получения событий, не к RTF.

## Графика на исследованном стенде

```bash
unset DISPLAY WAYLAND_DISPLAY LIBGL_ALWAYS_SOFTWARE
unshare -Urn bash ../scripts/local.sh env __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/10_nvidia.json /usr/bin/python3 ../scripts/camera.py ../src168/simulation/gazebo gpu
unshare -Urn bash ../scripts/local.sh bash ../scripts/x11.sh
unshare -Urn bash ../scripts/local.sh bash ../scripts/camera-series.sh
/usr/bin/python3 ../scripts/summary.py
```

В каждом каталоге камеры есть `data.json` с парами времён приёма и модели, а также `stats` с временем приёма, временем модели, временем стенда Gazebo и RTF. Первые 30 изображений исключены только из замера частоты и интервалов. Прочитать CameraFps с десяти снимков GUI по порядку и сопоставить с `time_s.json`. Принудительный вариант Mesa с аварией не нужен для обычного повтора. Во время исследования он выполнялся отдельно с `LIBGL_ALWAYS_SOFTWARE=1` и выбором `50_mesa.json` для EGL. Сбой не включён в десять успешных прогонов автоматически выбранного llvmpipe.

## Проверка без перезапуска

См. [сохранённые результаты](results/). В локальном комплекте из каталога `measurements` команда `python3 ../lab/scripts/summary.py` пересчитает графические показатели и интерполяцию Replay. `python3 ../lab/scripts/reference.py` пересчитывает сравнение по сохранённым сериям без новой симуляции. Выполнять на копии, скрипты записывают производные JSON. Файлы камер, бинарные контейнеры, логи и снимки публикуются в локальном архиве. В Git оставлены только методика, код и короткие числовые таблицы.
