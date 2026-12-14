"""Standalone Qt WebEngine prototype for the local recordings panel (#41)."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

from PySide6.QtCore import QByteArray, QEvent, QFile, QIODevice, QTimer, QUrl
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInfo,
    QWebEngineUrlRequestInterceptor,
    QWebEngineUrlRequestJob,
    QWebEngineUrlScheme,
    QWebEngineUrlSchemeHandler,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

SCHEME = "operator-recordings"
HOST = "panel"
ENTRY = "/index.html"
PANEL_URL = f"{SCHEME}://{HOST}{ENTRY}"
ASSET = re.compile(r"/assets/[A-Za-z0-9._-]+\.(?:js|css|json)\Z")
CONTENT_TYPES = {
    ".html": QByteArray(b"text/html; charset=utf-8"),
    ".js": QByteArray(b"text/javascript; charset=utf-8"),
    ".css": QByteArray(b"text/css; charset=utf-8"),
    ".json": QByteArray(b"application/json"),
}
CSP = (
    b"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    b"connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-src 'none'"
)


def register_panel_scheme() -> None:
    name = QByteArray(SCHEME.encode("ascii"))
    if not QWebEngineUrlScheme.schemeByName(name).name():
        scheme = QWebEngineUrlScheme(name)
        scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
        scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.FetchApiAllowed)
        QWebEngineUrlScheme.registerScheme(scheme)


def local_path(url: QUrl) -> str | None:
    if (url.scheme() != SCHEME or url.host() != HOST or url.port() != -1
            or url.userInfo() or url.hasQuery()):
        return None
    path = url.path()
    return path if path == ENTRY or ASSET.fullmatch(path) else None


class PanelAssets(QWebEngineUrlSchemeHandler):
    def __init__(self, dist: Path, parent: QWebEngineProfile):
        super().__init__(parent)
        self.root = dist.resolve(strict=True)
        if not (self.root / ENTRY.lstrip("/")).is_file():
            raise ValueError(f"Vite build not found in {dist}. Run npm run build.")
        self.files = {ENTRY: self.root / ENTRY.lstrip("/")}
        assets = self.root / "assets"
        if assets.is_dir():
            for candidate in assets.iterdir():
                route = f"/assets/{candidate.name}"
                if ASSET.fullmatch(route) and candidate.is_file():
                    self.files[route] = candidate

    def requestStarted(self, job: QWebEngineUrlRequestJob) -> None:
        requested = self.files.get(local_path(job.requestUrl()) or "")
        if requested is None or bytes(job.requestMethod()) != b"GET":
            job.fail(QWebEngineUrlRequestJob.Error.RequestDenied)
            return
        try:
            path = requested.resolve(strict=True)
        except (OSError, RuntimeError):
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        if not path.is_relative_to(self.root):
            job.fail(QWebEngineUrlRequestJob.Error.RequestDenied)
            return

        device = QFile(str(path), job)
        if not device.open(QIODevice.OpenModeFlag.ReadOnly):
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        job.setAdditionalResponseHeaders({
            # Qt stores a list of values for each header, even for single-value headers.
            QByteArray(b"Content-Security-Policy"): [QByteArray(CSP)],
            QByteArray(b"X-Content-Type-Options"): [QByteArray(b"nosniff")],
        })
        job.reply(CONTENT_TYPES[requested.suffix], device)


class LocalOnlyRequests(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info: QWebEngineUrlRequestInfo) -> None:
        if local_path(info.requestUrl()) is None:
            info.block(True)


class PanelPage(QWebEnginePage):
    def acceptNavigationRequest(self, url: QUrl, navigation_type: QWebEnginePage.NavigationType,
                                is_main_frame: bool) -> bool:
        return is_main_frame and local_path(url) == ENTRY

    def createWindow(self, window_type: QWebEnginePage.WebWindowType) -> None:
        return None


def create_view(dist: Path, app: QApplication) -> QWebEngineView:
    profile = QWebEngineProfile(app)
    assets = PanelAssets(dist, profile)
    interceptor = LocalOnlyRequests(profile)
    profile.installUrlSchemeHandler(QByteArray(SCHEME.encode("ascii")), assets)
    profile.setUrlRequestInterceptor(interceptor)
    profile.downloadRequested.connect(lambda download: download.cancel())

    view = QWebEngineView()
    page = PanelPage(profile, view)
    settings = page.settings()
    for attribute in (
        QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,
        QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls,
        QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows,
        QWebEngineSettings.WebAttribute.HyperlinkAuditingEnabled,
    ):
        settings.setAttribute(attribute, False)
    view.setPage(page)
    view.destroyed.connect(profile.deleteLater)
    view.setWindowTitle("Учебные записи · Operator Complex · Qt WebEngine")
    view.resize(1280, 900)
    view.load(QUrl(PANEL_URL))
    return view


def run_smoke(app: QApplication, view: QWebEngineView, screenshot: Path | None) -> None:
    page = view.page()
    original_size = view.size()
    view.resize(320, 568)
    timeout = QTimer(view)
    timeout.setSingleShot(True)

    def finish(ok: bool, message: str) -> None:
        timeout.stop()
        print(message, flush=True)
        view.close()
        app.exit(0 if ok else 1)

    timeout.timeout.connect(lambda: finish(False, "Timed out waiting for the local React panel."))
    timeout.start(15000)

    def after_navigation(allowed: object) -> None:
        if allowed is not True:
            finish(False, "The external navigation check did not run.")
            return

        def verify() -> None:
            if view.url().toString() != PANEL_URL:
                finish(False, "An external navigation escaped the local page.")
                return
            if screenshot is not None:
                screenshot.parent.mkdir(parents=True, exist_ok=True)
                if not view.grab().save(str(screenshot)):
                    finish(False, "Could not save the WebEngine screenshot.")
                    return
            finish(True, "Qt WebEngine smoke passed: 320px layout, React, local JSON, pagination, chart and blocked external URL.")

        QTimer.singleShot(400, verify)

    def after_pagination(result: object) -> None:
        if result is not True:
            finish(False, "History pagination or the chart did not update.")
            return
        page.runJavaScript(
            "((button) => { button.click(); return true; })("
            "document.querySelector('[aria-label=\"Предыдущая страница\"]'))",
        )
        page.runJavaScript(
            "(() => { location.href = 'https://example.invalid/blocked'; return true; })()",
            after_navigation,
        )

    def after_load(result: object) -> None:
        if result == "waiting":
            QTimer.singleShot(80, poll_page)
            return
        if result != "ready":
            finish(False, "Horizontal overflow at a 320px WebEngine window.")
            return
        view.resize(original_size)
        page.runJavaScript(
            "document.querySelector('[aria-label=\"Следующая страница\"]').click();"
            "[...document.querySelectorAll('button')].find(item => item.textContent === 'Кадры').click();"
        )
        QTimer.singleShot(80, lambda: page.runJavaScript(
            "document.querySelectorAll('tbody tr').length === 1 && "
            "Boolean(document.body.textContent.includes('Кадры в записях'))",
            after_pagination,
        ))

    def poll_page() -> None:
        if timeout.isActive():
            page.runJavaScript(
                """(() => {
                    const table = document.querySelector('.table-scroll');
                    if (innerWidth !== 320 || !table || document.querySelectorAll('tbody tr').length !== 2
                        || !document.body.textContent.includes('115')) return 'waiting';
                    const root = document.documentElement;
                    return root.scrollWidth === root.clientWidth && table.scrollWidth === table.clientWidth
                        ? 'ready' : 'overflow';
                })()""",
                after_load,
            )

    poll_page()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    parser.add_argument("--dist", type=Path, default=root / "frontend" / "web" / "dist")
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--screenshot", type=Path, help="Save a screenshot during the smoke test")
    args = parser.parse_args()
    register_panel_scheme()
    app = QApplication([])
    if args.smoke_test:
        # Keep the loop alive until the smoke test exits with its explicit result.
        app.setQuitOnLastWindowClosed(False)
    try:
        view = create_view(args.dist, app)
    except (OSError, ValueError) as error:
        print(f"Could not open the local panel: {error}", file=sys.stderr)
        return 2
    view.show()
    if args.smoke_test:
        QTimer.singleShot(0, lambda: run_smoke(app, view, args.screenshot))
    result = app.exec()
    view.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
