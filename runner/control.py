"""
control.py — простой «пульт управления» насосом.

Пока runner.py крутится в соседнем терминале, этот скрипт пишет
exchange/params.json (режим насоса), а runner каждые 0,5 с его подхватывает.

Команды (набор команды и Enter):
   n 2900        частота вращения, об/мин (1800–2900)
   t 0.7         открытие задвижки theta (0.2–1.0)
   w 0.1         износ колеса (0–0.25), включается через condition=wear
   c 0.8         кавитация (0–1), включается через condition=cavitation
   cond norm     состояние: norm | wear | cavitation
   show          показать текущий params.json
   save          сохранить current.json (для повторного использования)
   q / exit      выход

Запуск:  py control.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXCHANGE = ROOT / "exchange"
EXCHANGE.mkdir(exist_ok=True)
PARAMS = EXCHANGE / "params.json"

DEFAULT = {"n": 2900, "theta": 1.0, "condition": "norm", "wear": 0.0, "cav": 0.0}
LIMITS = {"n": (1800, 2900), "theta": (0.2, 1.0), "wear": (0.0, 0.25), "cav": (0.0, 1.0)}
CONDITIONS = ("norm", "wear", "cavitation")


def load():
    try:
        with open(PARAMS, encoding="utf-8") as f:
            data = json.load(f)
        data = {**DEFAULT, **data}
    except (FileNotFoundError, json.JSONDecodeError):
        data = dict(DEFAULT)
    return data


def save(data):
    with open(PARAMS, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=None)


def set_param(data, key, value):
    if key not in LIMITS:
        print(f"Нет такого параметра: {key}")
        return
    lo, hi = LIMITS[key]
    try:
        v = float(value)
    except ValueError:
        print(f"Нужно число для {key}")
        return
    data[key] = min(max(v, lo), hi)
    save(data)
    print(f"{key} -> {data[key]}  (допустимо {lo}..{hi})")


def main():
    data = load()
    print("Пульт запущен. Файл:", PARAMS)
    print("Команды: n <об/мин> | t <открытие> | w <износ> | c <кавитация> | "
          "cond <norm/wear/cavitation> | show | exit")
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("выход")
            return
        if not line:
            continue
        cmd, *rest = line.split()

        if cmd in ("q", "quit", "exit"):
            print("выход")
            return
        elif cmd == "show":
            print(json.dumps(data, ensure_ascii=False))
        elif cmd == "cond" and rest:
            if rest[0] in CONDITIONS:
                data["condition"] = rest[0]
                save(data)
                print("condition ->", data["condition"])
            else:
                print("condition может быть:", " | ".join(CONDITIONS))
        elif cmd in ("n", "t", "w", "c", "theta") and rest:
            key = "theta" if cmd == "t" else cmd
            set_param(data, key, rest[0])
        else:
            print("Не понял команду.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("остановлено")