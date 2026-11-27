"""
main.py — единая точка входа симулятора.

Логика запуска:
  Если модели ещё нет (classifier.joblib) — сначала строится датасет
  (dataset_make.py) и обучается классификатор (train.py), и только потом
  стартует сам симулятор (runner.py).

Запуск:  py main.py

Пока runner работает, режим насоса меняется через файл exchange/params.json
(его можно править руками, из Blender или через control.py).
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Чтобы скрипты видели соседние модули, откуда бы их ни запустили.
sys.path.insert(0, str(ROOT))


def ensure_model() -> bool:
    """Возвращает True, если на диске есть обученная модель."""
    return (ROOT / "classifier.joblib").exists()


def main():
    if not ensure_model():
        print("Модель не найдена. Строю датасет и обучаю классификатор...")
        # dataset_make.py сохраняет CSV при импорте (код вне __main__),
        # графики рисуются только при запуске файла напрямую.
        try:
            import dataset_make
        except ImportError:
            pass
        # Обучение — это main-скрипт train.py; запускаем его отдельным процессом.
        import subprocess
        r = subprocess.run([sys.executable, str(ROOT / "train.py")], cwd=ROOT)
        if r.returncode != 0:
            print("Не удалось обучить модель. Проверь зависимости (requirements.txt).")
            sys.exit(1)
        print("Модель готова.")

    print("Запуск симулятора. Остановка: Ctrl+C")
    from runner import main as run
    run()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("остановлено")