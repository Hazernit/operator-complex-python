"""Validate gallery captures and prepare one visual review per GitHub gallery PR."""
import argparse
import json
import re
import struct
import subprocess

from readme_gallery import DEST, SOURCES

REPO = "Hazernit/operator-complex-python"
URL = f"https://github.com/{REPO}"
REVIEWER = "Daniil-Ver-S"
BOT = "github-actions[bot]"
# Dimensions refer to the original PNG. A full browser page may extend below the viewport.
SCREENS = {
    "overview-1440x900": ("Рабочее окно", 1440, 900,
        "Проверь, что обе боковые панели видны, заголовок и вкладки не перекрываются, подписи на карте читаются."),
    "launcher": ("Запуск приложения", 880, 730,
        "Сверь заголовок, счётчик проверок и их статусы. Кнопка «Отмена» и нижняя граница окна должны быть видны."),
    "sensors": ("Датчики", 1440, 900,
        "Проверь, что шкала воспроизведения, время и подписи под картой не накладываются друг на друга."),
    "telemetry": ("Телеметрия", 1440, 900,
        "Сверь заголовки таблицы, выравнивание чисел и единиц измерения. Длинные названия должны помещаться."),
    "web": ("Обзор записей", 1440, 900,
        "Это снимок всей страницы при окне 1440×900. Проверь график, подписи столбцов, таблицу и нижний край страницы."),
    "report": ("Отчёт по записи", 1280, 720,
        "Сверь выбранную запись с карточкой. Название файла, показатели и кнопка «Скачать JSON» должны читаться целиком."),
    "history": ("История в узком окне", 390, 844,
        "Проверь правый столбец «Кадры», фильтры и переключение страниц. Таблица не должна требовать горизонтальной прокрутки."),
    "settings": ("Настройки в узком окне", 390, 844,
        "Проверь границы диалога, фокус поля, крестик и обе нижние кнопки. Фон не должен мешать чтению."),
}


def dimensions(name, data):
    if len(data) < 33 or not data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"):
        raise ValueError(f"{name}: expected a PNG with an IHDR header")
    w, h = struct.unpack_from(">II", data, 16)
    _, width, height, _ = SCREENS[name]
    if w != width or (h < height if name == "web" else h != height):
        raise ValueError(f"{name}: {w}x{h}, expected {width}x{height}" + ("+" if name == "web" else ""))
    return w, h


def validate_captures():
    from PySide6.QtGui import QImage

    if SCREENS.keys() != SOURCES.keys():
        raise ValueError("Provide dimensions and review criteria for every gallery image")
    for name in SCREENS:
        data = (DEST / f"{name}.png").read_bytes()
        w, h = dimensions(name, data)
        image = QImage.fromData(data, "PNG")
        if image.isNull() or (image.width(), image.height()) != (w, h):
            raise ValueError(f"Cannot decode {name}.png")
        print(f"{name}: {w}x{h} px")


def snapshots(sha, *, previous=False):
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Expected a complete commit SHA")
    paths = [str(DEST)]
    if previous:
        paths.append("docs/screenshots")
    files = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", sha, "--", *paths],
                                    text=True).splitlines()
    result = {}
    for name in SCREENS:
        path = next((f"{p}/{name}.png" for p in paths if f"{p}/{name}.png" in files), None)
        if path:
            data = subprocess.check_output(["git", "show", f"{sha}:{path}"])
            result[name] = (f"https://raw.githubusercontent.com/{REPO}/{sha}/{path}", data)
    return result


def marker(number):
    return f"<!-- readme-gallery-review:pr-{number} -->"


def brief(number, base, head):
    old, new = snapshots(base, previous=True), snapshots(head)
    lines = [marker(number), f"@{REVIEWER}, проверь галерею перед публикацией README в PR #{number}. "
             "Посмотри, совпадают ли подписи с окнами и хорошо ли читается интерфейс в исходном размере.",
             f"[Открыть README]({URL}/blob/{head}/README.md) · "
             f"[Изменения PR]({URL}/pull/{number}/files) · "
             f"[Стандарт интерфейса]({URL}/blob/{head}/docs/FRONTEND_STANDARD.md)",
             f"Сравнение `{base[:7]}` → `{head[:7]}`. Размеры под превью указаны в пикселях. "
             "Нажми на размер и открой оригинал при масштабе 100%.",
             "## Что проверить"]
    details, unchanged = [], []
    for name, (title, _, _, task) in SCREENS.items():
        url, data = new[name]
        w, h = dimensions(name, data)
        prior = old.get(name)
        changed = not prior or prior[1] != data
        label = "новый снимок" if not prior else "снимок изменён" if changed else "без изменений"
        lines.append(f"- [ ] **{title}** · [{w}×{h}]({url}) · {label}. {task}")
        width = 180 if h > w else 350
        image = (f'<a href="{url}"><img width="{width}" src="{url}" alt="{title}"></a>'
                 f'<br>[{w}×{h} · PNG]({url})')
        if changed:
            if prior:
                before, original = prior
                ow, oh = struct.unpack_from(">II", original, 16)
                left = (f'<a href="{before}"><img width="{width}" src="{before}" alt="{title} — ранее"></a>'
                        f'<br>[{ow}×{oh} · PNG]({before})')
            else:
                left = "В прежнем README этого снимка не было."
            details.append(f"### {title}\n\n| Было | Предлагается |\n| :---: | :---: |\n| {left} | {image} |")
        else:
            unchanged.append(f"| {title} | {image} |")
    lines += ["## Как проверить и сдать",
              "1. Открой README на GitHub в светлой и тёмной темах. Раскрой оба блока галереи. "
              "Проверь подписи, ссылки на оригиналы и отсутствие растяжения. Сверь снимки с соответствующими окнами.",
              "2. Для новых и изменённых окон повтори проверку на доступной ОС. Для Desktop проверь 1280×800, 1440×900 "
              "и 1920×1080. Для веб-панели проверь 320×568, 390×844, 1280×720 и 1920×1080. "
              "Увеличь масштаб до 125% и проверь, что текст и элементы управления доступны. "
              "Для Launcher сравни исходник с окном запуска. Если снимок размыт или обрезан, пересними его без растягивания.",
              "3. Оставь в этой задаче результат по каждому проверенному окну. "
              "Для замечания приложи PNG, шаги воспроизведения, ожидаемый и фактический вид. "
              "Если среда недоступна, назови пропущенные проверки и причину.",
              "| Окно | ОС и версия приложения или браузера | Размер и масштаб | Итог | Замечание или ссылка на PNG |\n"
              "| --- | --- | --- | --- | --- |\n| … | … | … | Готово / Нужны правки / Не проверено | … |",
              "В конце укажи, можно ли публиковать галерею. Изменения кода и редизайн согласуем отдельно. "
              "Решение о слиянии принимает владелец проекта."]
    if details:
        lines += ["## Снимки для сравнения", *details]
    else:
        lines.append("Сами PNG не изменились. Сверь подписи и расположение снимков по ссылке на README.")
    if unchanged:
        lines += ["<details>\n<summary>Снимки без изменений</summary>",
                  "| Окно | Оригинал |\n| --- | :---: |\n" + "\n".join(unchanged), "</details>"]
    title = f"[UI] Проверить галерею README и разрешение скриншотов в PR #{number}"
    return {"title": title, "body": "\n\n".join(lines), "assignees": [REVIEWER]}


def api(path, payload=None):
    command = ["gh", "api", f"repos/{REPO}/{path}"]
    if payload is None:
        pages = json.loads(subprocess.check_output([*command, "--paginate", "--slurp"], timeout=90))
        return [item for page in pages for item in page]
    return json.loads(subprocess.check_output([*command, "--method", "POST", "--input", "-"],
                                            input=json.dumps(payload).encode(), timeout=45))


def gallery_pr(pr):
    return ((pr.get("user") or {}).get("login") == BOT and pr["base"]["ref"] == "main"
            and pr["head"]["repo"] and pr["head"]["repo"]["full_name"] == REPO
            and re.fullmatch(r"docs/readme-gallery-\d+-\d+", pr["head"]["ref"]))


def assign():
    # Also recover a PR whose creation succeeded before a previous assignment job failed.
    prs = [pr for pr in api("pulls?state=open&base=main&per_page=100") if gallery_pr(pr)]
    if not prs:
        return
    issues = api("issues?state=all&per_page=100")
    for pr in prs:
        number = pr["number"]
        issue = next((item for item in issues if "pull_request" not in item
                      and (item.get("user") or {}).get("login") in (BOT, "Hazernit")
                      and marker(number) in (item["body"] or "")), None)
        if issue is None:
            issue = api("issues", brief(number, pr["base"]["sha"], pr["head"]["sha"]))
        print(issue["html_url"])
        if issue["state"] == "open" and REVIEWER not in [user["login"] for user in issue["assignees"]]:
            raise RuntimeError(f"Check the assignee on {issue['html_url']} before proceeding")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--assign", action="store_true")
    action.add_argument("--preview", nargs=3, metavar=("PR", "BASE_SHA", "HEAD_SHA"))
    args = parser.parse_args()
    if args.check:
        validate_captures()
    elif args.preview:
        number, base, head = args.preview
        print(brief(int(number), base, head)["body"])
    else:
        assign()
