"""Stage prepare : normalise les features et écrit data/iris_preprocessed.csv."""
from pathlib import Path

import pandas as pd
from sklearn.preprocessing import StandardScaler

IN = Path("data/iris.csv")
OUT = Path("data/iris_preprocessed.csv")

df = pd.read_csv(IN)
features = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
df[features] = StandardScaler().fit_transform(df[features])
df.to_csv(OUT, index=False)
print(f"Preprocessed {len(df)} rows -> {OUT}")
