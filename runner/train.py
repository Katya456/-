import pandas as pd
from pathlib import Path
from sklearn.model_selection import GroupShuffleSplit
from sklearn.ensemble  import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
import joblib

ROOT = Path(__file__).resolve().parent

df = pd.read_csv(ROOT / 'pump_synthetic.csv')

#---Признаки и метки---
features =["n", "theta", "Q", "H", "N", "vibration", "H_norm", "N_norm"]
X = df[features]
y = df['state']

splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=0)
train_idx, test_idx = next(splitter.split(X, y, groups=df["run_id"]))
X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

print("общих запусков:", len(set(df["run_id"].iloc[train_idx]) & set(df["run_id"].iloc[test_idx])))
print("строк в train/test:", len(X_train), len(X_test))

forest = RandomForestClassifier(n_estimators=200,
                              max_depth=12,
                              random_state=0,
                              n_jobs=-1)
forest.fit(X_train, y_train)
pred = forest.predict(X_test)

print("accuracy:", accuracy_score(y_test, pred))
print(classification_report(y_test, pred))
print(confusion_matrix(y_test, pred, labels=["norm", "wear", "cavitation"]))

joblib.dump({"model": forest, "features": features}, ROOT / "classifier.joblib")