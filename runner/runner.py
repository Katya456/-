"""
runner.py — расчётная программа цифровой тени насоса + игровой диспетчер.

Каждые 0,5 с:
  1) читает exchange/control.json — команды нажатий, которые послала Unity
     (start, press:button);
  2) сам управляет игрой: запускает насос, случайно генерирует поломки,
     проверяет нажатия игрока, ведёт счёт и жизни;
  3) считает физику насоса (показания датчиков) по текущему режиму;
  4) распознаёт состояние ИИ и определяет статус;
  5) записывает exchange/state.json (читает Unity) и game-поля туда же.

Unity только: шлёт нажатия и отображает результат. ОШИБКИ генерирует Python.

Остановка: кнопка Stop в PyCharm или Ctrl+C.
"""
import json
import os
import time
import random
from collections import deque
from pathlib import Path

from My_pump import operating_point          # позже: from pump_model import operating_point
from predict import update_status

# ---------------------------- Настройки ----------------------------
# Папка обмена лежит рядом с этим файлом, откуда бы программу ни запустили.
EXCHANGE = Path(__file__).parent / "exchange"
EXCHANGE.mkdir(exist_ok=True)

PERIOD = 0.5                                  # секунды между обновлениями

DEFAULT = {"n": 2900, "theta": 1.0, "condition": "norm", "wear": 0.0, "cav": 0.0}
STATUS_CODE = {"green": 0, "yellow": 1, "red": 2}
CONDITIONS = ("norm", "wear", "cavitation")

# Допустимые диапазоны параметров (из документа об обмене данными)
LIMITS = {"n": (1800, 2900), "theta": (0.2, 1.0), "wear": (0.0, 0.25), "cav": (0.0, 1.0)}

# ------------------- Игровые настройки (генерирует Python) -------------------
GAME = {
    "min_fault_delay": 5.0,   # сек до первой поломки после запуска
    "max_fault_delay": 15.0,  # сек максимум
    "win_target": 5,          # сколько поломок устранить для победы
    "lives": 3,               # жизней
}
# Тип поломки -> какая кнопка её лечит
FAULT_FIX = {
    "cavitation": "Start_Btn_Cap",
    "wear":       "Toggle_Lever",
    "theta":      "Off_Btn",
}
FAULT_HINT = {
    "cavitation": "КАВИТАЦИЯ (нажми START)",
    "wear":       "ИЗНОС КОЛЕСА (переведи ТУМБЛЕР)",
    "theta":      "СБИТ РЕЖИМ (нажми OFF)",
}
FAULT_KEYS = ["cavitation", "wear", "theta"]


# ------------------------- Работа с файлами ------------------------
def read_params(previous):
    """Читает params.json. Если файла нет или он повреждён, возвращает прежние параметры."""
    try:
        with open(EXCHANGE / "params.json", encoding="utf-8") as f:
            raw = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return previous
    return sanitize(raw, previous)


def sanitize(raw, previous):
    """Проверяет значения: недостающие поля берёт из прежних, числа ограничивает диапазонами."""
    if not isinstance(raw, dict):
        return previous
    params = dict(previous)
    for key, (lo, hi) in LIMITS.items():
        try:
            value = float(raw.get(key, previous[key]))
        except (TypeError, ValueError):
            continue                          # мусор вместо числа: оставляем прежнее
        params[key] = min(max(value, lo), hi)
    if raw.get("condition") in CONDITIONS:
        params["condition"] = raw["condition"]
    return params


def read_control():
    """Читает команды нажатий от Unity из exchange/control.json.

    Ожидаемый формат: {"cmd": "start"} или {"cmd": "press", "button": "..."}.
    Возвращает кортеж (cmd, button) или (None, None), если команды нет.
    Файл после чтения очищается, чтобы команда не сработала дважды.
    """
    path = EXCHANGE / "control.json"
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        # очистим команду
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({}, f)
        except OSError:
            pass
        if isinstance(raw, dict):
            cmd = str(raw.get("cmd", ""))
            button = str(raw.get("button", ""))
            return (cmd, button)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    return (None, None)


def write_state(state):
    """Пишет state.json атомарно. Если файл занят (его читает Unity, Windows
    блокирует), не падаем, а просто пробуем снова в следующем тике."""
    tmp = EXCHANGE / "state.tmp"
    target = EXCHANGE / "state.json"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False)
        try:
            os.replace(tmp, target)
        except PermissionError:
            # файл занят — пишем напрямую через поток с шарингом, если возможно
            try:
                _write_shared(target, state)
            except Exception:
                pass  # пропускаем этот тик, повторим в следующем
        except OSError:
            pass
    except OSError:
        pass


def _write_shared(path, state):
    """Запись в файл, не требующая монопольной блокировки (не перезаписывает атомарно)."""
    import io
    data = json.dumps(state, ensure_ascii=False)
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(data)


# ---------------------------- Главный цикл -------------------------
def main():
    history = deque(maxlen=3)                 # память для правила «три замера подряд»

    # Текущий рабочий режим насоса (его считает физика каждый тик)
    params = dict(DEFAULT)

    # ---- Игровое состояние (полностью на стороне Python) ----
    running = False          # насос запущен?
    game_over = False
    win = False
    score = 0
    lives = GAME["lives"]
    fault_key = ""           # текущая поломка: "", cavitation / wear / theta
    fault_level = 0.5        # глубина поломки
    hint = "Нажми START, чтобы запустить насос."
    run_time = 0.0           # накопленное время работы без поломки
    next_fault_at = -1.0     # когда появится поломка

    def schedule_fault():
        return run_time + random.uniform(GAME["min_fault_delay"], GAME["max_fault_delay"])

    def spawn_fault():
        nonlocal fault_key, fault_level, hint, next_fault_at
        fault_key = random.choice(FAULT_KEYS)
        fault_level = 0.5
        hint = f"Обнаружена неисправность: {FAULT_HINT[fault_key]}. Исправь!"
        next_fault_at = -1.0  # ждём действие игрока
        return fault_key

    def apply_fault(key):
        """Ставит параметры насоса под текущую поломку."""
        p = dict(params)
        if key == "cavitation":
            p["condition"], p["wear"], p["cav"] = "cavitation", 0.0, fault_level
        elif key == "wear":
            p["condition"], p["wear"], p["cav"] = "wear", fault_level * 0.4, 0.0
        elif key == "theta":
            p["condition"], p["wear"], p["cav"] = "norm", 0.0, 0.0
            p["theta"] = 0.35                          # прикрыта задвижка
        return p

    print("runner (игровой режим) запущен, папка обмена:", EXCHANGE)

    while True:
        # ---- 0) Команды от Unity ----
        cmd, button = read_control()

        if cmd == "reset":
            # ПОЛНЫЙ СБРОС игры (новая игра): сбрасываем счёт/жизни/поломки
            running, game_over, win = False, False, False
            score, lives = 0, GAME["lives"]
            fault_key = ""
            run_time = 0.0
            params = dict(DEFAULT)
            next_fault_at = -1.0
            hint = "Новая игра. Нажми START, чтобы запустить насос."
            print("GAME: reset")

        elif cmd == "start":
            # START = запуск насоса. Если есть поломка, которую лечит START
            # (кавитация), он же её устраняет (+1). Иначе — просто пуск.
            if fault_key != "" and FAULT_FIX[fault_key] == "Start_Btn_Cap":
                # правильное устранение кавитации кнопкой START
                score += 1
                hint = f"Отлично! +1. Следующая поломка... ({score}/{GAME['win_target']})"
                print("GAME: START устранил кавитацию, score =", score)
                fault_key = ""
                params = dict(DEFAULT)
                run_time = 0.0
                next_fault_at = schedule_fault()
                if score >= GAME["win_target"]:
                    game_over = True
                    win = True
                    hint = "ПОБЕДА! Все поломки устранены."
            else:
                running = True
                game_over = False
                win = False
                fault_key = ""
                run_time = 0.0
                params = dict(DEFAULT)
                next_fault_at = schedule_fault()
                hint = "Насос включён. Следим за датчиками..."
                print("GAME: start (без сброса счёта)")

        elif cmd == "press" and running and not game_over:
            if fault_key != "":
                # есть поломка — проверяем нажатие
                correct = FAULT_FIX[fault_key]
                if button == correct:
                    score += 1
                    fault_key = ""
                    params = dict(DEFAULT)
                    run_time = 0.0
                    next_fault_at = schedule_fault()
                    hint = f"Отлично! +1. Следующая поломка... ({score}/{GAME['win_target']})"
                    print("GAME: correct fix, score =", score)
                    game_over = score >= GAME["win_target"]
                    win = game_over
                    if game_over:
                        hint = "ПОБЕДА! Все поломки устранены."
                else:
                    lives -= 1
                    fault_level = min(1.0, fault_level + 0.25)
                    hint = f"НЕВЕРНО! Показатели хуже. Жизней: {lives}"
                    print("GAME: wrong fix, lives =", lives)
                    if lives <= 0:
                        game_over = True
                        win = False
                        hint = "ИГРА ОКОНЧЕНА. Нажми START заново."
            else:
                # без поломки START перезапускает таймер до поломки
                if button == "Start_Btn_Cap":
                    run_time = 0.0
                    next_fault_at = schedule_fault()
                    hint = "Перезапуск. Ждём поломку..."

        # ---- 1) Рабочий режим насоса ----
        if running and fault_key != "":
            params = apply_fault(fault_key)
        elif running:
            params = dict(DEFAULT)
        else:
            params = dict(DEFAULT)  # стоит

        # накопление времени до поломки
        if running and not game_over and fault_key == "" and next_fault_at > 0:
            run_time += PERIOD
            if run_time >= next_fault_at:
                key = spawn_fault()
                params = apply_fault(key)

        # ---- 2) Физика: что покажут датчики ----
        m = operating_point(params["n"], params["theta"],
                            condition=params["condition"],
                            wear=params["wear"], cav=params["cav"])

        # ---- 3) ИИ и статус ----
        sample = {"n": params["n"], "theta": params["theta"],
                  "Q": m["Q"], "H": m["H"], "N": m["N"], "vibration": m["vibration"]}
        result = update_status(history, sample)

        # ---- 4) Состояние по формату + игровые поля ----
        state = {
            "n": round(params["n"], 1),
            "theta": round(params["theta"], 3),
            "Q": round(float(m["Q"]), 2),
            "H": round(float(m["H"]), 2),
            "p": round(float(m["p"]), 3),
            "N": round(float(m["N"]), 3),
            "vibration": round(float(m["vibration"]), 2),
            "state": result["state"],
            "probability": round(result["probability"], 3),
            "p_fault": round(result["p_fault"], 3),
            "status": result["status"],
            "status_code": STATUS_CODE[result["status"]],
            # игровые поля (читает Unity)
            "game": {
                "running": running,
                "game_over": game_over,
                "win": win,
                "score": score,
                "lives": lives,
                "win_target": GAME["win_target"],
                "fault": fault_key,
                "hint": hint,
            },
        }
        write_state(state)
        if state["game"]["fault"]:
            print(state["status"], state["game"]["fault"], "| score", score, "lives", lives)
        else:
            print(state["status"], state["state"], state["probability"])

        # ---- 5) пауза ----
        time.sleep(PERIOD)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("остановлено")