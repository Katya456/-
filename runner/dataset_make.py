"""
dataset_make.py — «фабрика насосов»: создаёт таблицу замеров для обучения ИИ.

Что имитируем. Представьте 450 насосов (150 здоровых, 150 с износом колеса,
150 с кавитацией). За каждым наблюдают 50 моментов времени и записывают
показания датчиков. Метка (state) — это то, что ИИ должен научиться угадывать.
"""
import pandas as pd
import numpy as np
from pathlib import Path
from My_pump import operating_point   # физическая модель насоса из соседнего файла

STATES = ['norm', 'wear', 'cavitation']   # классы: исправный, износ колеса, кавитация
rng = np.random.default_rng(42)

# Файлы сохраняются рядом со скриптом, откуда бы его ни запустили.
ROOT = Path(__file__).resolve().parent

rows = []                                 # сюда складываем замеры (по одному словарю)
run_id = 0                                # номер насоса (запуска); растёт на 1 у каждого

for state in STATES:
    for _ in range(150):
        if state == 'norm':
            cav = 0                                # кавитации нет
            wear = rng.uniform(0.0, 0.06)          # почти новое колесо (естественный разброс)
        elif state == 'wear':
            cav = 0
            wear = rng.uniform(0.04, 0.25)         # от лёгкого до сильного износа.
                                                   # Диапазон перекрывается с нормой (0.04–0.06):
                                                   # слабо изношенный насос почти неотличим от здорового,
                                                   # как и в реальной диагностике.
        elif state == 'cavitation':
            cav = rng.uniform(0.15, 1)             # от начальной до развитой кавитации
            wear = rng.uniform(0.0, 0.15)          # колесо может быть и слегка изношено
                                                   # (в модели wear работает только при state='wear')
        n_base = rng.uniform(1800, 2900)   # частота вращения, об/мин (62–100% от номинала 2900).
                                           # Ниже 1800 расход почти нулевой, выше 2900 двигатель 7,5 кВт перегружается.
        th_base = rng.uniform(0.25, 1.0)   # открытие задвижки (от четверти до полного)

        for _ in range(50):                # 3-й уровень: отдельный замер
            n = np.clip(n_base + rng.normal(0, 80), 1800, 2900)
            th = np.clip(th_base + rng.normal(0, 0.05), 0.2, 1.0)

            # Физика: что покажут датчики при таком режиме и состоянии насоса.
            r = operating_point(n, th, condition=state, wear=wear, cav=cav, rng=rng)

            r['wear'] = wear
            r['cav'] = cav
            r["n"] = n
            r["theta"] = th
            r["run_id"] = run_id

            r["state"] = state
            rows.append(r)

        run_id += 1

# ================== Сборка таблицы и производные признаки ==================
df = pd.DataFrame(rows)                    # список словарей -> таблица

s = df["n"] / 2900


df["H_norm"] = df["H"] / s**2
df["N_norm"] = df["N"] / s**3

df.to_csv(ROOT / "pump_synthetic.csv", index=False)   # сохраняем таблицу на диск


if __name__ == "__main__":
    import matplotlib.pyplot as plt
    import seaborn as sns
    # print(df.groupby("state").size())
    # print(df.groupby("state")[["H_norm", "vibration"]].mean())
    # print(df.shape)
    # print(df.describe()) #
    # print(df.isna().value_counts()) # пропусков нету
    # plt.title('Гистограмма распределения Нормированного напора')
    # df['H_norm'].hist()
    # plt.show()
    #
    # plt.title('Гистограмма распределения Вибрации')
    # df['vibration'].hist()
    # plt.show()
    COLORS = {"norm": "tab:green", "wear": "tab:orange", "cavitation": "tab:red"}
    for state in STATES:
        plt.hist(df[df['state'] ==state]['vibration'], bins = 40, alpha =0.5,label=state, color=COLORS[state])
    plt.xlabel("Вибрация, мм/с")
    plt.ylabel("Число замеров")
    plt.title("Вибрация по классам")
    plt.legend()
    plt.grid(True)
    plt.show()
    plt.show()
    for state in STATES:
        plt.hist(df[df["state"] == state]["H_norm"], bins=40, alpha=0.5,
                 label=state, color=COLORS[state])
    plt.xlabel("Приведённый напор H_norm, м")
    plt.ylabel("Число замеров")
    plt.title("Приведённый напор по классам")
    plt.legend()
    plt.grid(True)
    plt.show()

    # --- График 3: зависимость H_norm от открытия задвижки ---
    for state in STATES:
        part = df[df["state"] == state]
        plt.scatter(part["theta"], part["H_norm"], s=4, alpha=0.3,
                    label=state, color=COLORS[state])
    plt.xlabel("Открытие задвижки theta")
    plt.ylabel("Приведённый напор H_norm, м")
    plt.title("H_norm в зависимости от открытия задвижки")
    plt.legend(markerscale=4)
    plt.grid(True)
    plt.show()