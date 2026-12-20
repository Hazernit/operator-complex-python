from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from uuid import UUID


def main(argv=None):
    parser=argparse.ArgumentParser(description='Python-заглушка единого операторского комплекса. Только локальные тестовые данные.')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--config',type=Path,help='JSON-профили демонстрационных источников')
    source.add_argument('--dashboard-fixture', action='store_true', help='Показать учебную телеметрию из локальных фикстур')
    parser.add_argument('--screenshot',type=Path,help='Сохранить снимок окна без дисплея и завершить работу')
    parser.add_argument('--smoke-test',action='store_true',help='Проверить интерфейс без дисплея и завершить работу')
    parser.add_argument('--smoke-recordings', action='store_true', help='Проверить встроенную панель записей без дисплея')
    parser.add_argument('--launcher-ready-file', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--launcher-launch-id', type=UUID, help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    if (args.launcher_ready_file is None) != (args.launcher_launch_id is None):
        parser.error('Для сигнала готовности Launcher нужны оба параметра протокола')
    if args.launcher_ready_file is not None:
        if not args.launcher_ready_file.is_absolute():
            parser.error('Путь к файлу готовности Launcher должен быть абсолютным')
        if args.smoke_test or args.smoke_recordings or args.screenshot or args.dashboard_fixture:
            parser.error('Сигнал готовности Launcher доступен только при обычном запуске Desktop')
    if args.smoke_recordings and (args.smoke_test or args.screenshot or args.dashboard_fixture):
        parser.error('Для проверки панели записей используйте только --smoke-recordings.')
    if args.screenshot or args.smoke_test or args.smoke_recordings:
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    try:
        import PySide6
        from PySide6.QtCore import QCoreApplication, QLockFile, QStandardPaths, Qt
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print('Не найден PySide6. Установите зависимости: python -m pip install -r requirements.txt',file=sys.stderr)
        return 1
    # Resolve wheel plugins directly. Some Qt builds misread a relocated prefix
    # when a project directory contains commas (as this workspace does).
    plugins = Path(PySide6.__file__).parent / 'Qt' / 'plugins'
    if plugins.is_dir():
        QCoreApplication.addLibraryPath(str(plugins))
    if not args.dashboard_fixture and QApplication.instance() is None:
        from .panels import prepare_webengine
        prepare_webengine()
    app=QApplication.instance() or QApplication([sys.argv[0]])
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setApplicationName('Operator Stub')
    app.setOrganizationName('Operator Complex')
    if args.dashboard_fixture:
        from .dashboard_fixture import run_fixture_dashboard
        return run_fixture_dashboard(app, smoke_test=args.smoke_test, screenshot=args.screenshot)
    if args.smoke_test or args.smoke_recordings or args.screenshot:
        return _run_window(args, app)

    directory = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    try:
        if not directory.is_absolute():
            raise OSError('путь локального профиля недоступен')
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(f'Не удалось подготовить локальный профиль Desktop: {error}', file=sys.stderr)
        return 1
    instance = QLockFile(str(directory / 'desktop.lock'))
    instance.setStaleLockTime(0)  # Keep a live lock valid for the entire Desktop session.
    if not instance.tryLock(0):
        if instance.error() == QLockFile.LockError.LockFailedError:
            print('Desktop уже открыт.', file=sys.stderr)
            return 4  # Launcher distinguishes this from other exits before ready.
        print('Не удалось заблокировать локальный профиль Desktop.', file=sys.stderr)
        return 1
    try:
        return _run_window(args, app)
    finally:
        instance.unlock()


def _run_window(args, app):
    from PySide6.QtCore import QEvent, QSettings, QTimer
    from .ui import OperatorWindow
    try:
        settings = None if args.smoke_test or args.smoke_recordings or args.screenshot else QSettings()
        window=OperatorWindow(args.config, workspace_settings=settings)
    except (OSError,ValueError,KeyError,TypeError) as error:
        print(f'Ошибка конфигурации: {error}',file=sys.stderr)
        return 2
    window.show()
    result=[0]
    if args.launcher_ready_file is not None:
        from operator_stub.launcher_ready import publish_ready

        simulation = os.environ.get("OPERATOR_LAUNCH_PROFILE") == "simulation"
        pending = True
        stop_request = args.launcher_ready_file.with_name("stop.request")
        monitor = QTimer(window, interval=200)

        def cancellation_requested():
            nonlocal pending
            try:
                if stop_request.stat().st_size > 64 or stop_request.read_text("ascii") != str(args.launcher_launch_id):
                    return False
            except (OSError, UnicodeError):
                return False
            pending = False
            monitor.stop()
            window.close()
            app.quit()
            return True

        def notify_launcher() -> None:
            nonlocal pending
            if not pending or cancellation_requested():
                return
            pending = False
            try:
                if not window.isVisible():
                    raise RuntimeError('Окно Desktop ещё не видимо')
                publish_ready(args.launcher_ready_file, args.launcher_launch_id)
            except (OSError, RuntimeError):
                print('Не удалось передать Launcher сигнал готовности Desktop.', file=sys.stderr)
                result[0] = 3
                window.close()
                app.quit()

        monitor.timeout.connect(cancellation_requested)
        monitor.start()
        if simulation:
            window._open_fleet()
            fleet = window._fleet_page

            def check_startup(ok, message):
                nonlocal pending
                if pending:
                    pending = False
                    result[0] = 5
                    window.close()
                    app.quit()

            fleet.session.first_frame.connect(notify_launcher)
            fleet.session.finished.connect(check_startup)
            QTimer.singleShot(0, lambda: None if cancellation_requested() else fleet.start())
        else:
            QTimer.singleShot(0, notify_launcher)
    if args.smoke_test or args.screenshot:
        def inspect():
            try:
                from operator_stub.models import Point
                from PySide6.QtCore import Qt
                from PySide6.QtTest import QTest
                window.timer.stop()
                source_id=window.selected_id
                state=window.state
                x,y=state.pose.x,state.pose.y
                window.service.set_route(source_id,[Point(min(90,x+12),y),Point(min(90,x+12),min(60,y+15)),Point(min(90,x+27),min(60,y+15))])
                window._refresh()
                window.control_tabs.setCurrentIndex(1)
                QTest.mouseClick(window.start_button,Qt.MouseButton.LeftButton)
                assert state.mission_status=='RUNNING'
                window.service.tick(0.2)
                QTest.mouseClick(window.pause_button,Qt.MouseButton.LeftButton)
                assert state.mission_status=='PAUSED'
                QTest.mouseClick(window.pause_button,Qt.MouseButton.LeftButton)
                assert state.mission_status=='RUNNING'
                QTest.mouseClick(window.connection_button,Qt.MouseButton.LeftButton)
                assert not state.connected and state.mission_status=='PAUSED'
                frozen=(state.pose.x,state.pose.y)
                window.service.tick(0.2)
                assert (state.pose.x,state.pose.y)==frozen
                QTest.mouseClick(window.connection_button,Qt.MouseButton.LeftButton)
                assert state.connected and state.mission_status!='RUNNING'
                QTest.mouseClick(window.pause_button,Qt.MouseButton.LeftButton)
                assert state.mission_status=='RUNNING'
                for _ in range(20):
                    window.service.tick(0.1)
                QTest.mouseClick(window.cancel_button,Qt.MouseButton.LeftButton)
                assert state.mission_status=='CANCELLED'
                window.control_tabs.setCurrentIndex(0)
                app.processEvents()
                previous_x=state.pose.x
                QTest.mousePress(window.direction_buttons[0],Qt.MouseButton.LeftButton)
                window.service.tick(0.1)
                assert state.pose.x!=previous_x
                QTest.mouseRelease(window.direction_buttons[0],Qt.MouseButton.LeftButton)
                assert state.desired_forward==0
                window.keyboard_checkbox.setChecked(True)
                QTest.keyPress(window.telemetry,Qt.Key.Key_W)
                assert state.desired_forward>0
                QTest.keyRelease(window.telemetry,Qt.Key.Key_W)
                assert state.desired_forward==0
                window.keyboard_checkbox.setChecked(False)
                window.control_tabs.setCurrentIndex(1)
                window.service.start_mission(source_id)
                for _ in range(20):
                    window.service.tick(0.1)
                window._refresh()
                app.processEvents()
                if args.screenshot:
                    args.screenshot.parent.mkdir(parents=True,exist_ok=True)
                    assert window.grab().save(str(args.screenshot))
                print('UI smoke test passed: route, pause/resume, disconnect/reconnect, held controls and focused-widget keyboard; no hardware access.')
            except Exception as error:
                import traceback
                traceback.print_exc()
                result[0]=1
            finally:
                window.close()
                app.quit()
        QTimer.singleShot(350,inspect)
    if args.smoke_recordings:
        from .panels import smoke_recordings
        QTimer.singleShot(0, lambda: smoke_recordings(window, result))
    app.exec()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    return result[0]


if __name__=='__main__':
    raise SystemExit(main())
