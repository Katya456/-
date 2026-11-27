# Pump_AI — симулятор насоса «цифровая тень»

Игровой симулятор центробежного насоса: связка **Unity-клиента** и **Python-раннера**.

## Структура

```
pump_ai_repo/
├── unity/     # Unity-проект (клиент: принимает нажатия, показывает результат)
└── runner/    # Python-раннер (генерирует поломки, ведёт счёт, считает физику)
```

## Как это работает

- **Unity** только отправляет нажатия кнопок в `exchange/control.json` и читает результат из `exchange/state.json`.
- **Python (`runner/runner.py`)** сам генерирует неисправности, проверяет нажатия игрока, ведёт счёт и жизни, пишет показания датчиков.

Поломки и их лечение:
| Неисправность | Кнопка |
|---|---|
| Кавитация | START |
| Износ колеса | Тумблер (Toggle) |
| Сбит режим | OFF |

## Запуск (Python)

```bash
cd runner
py runner.py
```

Раннер пишет/читает файлы в `runner/exchange/`.

## Запуск (Unity)

Открой `unity/` как проект в Unity Hub, сцена `Assets/Scenes/SampleScene.unity`.
Перед сборкой скопируй папку `runner/` рядом с exe как `pump_ai/`.

## Требования

- Python 3.x (запуск через `py`)
- NumPy / scikit-learn (см. `runner/requirements.txt`)
- Unity (версия проекта — см. `unity/ProjectSettings/ProjectVersion.txt`)