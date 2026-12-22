# Диагностика графики Gazebo Harmonic для #210

Запускайте из корня проекта в Ubuntu 24.04 с Python 3.12 и полным Gazebo Harmonic (Sim 8, DART, Ogre2, Qt Quick). Для диагностики нужны mesa-utils, xvfb, xauth и pciutils. Для NVIDIA дополнительно используется nvidia-smi. При установке через ROS Jazzy сначала выполните source /opt/ros/jazzy/setup.bash.

Каждый запуск создаёт новый каталог. Оставьте окно открытым до завершения проверки. По умолчанию наблюдение длится 15 секунд, время можно изменить через --seconds.

~~~bash
python3 scripts/gazebo_graphics.py results/desktop
xvfb-run -a python3 scripts/gazebo_graphics.py results/xvfb
xvfb-run -a python3 scripts/gazebo_graphics.py results/mesa --mesa
DISPLAY=:997 python3 scripts/gazebo_graphics.py results/no-display
python3 -m unittest discover -s tests -p test_gazebo_graphics.py
~~~

Для последнего сценария выберите незанятый номер дисплея. Параметр --mesa рассчитан на стандартный файл /usr/share/glvnd/egl_vendor.d/50_mesa.json и влияет только на дочерние процессы. Скрипт использует X11 через xcb, собственную секцию Gazebo Transport на loopback и отдельный профиль. Не запускайте от root. Перед публикацией проверьте журналы на локальные пути и сведения об оборудовании.

## Как читать report.json

- ogre.GL_RENDERER показывает рендерер из журнала запущенной сцены. egl_vendors перечисляет результаты eglinfo для доступных платформ. Эти данные сами по себе не устанавливают, какую библиотеку EGL загрузил процесс GUI.
- renderer_observed и код 0 означают, что получено имя рендерера, оба процесса оставались активны до остановки и не обнаружено отслеживаемых ошибок. Визуальная корректность кадра и готовность Desktop проверяются отдельно.
- При gui_exited или server_exited проверьте processes, errors и соответствующий лог. Значение before_stop = -11 означает SIGSEGV. Сверьте стек с исходным случаем. Исключите отсутствующие модули Qt, библиотеки и ресурсы Ogre.
- display_unavailable и gazebo_unavailable означают отказ до запуска сцены. При renderer_unknown проверьте ogre.log, при runtime_error проверьте плагины, при shutdown_error изучите коды завершения. Сбой диагностики даёт ненулевой код.
- Для проверки #210 на нативной Ubuntu сравните обычную сессию и Xvfb на одном драйвере, повторите с --mesa. В приложении отдельно проверьте возврат к Desktop после отказа, доступность демо и отсутствие оставшихся процессов занятия. Сохраните номер сборки, логи и результаты каждого повтора.
