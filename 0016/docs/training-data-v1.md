# Проект контракта локальных учебных данных v1

Предложение для Team Lead, Frontend и независимой проверки [#52](https://github.com/Hazernit/operator-complex-python/issues/52) в рамках [#1](https://github.com/Hazernit/operator-complex-python/issues/1). Формат предназначен для просмотра состояния, журнала и учебного маршрута, а также воспроизведения записанных измерений. Его версия независима от версии Desktop, экспорта сеанса и Dashboard API. Адаптеры работают с [Dashboard v1](dashboard-v1.md). В обоих направлениях допустимы только `fixture` и `recording` и непустой после удаления пробельных символов идентификатор в UTF-8. Версия учебной телеметрии должна быть целым числом 1. Источник `simulation` относится к отдельному [Dashboard v2](../contracts/dashboard/v2/).

## Инвентаризация текущих форматов

| Слой | Формат и особенности | Использование в предложении |
| --- | --- | --- |
| Домен Desktop | [Модели](../operator_stub/models.py) `PlatformInfo`, `Point`, `Pose`, `State`, `TelemetryField`, `Event` и [конфигурация](../config/demo_platforms.json). Состояние объединяет показания, данные для UI, фигуру маршрута и служебные поля симуляции. `Pose` может быть начальным значением, `Event` использует `datetime` и текст. Учебные команды представлены локальными вызовами [сервиса](../operator_stub/service.py). | Выделены снимок наблюдения, состояние для отображения, событие и снимок миссии. Домен продолжает хранить собственные поля и статусы. |
| Источник и клиент Dashboard | [DashboardReading](../operator_stub/dashboard_data.py), [DashboardV1Client](../operator_stub/dashboard_v1.py) и [сценарий](../operator_stub/dashboard_fixture.py). UI вычисляет свежесть и состояние соединения отдельно. | Проекция полной записи vehicle. Порядок приёма остаётся свойством `stream_id` и `sequence`. |
| REST, WS и OpenAPI | `GET /api/v1/vehicles`, `WS /api/v1/telemetry/live?stream_id=…&after=…`, `vehicle_update`, `resync_required` в [Backend](../backend/README.md). DTO в [Pydantic](../backend/vehicles/models.py), HTTP-ошибки 422/500/503 имеют вид `{"detail":"…"}`. | API использует согласованные [JSON Schema Dashboard](../contracts/dashboard/v1/) и свой OpenAPI. Учебные адаптеры работают с локальными документами. |
| TXT/CSV датчиков | [Формат](sensor-format.md), [parser](../operator_stub/sensor_data.py), [player](../operator_stub/playback.py) и [примеры](../examples/). `time_s` отсчитывается от локального нуля, кадр содержит позу, LiDAR/сонар и положение датчика. TXT `inf` означает отсутствие отражения. | Проецируются кадры загрузчика с отсчётом в секундах. Кадры берутся в моменты приобретения данных загрузчиком. |
| Сеанс Desktop JSON | [Экспорт](../operator_stub/service.py) `schema_version: 1`, границы поля, `platforms`, `events`. [Desktop](../operator_stub/ui.py) добавляет `view` с выбранной платформой и локальными записями. Время событий сериализуется с `+00:00`, абсолютного времени снимка и ID событий/миссий нет. | Проекция состояния, миссии, телеметрии и событий. `view.recordings` даёт отдельное записанное наблюдение, исходный путь файла остаётся в старом артефакте. |
| Маршрут Desktop JSON | [Импорт и экспорт](../operator_stub/ui.py) `operator-stub-route`, `version: 1`, `coordinate_system: demo-local`, `points` из пар `x/y`, необязательная подсказка `platform_id`. Допускается максимум 500 точек для сцены Desktop. | Импорт в описание учебной миссии с неизвестными статусом и прогрессом. Повторы и порядок точек сохраняются. |
| Fixtures и каталог Web | [Примеры Dashboard](../contracts/dashboard/v1/examples/) и [сценарий интеграции](../tests/integration/fixtures/dashboard_lesson.json) покрывают пустой снимок, обновление, пропуск, повторный ID и resync. [Каталог Web](../frontend/web/src/data/demo-recordings.json) хранит метаданные `id/title/file/sensors/durationSeconds/frameCount`. | Сетевые fixtures продолжают проходить прежние тесты. Метаданные каталога описывают файл, а кадры проверяются через загрузчик локальной записи. |

## Формат документов

[JSON Schema Draft 2020-12](../contracts/training-v1.schema.json) содержит четыре определения в `$defs` и выбирает их по `type`. Общие `schema_version: 1`, `dataset_id` и `source` обязательны. Источник `fixture` означает синтетические данные, `recording` — сохранённый локальный набор, TXT/CSV, файл маршрута или записанный кадр. В одном экспорте могут быть данные обоих источников с явным происхождением.

| `type` | Содержимое и правила |
| --- | --- |
| `telemetry` | `platform_id`, отображаемый `label`, `observed_at` (UTC), `elapsed_s` (секунды от нуля записи), позиция `x_m/y_m` в метрах, `heading_deg` в градусах `[0, 360)`, скорость `speed_mps` в м/с ≥ 0, `battery_pct` и `link_pct` независимо в `[0, 100]`. Все измерения nullable. |
| `state` | `platform_id`, nullable `observed_at`, `connected`, `collision`, отображаемый `mode`, nullable `telemetry_age_s` в секундах ≥ 0. `connected` описывает состояние источника платформы. `mode` — подпись, пригодная для отображения на языке источника. Возраст относится к измерению в момент снимка состояния. |
| `event` | `event_id`, nullable `platform_id` (системное событие) и `mission_id` (связь неизвестна), `occurred_at` (UTC), `level` из `INFO`, `WARNING`, `ERROR`, `CRITICAL` и отображаемый `message`. Одинаковое время двух событий допустимо. |
| `mission` | `mission_id`, nullable `platform_id` и `observed_at`, до 500 `waypoints` в порядке записи. `status` принимает `IDLE`, `RUNNING`, `PAUSED`, `COMPLETED`, `CANCELLED`. `waypoint_index` — индекс следующей точки с нуля, равный длине массива после завершения. У плана без снимка хода оба поля равны `null`. Пустой маршрут допустим. |

- UTC передаётся как `YYYY-MM-DDTHH:mm:ss[.fraction]Z`, годы 0001–9999, секунды 00–59. Включайте проверку `format: date-time`, иначе неверная календарная дата может пройти. При наличии явной точки `time_s = 0` адаптер прибавляет смещение в UTC с точностью Python `datetime` до микросекунды. Без неё `observed_at` остаётся `null`. Время импорта и файловые timestamps для этой цели не используются.
- `telemetry` и `mission` содержат `coordinate_system: "demo-local"` и `scene_id`. Сцена плоская, +X вправо, +Y вверх, курс против часовой стрелки от +X. Начало задаёт набор, географической привязки нет. Совпадающие координаты сравнимы только в одной сцене. Проекция Dashboard требует, чтобы сцена Dashboard уже имела эту ориентацию.
- `ranges` равно `null` при отсутствии канала измерений, `[]` при известном пустом списке в кадре. `angle_deg` отсчитывается против часовой стрелки от +X датчика. Смещения `x_offset_m/y_offset_m` в метрах заданы в системе корпуса, +X вперёд и +Y влево, `yaw_offset_deg` отсчитывается против часовой стрелки. `fov_deg` — полная ширина сектора, 0 для LiDAR и `(0, 180]` для сонара. `max_range_m` положителен, `range_m: null` означает отсутствие отражения у конкретного луча. Измеренное значение от 0 до `max_range_m` сохраняется как число.
- Обязательное nullable-поле передаётся явно. `null` очищает значение, `0` и `false` являются данными. Для локального сеанса без первого замера поза по умолчанию не проецируется. При обрыве связи последняя поза может оставаться, а `speed_mps` принимает `null`. Проценты берутся из полей с явной семантикой и единицей `%`.
- Идентификаторы задаются источником, чувствительны к регистру и содержат хотя бы один символ помимо пробела, TAB, CR и LF. `dataset_id` идентифицирует набор и не зависит от пути файла. `platform_id` стабилен внутри набора при переименовании платформы. `event_id` и `mission_id` уникальны каждый на своей роли в пределах набора. Привязка события к миссии требует идентификатора от источника. Для неизменяемого экспорта без исходных ID адаптер использует `event:<индекс>` и `<platform_id>:mission` в пределах предоставленного `dataset_id`. У другого экспорта свой `dataset_id`.

## Совместимость и ошибки

1. Декодируйте UTF-8 JSON, отклоняйте дубли ключей и числа вне конечного диапазона представления. Не преобразовывайте строки и логические значения в числа. Выбирайте схему по `schema_version` и `type`, включайте `format`. Генераторы пишут целые значения версии и индекса обычными целыми токенами. JSON Schema проверяет целочисленность значения, поэтому `1.0` структурно допустимо.
2. После схемы проверьте контекст набора. `range_m <= max_range_m`, `waypoint_index <= waypoints.length`, работающая или приостановленная миссия имеет следующую точку, завершённая имеет индекс, равный длине. Ссылки на известные платформы и миссии, стабильность ID и порядок по записи требуют данных всего набора. Сообщения Dashboard применяются по курсору, не по UTC или времени записи.
3. При ошибке отклоните документ целиком. В локальной диагностике полезны тип, источник, путь проблемного поля и причина. HTTP по-прежнему использует `detail`, а потеря курсора Dashboard — `resync_required`. Не включайте локальный путь `source_file` в документы при передаче между потребителями.
4. Внутри v1 получатели игнорируют неизвестные ключи. Добавлять можно только необязательные поля, безопасные при игнорировании. Смена единиц, значения `null`, обязательных полей, источников, enum, координатной системы или семантики требует отдельного согласования и параллельной версии со своим `$id`, fixtures и миграционным тестом. Согласованные Dashboard/API, старые записи и экспорты читаются своими схемами и адаптерами.

[Адаптеры](../contracts/training_v1_adapters.py) работают с уже декодированными данными и проверенными источниками в checkout. `from_dashboard_vehicle` и `to_dashboard_vehicle` сохраняют поля действующей записи. Конверты снимка, обновления и resync остаются на транспортной границе. `from_sensor_recording` использует кадры штатного TXT/CSV загрузчика. `from_route_v1` и `from_session_v1` проецируют legacy JSON, сохраняя исходные документы. Для сцены записанного `view` используется `<dataset_id>:recording:<platform_id>`. Проекция сохраняет наблюдения и структуру миссии для просмотра. Исходные поля UI, произвольные сенсоры Desktop и настройки сессии остаются в старых данных. Для входящих файлов используйте штатный парсер и проверяйте результат проекции по схеме и контексту.

## Приёмка документов и связей набора

[Автономный валидатор](../contracts/training_v1_validation.py) применяется только при проверке контракта. У Desktop и сервера нет новой обязательной зависимости. В окружении тестов Backend выполните

```bash
python -m pip install -r tests/requirements-contracts.txt
python -m pytest -q tests/backend/contract_checks.py tests/dashboard_schema_test.py tests/test_training_contract.py
```

`read_document(raw)` принимает один UTF-8 документ, проверяет повторные ключи на всех уровнях, конечные числа, допустимость Unicode, календарные даты, схему, соотношение дальностей и прогресс миссии. Для проверки генераторов он требует целые токены версии и индекса. Расширения v1 сохраняются. При ошибке документ не возвращается.

`read_dataset(records, complete=True)` принимает последовательность строк или байтов одного неизменяемого экспорта. Ссылки могут вести вперёд. Каждая платформа должна встречаться в состоянии или телеметрии, каждая упомянутая миссия должна иметь один снимок. Повторные ID событий, чужая платформа у события миссии и обратный ход `elapsed_s` внутри одной записи отклоняются. Отдельные сцены, платформы и источники имеют собственный отсчёт. Для фрагмента с внешними ссылками оставьте `complete=False`. Для новой выгрузки запускайте проверку отдельно. Обновления Dashboard по-прежнему проверяются его клиентом по курсору.

Для приёма готового JSONL можно запустить `python -m contracts.training_v1_validation export.jsonl`. Команда выводит SHA‑256 и результат проверки структуры и связей. Семантическую сверку и подтверждения владельцев описывает [инструкция #116](qa/independent-export-intake-116.md).

[Сквозной пример #52](../tests/integration/fixtures/dashboard_lesson.json) содержит три платформы в снимке и четыре полные замены. Тест `test_integrated_lesson_round_trips_without_reordering_or_filling_nulls` возвращает все семь записей в Dashboard v1, включая нули и явные пропуски, затем сверяет номера обновлений с клиентом. В проверку также входят [примеры схемы](../contracts/training-v1.fixtures.json), TXT и самодостаточный экспорт Desktop. Это материал для независимой проверки #52. Суждение о принятии формата остаётся за указанными ниже участниками.

`VehicleTelemetry`, `Mission` и `MissionEvent` соответствуют документам `telemetry`, `mission` и `event` для чтения. `state` хранит снимок состояния. Исполняемый `VehicleCommand` отсутствует в согласованном Dashboard v1. Действия плеера [#8](../contracts/recorded-playback.md) изменяют только локальный курсор. Документ с типом `command` отклоняется. Решение о дальнейшей границе и версии команд остаётся в #1.

## Офлайн-проверка из TypeScript, C# и Go

Каждый пример проверяет один и тот же [набор fixtures](../contracts/training-v1.fixtures.json). Скопируйте оба JSON-файла в рабочую папку. Все `$ref` внутренние, `$id` не загружается по сети. После установки библиотек проверка не обращается к Python, API и сети. Примеры ниже проверяют результат JSON Schema. Контекстные проверки для набора описаны выше.

### TypeScript

Node.js 24, `npm install ajv@8.17.1 ajv-formats@3.0.1`. Сохраните как `check.mts` и запустите `node check.mts`.

```typescript
import { readFileSync } from "node:fs";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

type Fixture = { name: string; valid: boolean; document: unknown };
const validate = addFormats(new Ajv2020()).compile(
  JSON.parse(readFileSync("training-v1.schema.json", "utf8")),
);
const fixtures: Fixture[] = JSON.parse(readFileSync("training-v1.fixtures.json", "utf8"));
for (const fixture of fixtures) {
  if (validate(fixture.document) !== fixture.valid) {
    throw new Error(`${fixture.name}: ${JSON.stringify(validate.errors)}`);
  }
}
console.log(`Checked ${fixtures.length} fixtures`);
```

### C#

.NET 10, `dotnet new console` и `dotnet add package JsonSchema.Net --version 9.7.3`. Сохраните как `Program.cs` и запустите `dotnet run`.

```csharp
using System.Text.Json;
using Json.Schema;

var schema = JsonSchema.FromText(File.ReadAllText("training-v1.schema.json"));
var options = new EvaluationOptions { RequireFormatValidation = true };
using var fixtures = JsonDocument.Parse(File.ReadAllText("training-v1.fixtures.json"));
foreach (var fixture in fixtures.RootElement.EnumerateArray())
{
    var result = schema.Evaluate(fixture.GetProperty("document"), options);
    if (result.IsValid != fixture.GetProperty("valid").GetBoolean())
        throw new InvalidDataException(fixture.GetProperty("name").GetString());
}
Console.WriteLine($"Checked {fixtures.RootElement.GetArrayLength()} fixtures");
```

### Go

Go 1.25, `go mod init training-schema-check` и `go get github.com/santhosh-tekuri/jsonschema/v6@v6.0.2`. Сохраните как `main.go` и запустите `go run .`.

```go
package main

import (
    "encoding/json"
    "fmt"
    "log"
    "os"

    "github.com/santhosh-tekuri/jsonschema/v6"
)

func main() {
    schemaFile, err := os.Open("training-v1.schema.json")
    if err != nil {
        log.Fatal(err)
    }
    defer schemaFile.Close()
    document, err := jsonschema.UnmarshalJSON(schemaFile)
    if err != nil {
        log.Fatal(err)
    }
    compiler := jsonschema.NewCompiler()
    compiler.AssertFormat()
    if err := compiler.AddResource("training-v1.schema.json", document); err != nil {
        log.Fatal(err)
    }
    schema, err := compiler.Compile("training-v1.schema.json")
    if err != nil {
        log.Fatal(err)
    }

    fixtureFile, err := os.Open("training-v1.fixtures.json")
    if err != nil {
        log.Fatal(err)
    }
    defer fixtureFile.Close()
    var fixtures []struct {
        Name     string
        Valid    bool
        Document any
    }
    decoder := json.NewDecoder(fixtureFile)
    decoder.UseNumber()
    if err := decoder.Decode(&fixtures); err != nil {
        log.Fatal(err)
    }
    for _, fixture := range fixtures {
        err := schema.Validate(fixture.Document)
        if (err == nil) != fixture.Valid {
            log.Fatalf("%s: %v", fixture.Name, err)
        }
    }
    fmt.Printf("Checked %d fixtures\n", len(fixtures))
}
```

Документация валидаторов [Ajv Draft 2020-12](https://ajv.js.org/json-schema.html#draft-2020-12-breaking), [JsonSchema.Net](https://docs.json-everything.net/schema/basics/) и [jsonschema Go](https://pkg.go.dev/github.com/santhosh-tekuri/jsonschema/v6).

## Предмет согласования

- Team Lead и Frontend утверждают форму четырёх документов, поля состояния, ориентацию сцены, происхождение и правила `null`.
- Team Lead и QA согласуют явный UTC-якорь при воспроизведении, область стабильности ID и проверки на уровне набора, включая общие fixtures для #52.
- Подключение формата к публичной границе требует отдельного решения команды с версией и планом совместимости потребителей.
