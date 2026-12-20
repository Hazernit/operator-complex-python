# Протокол независимых экспериментов

20.12.2026 · Ubuntu 24.04.5 x86‑64, Intel Core i9‑9900K (8 ядер, 16 потоков), 62 ГиБ доступно системе. Gazebo Harmonic `gz-sim` 8.15.0, ROS 2 Jazzy, `rosbag2_storage_mcap` 0.26.11. Рабочий срез проекта [9efa8812b7ee](https://github.com/Hazernit/operator-complex-python/commit/9efa8812b7ee785949f5d73503c85d05acafe37f). Эксперименты Waffle и «Гавань» используют сохранённые данные. Опыты с физической моделью падающего образца и записью конвейера используют собственные синтетические данные.

## Waffle · проверка сохранённых данных

```bash
export PYTHONDONTWRITEBYTECODE=1
sample=docs/qa/gazebo-5-50/waffle.json
lab="$(mktemp -d)"
(cd docs/qa/gazebo-5-50 && sha256sum -c SHA256SUMS.txt)
sha256sum -c docs/qa/gazebo-5-50/sources-utf8.sha256
python3 -I -S simulation/gazebo/tb3_recording.py "$sample" --training-v1 "$lab/a.jsonl"
python3 -I -S simulation/gazebo/tb3_recording.py "$sample" --training-v1 "$lab/b.jsonl"
cmp "$lab/a.jsonl" "$lab/b.jsonl"
sha256sum "$sample" "$lab/a.jsonl"
python3 -m unittest discover -s tests/integration -p test_gazebo_tb3_recording.py -v
```

| Проверка | Получено |
|---|---|
| Контрольные суммы материалов QA | 6 из 6 совпали. В исторической описи исходников 8 из 9 совпали на текущем срезе. |
| SHA‑256 входного JSON | `8d031328fdefacf4cb6534f488f89c4809164b8cb297217b456c9264d0eec962` |
| Сырой журнал и времена | `odom` 36–180 мс, IMU 6–27 мс, `scan` 6–801 мс, колёса 72–216 мс. По 5 записей и строго возрастающие отметки внутри каждого канала. 1 800 конечных дальностей от 0,482 до 4,709 м. |
| Экспорт | Два побайтно одинаковых файла, каждый 10 строк / 299 889 байт. SHA‑256 `91896b09b600d35b382370a8dc8a7171977d93492f06716cdf13cfd6b64d8a12`. Все 10 строк отдельно прошли валидатор JSON Schema. Одометрия и LiDAR имеют разные метки. Отсутствующие показания представлены `null`. |
| Скорость | Максимум модуля планарной скорости около 3,19 × 10⁻¹³ м/с. Запись измерений соответствует практически неподвижной модели. Уставка отсутствует. |
| Регрессии | 10/10 тестов Waffle прошли. Проверены схема, независимые времена, пределы записи, отказ/повтор, запрет перезаписи, ошибки входа и перенаправление текста с legacy-кодировкой. |

**Расхождение описи.** `sources-utf8.sha256` хранит хеш `tb3_recording.py` из протокола двух повторов после исправления кодировки. Текущий хеш `11fbaff822ba5faa1ef845b10401bf635f542af160fc19a15e4e5ddc4f7c16b3`, в описи `2bb692bf840671f54a458dc9a69ae7a46de60d30e668dd56a84657e2992ba895`. Единственное расхождение объясняет изменение в #199. Предложение для #194 — пометить опись историческим SHA прогона и при чистом повторе создать новую версионированную опись с новым журналом. Смысл проверки — привязка свидетельства к использованному коду. [QA Waffle](../../../qa/gazebo-5-50/README.md) · [PR #199](https://github.com/Hazernit/operator-complex-python/pull/199) · [#194](https://github.com/Hazernit/operator-complex-python/issues/194#gazebo-mvp-05-closeout)

## «Гавань» · пересчёт архивных пар

В [сыром архиве](../experiments/bench/results/harbor.jsonl) найдено 10 ID запуска по два канала, всего 20 строк, все с кодом выхода 0. Для каждого показателя рассчитана медиана по каналу и медиана десяти парных разностей. Дополнительный Gazebo-прогон не выполнялся. Метод сотен процентов CPU уточняется в [протоколе измерений](../experiments/bench/README.md). Пик суммы RSS может повторно учитывать общие страницы.

| Метрика | Gazebo Transport | ROS 2 | Парная прибавка ROS 2 |
|---|---:|---:|---:|
| Время до первых данных | 2,513 с | 2,791 с | 0,283 с |
| Пик суммы RSS | 199,60 МиБ | 299,68 МиБ | 100,06 МиБ |
| CPU дерева | 26,80% | 33,34% | 6,57 п. п. |
| Максимальный разрыв по меткам среди прогонов | 0,20 с | 0,20 с | 0,00 с |

```bash
python3 - <<'PY'
import json
from pathlib import Path
from statistics import median

path = Path("docs/research/simulation-studio/experiments/bench/results/harbor.jsonl")
rows = [json.loads(line) for line in path.read_text().splitlines()]
pairs = {(row["run"], row["channel"]): row for row in rows}
runs = sorted({row["run"] for row in rows})
assert len(rows) == len(pairs) == 20 and len(runs) == 10
assert all(row["exit"] == 0 for row in rows)
for field in ("first_s", "peak_sum_rss_mib", "cpu_pct"):
    direct = [pairs[run, "gazebo"][field] for run in runs]
    bridge = [pairs[run, "ros2"][field] for run in runs]
    print(field, median(direct), median(bridge),
          median(right - left for left, right in zip(direct, bridge)))
PY
```

## Гражданская сцена Gazebo · падающий образец

[Сцена SDF](experiments/physics_lab.sdf) содержит сферу, пол, физику и виртуальный IMU 10 Гц. Три серверных повтора прошли в новом сетевом пространстве Linux только с loopback. Установка на другом оборудовании, работа ROS-моста, датчики с рендером и GUI в этом опыте не проверялись. Первый запуск в обычной песочнице остановился на открытии локальных сокетов. Через разрешённый изолированный запуск сервер выполнил 5 000 итераций по 1 мс с seed 42, без внешних ресурсов. [Проверяющий скрипт](experiments/inspect_gazebo_lesson.py) читает SQLite-лог в режиме read-only. [Машиночитаемые результаты](experiments/result-gazebo.json) · [Команды запуска](experiments/REPRODUCE.md)

| Прогон | Часы / IMU | RTF | Полное время | CPU одного логического ядра | Пик RSS |
|---|---|---:|---:|---:|---:|
| 1 | 5 000 / 51 | 0,9966 | 7,16 с | 40% | 130,9 МиБ |
| 2 | 5 000 / 51 | 0,9978 | 7,16 с | 40% | 131,0 МиБ |
| 3 | 5 000 / 51 | 0,9996 | 7,16 с | 53% | 131,3 МиБ |

В конце каждого прогона моделируемое время 5,000 с и показание оси Z покоя 9,81 м/с². Полезные нагрузки всех 51 сообщения IMU совпали между повторами. Журналы по 438 272 байта содержат настенные часы и могут отличаться. RTF рассчитывается по окну часов внутри записи. Полное время сервера включает старт и выход. Графический конвейер выключен. Показатели пригодны для сравнения этой сцены на одном хосте. [Gazebo Harmonic](https://gazebosim.org/docs/harmonic/)

## Синтетический конвейер · автономный MCAP

[Тест](experiments/recorded_lesson.py) записывает две временные последовательности в MCAP через `rosbag2_py` и читает их как файл. Данные и значения задержки заданы сценаристом. ROS-узлы и мост для опыта не нужны.

```bash
source /opt/ros/jazzy/setup.bash
lab="$(mktemp -d)"
/usr/bin/time -v python3 experiments/recorded_lesson.py "$lab/a" > "$lab/a.json"
/usr/bin/time -v python3 experiments/recorded_lesson.py "$lab/b" > "$lab/b.json"
cmp "$lab/a.json" "$lab/b.json"
```

Команды запускаются из папки этого протокола. В каждом повторе получены 600 опорных и 595 наблюдаемых значений, 5 пропусков, самый длинный интервал между наблюдениями 600 мс. Средняя абсолютная ошибка 0,004033613 м/с по 595 точным парам. Первое наблюдение нуля через 300 мс после его появления в опорном ряду. Это проверка вычисления на синтетических данных. Два отчёта совпали побайтно. Каждый MCAP-файл 73 528 байт, полный запуск 0,18–0,19 с, CPU около одного логического ядра, пиковый RSS 48,5 МиБ. Графика не запускалась. [Ожидаемый JSON](experiments/result-mcap.json) · [Пример API MCAP](https://mcap.dev/docs/python/ros2_example)

```mermaid
flowchart TD
    I["Закреплённый файл · SHA и тип источника"] --> C["Проверка формата и времён"]
    C --> O["Исходные измерения, явные пропуски"]
    O --> P["Пары только по общей метке"]
    O --> G["Отдельный подсчёт пропусков и интервалов"]
    P --> D["Учебная сводка с объёмом выборки"]
    G --> D
    I --> U["Сверка SHA после разбора"]
```

## Сопутствующие проверки репозитория

- `python3 scripts/release_preflight.py` — PASS на Ubuntu x86‑64 для контракта поставки. Просмотренные версии Desktop 0.4.0, Launcher 0.1.0.
- `python3 -m pytest -p no:cacheprovider -q tests/test_recorded_playback.py` — 13 PASS. `QT_QPA_PLATFORM=offscreen python3 -m unittest tests.test_fleet_replay -v` — 10 PASS с уже установленным PySide6. Это функциональный Qt smoke для офлайн Replay.
- В наборе Backend для проверки расхождений записи прошли 13 проверок граничных значений и расхождений схемы. Два асинхронных API-теста остаются вне подтверждённого набора. Общий тест генератора документации в системном Python выполнил 7 проверок из 9, для двух недоступен `reportlab`.
- Отдельная приёмка поставщика Waffle на чистой машине другого участника, новые нативные сборки и стенды Windows/macOS остаются UNVERIFIED. Использовать #194/#107. Нативный CI проекта даёт отдельный статус на SHA PR.
