"""Receive read-only Dashboard snapshots and updates outside the Qt GUI thread."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from threading import Lock

from PySide6.QtCore import QThread, Signal

from .dashboard_v1 import DashboardV1Client, UpdateResult

LIMIT = 256 * 1024


class LiveSource(QThread):
    changed = Signal(object)
    failed = Signal(str)

    def __init__(self, port: int, parent=None):
        super().__init__(parent)
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Ожидается номер локального порта")
        self.endpoint = f"127.0.0.1:{port}"
        self._guard = Lock()
        self._task = None

    def stop(self):
        self.requestInterruption()
        with self._guard:
            if self._task is not None:
                self._task.get_loop().call_soon_threadsafe(self._task.cancel)

    def run(self):
        try:
            asyncio.run(self._watch())
        except asyncio.CancelledError:
            pass
        except ImportError:
            self.failed.emit("Нет сетевых модулей. Установите расширение dashboard для Desktop.")
        except Exception:
            self.failed.emit("Ошибка локального клиента. Проверьте версии сетевых модулей.")

    async def _watch(self):
        with self._guard:
            if self.isInterruptionRequested():
                return
            self._task = asyncio.current_task()
        try:
            await self._receive()
        finally:
            with self._guard:
                self._task = None

    async def _receive(self):
        import httpx
        from websockets.asyncio.client import connect
        from websockets.exceptions import WebSocketException

        class LocalConnection(connect):
            def process_redirect(self, exc):
                return exc  # Even a redirect from loopback must never select a different server.

        client = DashboardV1Client(source_label=f"Учебные данные · {self.endpoint} · только чтение")
        last = None

        def deliver():
            nonlocal last
            view = client.view(datetime.now(timezone.utc))
            if view != last:
                self.changed.emit(view)
                last = view

        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=2) as http:
            delay = 0.25
            while not self.isInterruptionRequested():
                client.begin_sync()
                deliver()
                try:
                    async with asyncio.timeout(3):
                        async with http.stream(
                            "GET", f"http://{self.endpoint}/api/v1/vehicles",
                            headers={"Accept-Encoding": "identity"},
                        ) as response:
                            response.raise_for_status()
                            raw = bytearray()
                            async for chunk in response.aiter_raw():
                                if len(raw) + len(chunk) > LIMIT:
                                    raise ValueError("Снимок слишком большой")
                                raw.extend(chunk)
                    if client.accept_snapshot(bytes(raw)):
                        url = f"ws://{self.endpoint}{client.cursor.subscription_path}"
                        async with LocalConnection(
                            url, proxy=None, open_timeout=2, close_timeout=0.4,
                            max_size=LIMIT, compression=None, ping_interval=4, ping_timeout=3,
                        ) as socket:
                            deliver()
                            while not self.isInterruptionRequested():
                                try:
                                    frame = await asyncio.wait_for(socket.recv(), timeout=0.2)
                                except TimeoutError:
                                    deliver()  # Mark a quiet source stale even without a new frame.
                                    continue
                                result = client.receive(frame)
                                if result in (UpdateResult.RESYNC, UpdateResult.ERROR):
                                    break
                                if result == UpdateResult.APPLIED:
                                    delay = 0.25
                                deliver()
                                await asyncio.sleep(0.02)  # Bound GUI work and allow cancellation.
                except (httpx.HTTPError, WebSocketException, OSError, ValueError, TimeoutError):
                    client.connection_lost("Связь потеряна. Повторное подключение…")
                deliver()
                await asyncio.sleep(delay)
                delay = min(delay * 2, 4)
