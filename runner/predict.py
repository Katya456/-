import joblib
import pandas as pd
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
bundle = joblib.load(ROOT / "classifier.joblib")
model = bundle["model"]
features = bundle["features"]

def predict_state(sample):
    """sample — словарь: n, theta, Q, H, N, vibration (как будет в state.json)."""
    s = sample["n"] / 2900
    row = dict(sample)
    row["H_norm"] = sample['H'] / s**2                 # sample["H"] / s**2
    row["N_norm"] = sample['N'] / s**3               # sample["N"] / s**3
    X = pd.DataFrame([row])[features]   # порядок колонок как при обучении
    proba = model.predict_proba(X)[0]   # вероятности классов
    p = dict(zip(model.classes_, proba))
    state = max(p, key=p.get)           # класс с наибольшей вероятностью
    return {"state": state, "probability": float(p[state]),
            "p_fault": float(1 - p["norm"])}

def update_status(history, sample):
    """history — deque(maxlen=3), создаётся один раз снаружи."""
    result = predict_state(sample)
    history.append(result["p_fault"])

    confirmed = len(history) == 3 and all(p > 0.8 for p in history)
    if confirmed:
        status = 'red'
    elif result["state"] != "norm":
        status = 'yellow'
    else:
        status = 'green'

    result["status"] = status
    return result


if __name__ == "__main__":
    history = deque(maxlen=3)               # одна на весь работающий насос
    bad = {"n": 2900, "theta": 1.0, "Q": 35, "H": 24, "N": 4.5, "vibration": 9.0}
    for i in range(4):
        print(i + 1, update_status(history, bad)["status"])
#     # проверка на реальной строке из датасета или руками
#     print(predict_state({"n": 2900, "theta": 1.0, "Q": 50, "H": 32, "N": 6.06, "vibration": 3.5}))
#     print()
#     print(predict_state({"n": 2900, "theta": 1.0, "Q": 35, "H": 24, "N": 4.5, "vibration": 9.0}))