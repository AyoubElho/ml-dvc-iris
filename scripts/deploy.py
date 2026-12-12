"""Stage deploy : « publie » le modèle entraîné (copie versionnée)."""
import shutil

shutil.copyfile("models/model.pkl", "models/model_deployed.pkl")
print("Deployed models/model.pkl -> models/model_deployed.pkl")
