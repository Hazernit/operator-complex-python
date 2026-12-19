"""Short Russian descriptions of public project changes. No external text service."""
import re

from weekly_report import clean


def short(title, limit):
    text = clean(title)
    if len(text) <= limit:
        return text
    head = text[:limit].rsplit(" ", 1)[0].rstrip(",.:/—- ")
    return (head or text[:limit - 1])[:limit - 1] + "…"


def subject(title):
    title = re.sub(r"^(?:\[[^\]]+\]\s*)+|^[a-z]+(?:\([^)]+\))?!?:\s*", "", title)
    return re.sub(r"\s*\((?:refs )?#\d+\)$", "", title).strip(" .")


# Project terminology for long task headers. Always retain the live issue number.
TASKS = [
    ("quality gate", "Приёмка этапов на Windows, macOS и Linux"),
    ("воспроизводимые beta", "Бета-сборки и обновления через GitHub Releases"),
    ("перенести desktop ui", "Перенос интерфейса с сохранением совместимости"),
    ("сравнить technical", "Сравнение интерфейсов версий 0.3 и 0.4"),
    ("hypothesis", "Проверка API под нагрузкой и тесты Hypothesis"),
    ("gazebo mvp", "Проверка учебной модели в Gazebo"),
    ("изучить gazebo", "Изучение Gazebo Sim и запуск учебного примера"),
    ("gazebo sim — учебное", "Подготовка учебной среды и моделей Gazebo"),
    ("учебный ros 2", "Учебные примеры ROS 2, colcon и CMake"),
    ("презентации, выступления", "Подготовка презентации и выступления"),
    ("fastapi: rest api", "Регистрация платформ и команды через REST API"),
    ("аудит тестов", "Аудит тестов и проверка данных после миграции"),
    ("api учебных записей", "API учебных записей и проверка тестовых данных"),
]


def task_text(issue, shared):
    title = subject(issue["title"])
    code = re.search(r"\[([A-Z]+-?[A-Z]*\d+)\]", issue["title"])
    prefix = ("Общая " if shared else "") + f"#{int(issue['number'])} "
    title = re.sub(r"\s+в PR #\d+$", "", title)
    title = next((phrase for key, phrase in TASKS if title.lower().startswith(key)), title)
    if code and len(prefix + code[1] + " " + title) <= 63:
        prefix += code[1] + " "
    if len(prefix + title) > 63:
        title = re.split(r" — |: |, |\s+с сохранением ", title)[0]
    return short(prefix + title, 63)


# Each match must describe the actual title, even when it came from an English commit.
# Select one representative per subject before filling the three result columns.
PHRASES = [
    (r"недельн.*отч[её]т.*галере", "docs", "Настроил{a} недельный отчёт и согласование скриншотов в README"),
    (r"правил.*распределения задач", "team", "Обновил{a} правила распределения задач в команде"),
    (r"страниц.*презентац", "materials", "Собрал{a} ссылки на презентации и материалы проекта на одной странице"),
    (r"source launcher.*qt diagnostics", "linux", "Подготовил{a} запуск проекта в Linux с диагностикой Qt"),
    (r"verify panel.*narrow qt", "ui", "Проверил{a} вёрстку панели в узком окне Qt"),
    (r"unify controls.*keyboard access", "ui", "Доработал{a} навигацию с клавиатуры"),
    (r"optimi[sz]e.*recordings panel", "web", "Оптимизировал{a} работу панели записей"),
    (r"add training reports.*settings", "web", "Добавил{a} учебные отчёты и настройки панели"),
    (r"add playwright coverage.*ci", "qa", "Добавил{a} проверки в Playwright и отчёты о тестировании в CI"),
    (r"resync after.*missed update", "dashboard", "Проверил{a} восстановление данных после пропущенного обновления"),
    (r"start desktop.*ui readiness", "launcher", "Настроил{a} запуск Desktop из Launcher с ожиданием готовности окна"),
    (r"prototype recording history", "history", "Подготовил{a} прототип истории записей в Qt WebEngine"),
    (r"enable dragging.*title bar", "launcher", "Добавил{a} перетаскивание окна за заголовок"),
    (r"migrate qt design", "ui", "Обновил{a} оформление Qt с сохранением прежних импортов"),
    (r"compare technical.*new interface", "qa", "Сравнил{a} интерфейсы версий 0.3 и 0.4"),
    (r"offline training recordings panel", "web", "Добавил{a} автономный просмотр учебных записей"),
    (r"список участников.*readme", "team", "Добавил{a} в README список участников проекта"),
]
VERBS = {
    "добавить": "Добавил", "обновить": "Обновил", "проверить": "Проверил",
    "подготовить": "Подготовил", "настроить": "Настроил", "исправить": "Исправил",
    "реализовать": "Реализовал", "доработать": "Доработал", "выделить": "Выделил",
    "уточнить": "Уточнил", "описать": "Описал", "согласовать": "Согласовал",
}
TOPICS = {
    "web": "веб-панели", "ui": "интерфейсу", "desktop": "приложению Desktop",
    "backend": "серверной части", "launcher": "окну запуска", "docs": "документации",
    "test": "тестированию", "ci": "автоматическим проверкам", "dashboard": "панели Dashboard",
    "contracts": "контрактам данных", "qa": "контролю качества", "frontend": "интерфейсу",
}


def topic_of(row):
    title = subject(row.title)
    for pattern, topic, phrase in PHRASES:
        if re.search(pattern, title, re.I):
            return topic, phrase
    return "", ""


LABELS = {
    "ui": "интерфейс Qt", "web": "панель записей", "qa": "проверка интерфейса",
    "team": "команда проекта", "linux": "запуск в Linux", "docs": "отчёт и галерея",
    "launcher": "окно запуска", "materials": "презентации", "history": "история записей",
    "dashboard": "панель Dashboard",
}


def link_text(row):
    topic, _ = topic_of(row)
    title = LABELS.get(topic, subject(row.title))
    if len(title) > 36:
        title = "открыть изменения"
    return f"{row.label} — {title}"


def result(row, female, pending):
    title = subject(row.title)
    suffix = "а" if female else ""
    if pending:
        action = "Подготовил" + suffix + " черновик" if row.detail == "Черновик" else "Открыл" + suffix
        return row.label, short(f"{action} {row.label} «{short(title, 68)}».", 110)
    topic, phrase = topic_of(row)
    if topic:
        return topic, phrase.format(a=suffix) + "."
    word, _, rest = title.partition(" ")
    if word.lower() in VERBS and rest and len(rest) <= 91:
        return word.lower(), f"{VERBS[word.lower()]}{suffix} {rest}."
    for scope, topic in TOPICS.items():
        if re.search(rf"\b{scope}\b", row.title, re.I):
            return scope, f"Подготовил{suffix} изменения по {topic} ({row.label})."
    return row.label, f"Подготовил{suffix} изменение «{short(title or row.label, 78)}»."
