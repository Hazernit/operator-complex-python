# Целевая архитектура: гибридная, компонентная, многоязычная

Согласованное направление от 07.12.2026. Диаграмма показывает план, а не уже функционирующие сервисы. Вся робототехническая часть на текущих этапах — учебная виртуальная среда. 

```mermaid
flowchart TD
    U["Пользователь"] --> I["Setup.exe / Inno Setup"]
    I --> L["Launcher / C# .NET Avalonia"]
    L --> F
    subgraph F["Frontend: одно desktop-приложение"]
        Q["PySide6 / существующий интерфейс"]
        W["React + TypeScript / информационные панели"]
        Q --- E["Qt WebEngine / кандидат"]
        E --- W
    end
    subgraph B["Backend: модульный монолит"]
        P["FastAPI / Python"]
        D["Слой учебных записей и отчётов"]
        P --- D
    end
    F -->|"REST / WebSocket"| B
    B --- DB[("PostgreSQL / позднее")]
    C["Версионируемые спецификации / OpenAPI JSON Schema"] -.-> F
    C -.-> B
    C -.-> G["Go / вспомогательные отчёты, перспективно"]
    R["Существующий локальный учебный режим"] -.-> Q
    subgraph S["Изолированная учебная среда"]
        M["Демонстрационные mock-источники"]
        V["ROS 2 / Gazebo / учебные примеры"]
    end
    S -.->|"Демонстрационные и записанные данные"| B
    subgraph INF["Отдельный учебный профиль DevOps"]
        DC["Docker / Compose"] --> K["kind / minikube"]
        K --> H["Helm / наблюдаемость"]
    end
    INF -.->|"Вспомогательные приложения"| G
    QA["CI/CD / тесты / peer review"] -.-> F
    QA -.-> B
    QA -.-> L
```

Контракты — спецификации, не сетевой сервис. Launcher, установщик и инфраструктурный профиль — отдельные границы. Не подразумевается, что Kubernetes запускает desktop или что пользователь должен установить кластер. Локальный учебный режим сохраняется без обязательного backend, БД или ROS 2. Реальное оборудование не входит в эту дорожную карту.

## Планируемые каталоги

```text
frontend/
  desktop/      # будущий перенос UI
  web/          # информационные React-панели
backend/        # Python / FastAPI
contracts/      # общие спецификации
adapters/       # существующие учебные источники, будущие границы
simulation/     # изолированные учебные примеры
launcher/       # C# / Avalonia
installer/      # Windows, затем macOS/Linux
infrastructure/ # Docker, Compose, учебный Kubernetes
tests/
scripts/
docs/
operator_stub/  # совместимый runtime 0.4 до миграции
```

Подкаталоги, не существующие в Git, являются целевыми. README в новом каталоге — документация границы, не реализация. См. [стек](TECH_STACK.md) и [ADR-001](ADR-001-component-architecture.md).
