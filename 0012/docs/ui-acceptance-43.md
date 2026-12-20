# Матрица проверки веб-панели · #43 · этап 1.0

Проверена сборка на базе `bf8f453` из [PR #82](https://github.com/Hazernit/operator-complex-python/pull/82) с исправлением узкого окна Qt. Этап 1.0 — этап плана. Версии пакетов: веб-панель 0.1.0, desktop 0.4.0, Launcher 0.1.0.

## Размеры окна

| Размер | Браузер Chromium | Qt WebEngine | Скриншот |
| --- | --- | --- | --- |
| 320×568 | Прошёл | Прошёл | [История](../frontend/web/screenshots/acceptance/history-320x568.png) |
| 390×844 | Прошёл | Прошёл | [Настройки](../frontend/web/screenshots/acceptance/settings-390x844.png) |
| 1280×720 | Прошёл | Прошёл | [Отчёт](../frontend/web/screenshots/acceptance/report-1280x720.png) · [Qt](../frontend/web/screenshots/acceptance/qt-report-1280x720.png) |
| 1920×1080 | Прошёл | Прошёл | [Обзор](../frontend/web/screenshots/acceptance/overview-1920x1080.png) |

В браузере на каждом размере проверены фильтр истории, смена метрики, выбор записи, скачивание JSON с проверкой содержимого, фокус в настройках и их сохранение после перезагрузки. В Qt на каждом размере проверены помещающиеся в окно страница и таблица, фильтр, смена метрики, клавиатурный переход в поле выбора записи и отображение отчёта. Экспорт и настройки в отдельном Qt-прототипе недоступны по постановке #42.

В окне Qt 320×568 системная вертикальная полоса оставляет 305 px содержимому. До исправления страница занимала 320 px и прокручивалась горизонтально. После снятия фиксированного минимума ширина страницы в Qt составляет 305 px, видимая ширина таблицы и её содержимого совпадают (275 px). Сценарий 320×568 добавлен в штатный Qt smoke.

## Функциональность и доступность

| Проверка | Результат |
| --- | --- |
| Локальная загрузка без внешних запросов, ошибка загрузки и повтор, неверная схема, пустой каталог | Прошла в Chromium |
| Пагинация, пустой фильтр, восстановление после переключения фильтра | Прошла в Chromium |
| Ошибка подготовки экспорта, недоступное хранилище, отмена настроек | Прошла в Chromium |
| Ссылка «К содержимому», фокус разделов и пагинации, возврат из настроек через Escape | Прошла в Chromium |
| Контраст выбранных элементов и режим принудительных цветов | Прошла в Chromium |
| Русский язык документа, имена навигации, отчёта, полей и диалога | Прошла в дереве доступности Chromium. В Edge дополнительно подтверждены имя ссылки «Отчёты», кнопок «Настройки» и «Скачать JSON» и поля «Учебная запись» через Windows UI Automation |
| Фактическое озвучивание Windows Narrator | Не подтверждено. После запуска Narrator средство компьютерного управления дважды вернуло `failed to activate captured window` для локального окна Edge |

## Повтор проверки

Среда замера: Windows 11 x64, Node 24.24.0, Playwright 1.66.0, Chromium 160.0.8195.19, Edge 159.0.4402.55, Python 3.12.3, PySide6 6.12.1. Встроенный Qt WebEngine 6.140.0 использует Chromium 140.0.7339.264.

```bash
cd frontend/web
npm ci
npx playwright install chromium
npm test
npm run test:e2e
cd ../..
python scripts/release_preflight.py
python -m unittest discover -s tests -v
python main.py --smoke-test
python -m unittest discover -s frontend/desktop/tests -v
python frontend/desktop/recordings_webengine.py --smoke-test
```

Команда `npm run test:e2e` собирает production-версию. Для последней команды требуется окружение с PySide6 WebEngine, описанное в [документации frontend](../frontend/desktop/README.md).

Результат локального прогона: 17 Vitest, 24 Playwright, 242 теста Python, 2 теста Qt WebEngine, production-сборка, release preflight и обе smoke-проверки прошли. Для финальной приёмки нужны фактическое озвучивание, согласование оформления из #82 и подтверждение QA. Рабочие зависимости: [#18](https://github.com/Hazernit/operator-complex-python/pull/75), [#41](https://github.com/Hazernit/operator-complex-python/pull/77), [#42](https://github.com/Hazernit/operator-complex-python/pull/79), [0.8](https://github.com/Hazernit/operator-complex-python/pull/81), [0.9](https://github.com/Hazernit/operator-complex-python/pull/82).
