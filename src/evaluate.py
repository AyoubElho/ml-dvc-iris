"""Stage evaluate : évalue le modèle sur les données complètes."""
import json

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score

df = pd.read_csv("data/iris_preprocessed.csv")
X = df.drop(columns=["target"])
y = df["target"]

model = joblib.load("models/model.pkl")
acc = accuracy_score(y, model.predict(X))
print(f"Accuracy (données complètes): {acc:.4f}")

json.dump({"full_accuracy": acc}, open("metrics/best_metrics.json", "w"), indent=2)
print("Saved metrics/best_metrics.json")
