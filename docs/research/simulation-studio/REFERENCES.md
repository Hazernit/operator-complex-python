# Указатель источников и доказательств

Дата сверки — 20 декабря 2026 года. Для изменяемых страниц приведены пути к версии или ветке, когда они доступны. Источники с пометкой latest могут измениться. Фактические версии стенда перечислены в [протоколе](BENCHMARK_RESULTS.md). Наличие функции в документации не засчитывается как успешный запуск.

## Проект и требования

- [Состояние main](https://github.com/Hazernit/operator-complex-python/tree/e2ec6f046ed4832b02e89a9dd049a040bdf7dec2) и [интеграционный снимок](https://github.com/Hazernit/operator-complex-python/tree/860eec395b9305b2a1a648e650086529804fe6c8). Зафиксированы до публикации этого исследования. [Аудит и привязка к Issues](REPOSITORY_AUDIT.md).
- [ADR-001](../../ADR-001-component-architecture.md), [стек](../../TECH_STACK.md), [готовность](../../COMPONENT_READINESS.md), [целевая архитектура](../../SYSTEM_ARCHITECTURE.md), [два профиля](../../runtime-v1.md), [приёмка интерфейса](../../KHOKHLOMA_VISUAL_ACCEPTANCE.md), [дорожная карта](../../TEAM_ROADMAP.md).
- Московский Политех, «Описание проектов проектной деятельности», проект 4, с. 29–33. Прочитана предоставленная локальная текстовая копия. Публичный ориентир — [материалы о границах виртуальных испытаний](https://github.com/Hazernit/operator-complex-python/pull/166). Локальные отчёты этапов 1 и 2 от 20.12, разделы 01, 04, 07, 09, 15 и протоколы Simulation и Nav2. Оценки предыдущих этапов не пересчитывались.
- [Первоначальный опыт ROS 2 и Gazebo](../ros2-jazzy-gazebo-harmonic-tb3.md), [нативное отображение Waffle](../gazebo-display-baseline-2026-12-19.md), [первый сценарий #104](../../../simulation/README.md), [схема Dashboard v2](../../dashboard-v2.md).

## Образовательные системы и платформы

- Филипп Баталин, [«8 Работа с симуляционной средой Gazebo»](https://www.youtube.com/watch?v=EuQ8hsNYEmY). [Эпизоды, выборочные кадры, Clover на ROS 1, Clover2 и Advanced CloverSim](CLOVER_COMPARISON.md) со ссылками на конкретные ревизии кода.
- [График поддержки Gazebo](https://gazebosim.org/docs/latest/releases/), [сочетания ROS и Gazebo](https://gazebosim.org/docs/latest/ros_installation/), [ROS 2 Jazzy](https://www.ros.org/reps/rep-2000.html), [ROS 2 Lyrical](https://docs.ros.org/en/lyrical/Releases/Release-Lyrical-Luth.html).
- [Сравнение с первоисточниками по каждой технологии](SIMULATORS_COMPARISON.md) охватывает Webots, Isaac Sim, CoppeliaSim, MuJoCo, Drake, форматы и лицензии. В том же разделе указаны официальные источники по графике и ОС. [Документация MuJoCo по вычислениям](https://mujoco.readthedocs.io/en/stable/computation/index.html) и [описание MJCF](https://mujoco.readthedocs.io/en/stable/XMLreference.html).
- [SDFormat](https://sdformat.org/spec), [конвертация URDF](https://sdformat.org/tutorials?tut=sdformat_urdf_extensions), [Gazebo Logging](https://gazebosim.org/api/sim/8/log.html), [rosbag2 Jazzy](https://github.com/ros2/rosbag2/tree/jazzy), [плагин MCAP](https://github.com/ros2/rosbag2/tree/jazzy/rosbag2_storage_mcap), [спецификация MCAP](https://mcap.dev/spec). Проверенное поведение и реальный масштаб примера описаны в [разборе записей](RECORDING_AND_REPLAY.md).

## Научный корпус и повтор

[24 библиографические карточки S01–S24](SCIENTIFIC_REVIEW.md) содержат авторов, год, идентификатор или прямой адрес работы, метод, результат, пределы интерпретации и применение. S01 и S02 прочитаны по аннотациям. Числовые результаты авторов и наши расчёты приведены раздельно. Исходники испытаний — [стенд](experiments/bench/README.md), [конвертация](experiments/import-check/README.md), [плашка](experiments/sdf-plate/check_plate.py), [синтетические временные ряды](experiments/validation-example/README.md), [потеря источника](experiments/partial-source/README.md).

## Новые проверки B

[Официальные сведения по платформам и REP-2000](CROSS_PLATFORM_PROFILES.md) · [теги Webots и драйверы](WEBOTS_RESEARCH.md) · [NVIDIA, OpenUSD и оборудование](ISAAC_SIM_RESEARCH.md) · [срезы Clover2 и FTL](CLOVER2_RESEARCH.md) · [два формата контакта](VISUAL_QUALITY_RESEARCH.md). В каждой главе указаны первичные ссылки, наблюдения и предел вывода.
