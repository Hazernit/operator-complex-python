"""Restricted Qt WebEngine host for the local recordings panel."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

from PySide6.QtCore import QByteArray, QEvent, QFile, QIODevice, QTimer, QUrl
from PySide6.QtWebEngineCore import (
    QWebEngineDownloadRequest,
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
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

SCHEME = "operator-recordings"
HOST = "panel"
ENTRY = "/index.html"
PANEL_URL = f"{SCHEME}://{HOST}{ENTRY}"
REPORT_NAME = re.compile(r"report-[a-z0-9-]{1,60}\.json\Z")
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


def workspace_scheme_ready() -> bool:
    return bool(QWebEngineUrlScheme.schemeByName(QByteArray(SCHEME.encode("ascii"))).name())


def workspace_url(section: str) -> QUrl:
    if section not in ("recordings", "overview", "reports", "about"):
        raise ValueError(f"Unknown recordings section: {section}")
    url = QUrl(PANEL_URL)
    url.setFragment(f"desktop/{section}")
    return url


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


def save_workspace_report(download: QWebEngineDownloadRequest, view: QWebEngineView) -> None:
    filename = download.suggestedFileName()
    if (download.page() is not view.page()
            or download.url().scheme() != "blob"
            or not download.url().toString().startswith(f"blob:{SCHEME}://{HOST}/")
            or download.mimeType() != "application/json"
            or not REPORT_NAME.fullmatch(filename)):
        download.cancel()
        return
    target, _ = QFileDialog.getSaveFileName(view, "Сохранить отчёт", filename, "JSON (*.json)")
    if not target:
        download.cancel()
        return
    path = Path(target)
    download.setDownloadDirectory(str(path.parent))
    download.setDownloadFileName(path.name)
    download.accept()


def create_view(dist: Path, app: QApplication, *, parent: QWidget | None = None) -> QWebEngineView:
    profile = QWebEngineProfile(app)
    assets = PanelAssets(dist, profile)
    interceptor = LocalOnlyRequests(profile)
    profile.installUrlSchemeHandler(QByteArray(SCHEME.encode("ascii")), assets)
    profile.setUrlRequestInterceptor(interceptor)

    view = QWebEngineView(parent)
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
    if parent is None:
        profile.downloadRequested.connect(lambda download: download.cancel())
        view.setWindowTitle("Учебные записи · Operator Complex · Qt WebEngine")
        view.resize(1280, 900)
        view.load(QUrl(PANEL_URL))
    else:
        profile.downloadRequested.connect(lambda download: save_workspace_report(download, view))
    return view


def run_smoke(app: QApplication, view: QWebEngineView, screenshot: Path | None) -> None:
    page = view.page()
    original_size = view.size()
    view.resize(320, 568)
    timeout = QTimer(view)
    timeout.setSingleShot(True)
    step = 0

    def finish(ok: bool, message: str) -> None:
        timeout.stop()
        if screenshot is not None:
            screenshot.parent.mkdir(parents=True, exist_ok=True)
            if not view.grab().save(str(screenshot)):
                message += " Could not save the WebEngine screenshot."
                ok = False
        print(message, flush=True)
        view.close()
        app.exit(0 if ok else 1)

    def visit(section: str) -> str:
        return f"""document.querySelector('.navigation a[href="#{section}"]').click()"""

    history = "visible('.table-scroll')"
    rows = "document.querySelectorAll('tbody tr').length"
    overview = "visible('.chart-list')"
    steps = (
        ("overview", f"{overview} && innerWidth === 320 && document.querySelector('.stats').innerText.includes('115')",
         visit("recordings")),
        ("history layout", f"{history} && {rows} === 2", """
            const root = document.documentElement;
            const table = document.querySelector('.table-scroll');
            if (root.scrollWidth !== root.clientWidth || table.scrollWidth !== table.clientWidth) {
                return `page ${root.scrollWidth}/${root.clientWidth}px, table ${table.scrollWidth}/${table.clientWidth}px`;
            }
            document.querySelector('[aria-label="Следующая страница"]').click();
        """),
        ("history page two", f"{history} && {rows} === 1", visit("overview")),
        ("chart", overview, """
            [...document.querySelectorAll('button')].find(item => item.textContent === 'Кадры').click()
        """),
        ("chart metric", f"{overview} && document.querySelector('main').innerText.includes('Кадры в записях')",
         visit("reports")),
        ("embedded report", """visible('.report select') && visible('.audit .audit-open')
            && !document.querySelector('.export-button,.settings-button')""",
         visit("recordings")),
        ("restored history", f"{history} && {rows} === 1", "location.href = 'https://example.invalid/blocked'"),
    )

    def verify() -> None:
        if view.url().toString() != f"{PANEL_URL}#recordings":
            finish(False, "An external navigation escaped the local page.")
            return
        finish(True, "Qt WebEngine smoke passed: 320px layout, local JSON, sections, restored pagination, "
                     "chart metric, report preview and blocked external URL.")

    def advance(result: object) -> None:
        nonlocal step
        if not timeout.isActive():
            return
        if isinstance(result, str):
            finish(False, f"Horizontal overflow at a 320px WebEngine window: {result}.")
            return
        if result is True:
            if step == 1:
                view.resize(original_size)
            step += 1
        if step == len(steps):
            QTimer.singleShot(400, verify)
        else:
            QTimer.singleShot(60, poll_page)

    def poll_page() -> None:
        if timeout.isActive():
            _, ready, action = steps[step]
            page.runJavaScript(f"""(() => {{
                const visible = (selector) => Boolean(document.querySelector(selector)?.getClientRects().length);
                if (!({ready})) return false;
                {action}
                return true;
            }})()""", advance)

    timeout.timeout.connect(lambda: finish(False, f"Timed out checking {steps[min(step, len(steps) - 1)][0]}."))
    timeout.start(15000)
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
