"""Stage evaluate : évalue le modèle sur les données complètes."""
import json

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report

df = pd.read_csv("data/iris_preprocessed.csv")
X = df.drop(columns=["target"])
y = df["target"]
features = list(X.columns)
target_names = ["setosa", "versicolor", "virginica"]

model = joblib.load("models/random_forest.pkl")
acc = accuracy_score(y, model.predict(X))
print(f"Accuracy (données complètes): {acc:.4f}")

importances = model.feature_importances_
feature_importances = [
    {"feature": f, "importance": float(i)}
    for f, i in zip(features, importances)
]

report = classification_report(
    y, model.predict(X), target_names=target_names, output_dict=True,
)
class_metrics = [
    {
        "class": name,
        "precision": report[name]["precision"],
        "recall": report[name]["recall"],
        "f1": report[name]["f1-score"],
        "support": report[name]["support"],
    }
    for name in target_names
]

json.dump(
    {"accuracy_full_data": acc},
    open("metrics/eval_metrics.json", "w"), indent=2,
)
json.dump(feature_importances, open("metrics/feature_importances.json", "w"), indent=2)
json.dump(class_metrics, open("metrics/class_metrics.json", "w"), indent=2)
json.dump(
    {"accuracy_full_data": acc},
    open("metrics/best_metrics.json", "w"), indent=2,
)
print("Saved metrics/eval_metrics.json, feature_importances.json, class_metrics.json")
