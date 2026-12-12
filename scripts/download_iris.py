"""Télécharge le dataset Iris et l'enregistre dans data/iris.csv."""
from pathlib import Path

import pandas as pd
from sklearn.datasets import load_iris

OUT = Path("data/iris.csv")
OUT.parent.mkdir(parents=True, exist_ok=True)

iris = load_iris(as_frame=True)
df = iris.frame
df.columns = [
    "sepal_length", "sepal_width", "petal_length", "petal_width", "target",
]
df.to_csv(OUT, index=False)
print(f"Saved {len(df)} rows -> {OUT}")
