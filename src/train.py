"""Stage train : entraîne un RandomForest sur les données préprocessées."""
import json
from pathlib import Path

import joblib
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split

params = yaml.safe_load(open("params.yaml"))["train"]

df = pd.read_csv("data/iris_preprocessed.csv")
X = df.drop(columns=["target"])
y = df["target"]
features = list(X.columns)

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=params["test_size"], random_state=params["random_state"],
)

model = RandomForestClassifier(
    n_estimators=params["n_estimators"],
    max_depth=params["max_depth"],
    random_state=params["random_state"],
)
model.fit(X_train, y_train)

acc = accuracy_score(y_test, model.predict(X_test))
print(f"Accuracy (test): {acc:.4f}")

feature_importances = [
    {"feature": f, "importance": float(i)}
    for f, i in zip(features, model.feature_importances_)
]

Path("models").mkdir(exist_ok=True)
joblib.dump(model, "models/random_forest.pkl")
Path("metrics").mkdir(exist_ok=True)
json.dump(
    {"accuracy_test": acc}, open("metrics/train_metrics.json", "w"), indent=2,
)
json.dump(feature_importances, open("metrics/feature_importances.json", "w"), indent=2)
print("Saved models/random_forest.pkl, metrics/train_metrics.json,"
      " metrics/feature_importances.json")
