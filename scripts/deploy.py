"""Stage deploy : promeut le modèle en production s'il bat la meilleure accuracy connue."""
import json
import shutil
from pathlib import Path


def load_json(path: Path):
    if not path.exists():
        return None
    with path.open("r") as f:
        return json.load(f)


def main():
    eval_path = Path("metrics/eval_metrics.json")
    best_path = Path("metrics/best_metrics.json")
    model_path = Path("models/random_forest.pkl")
    prod_model_path = Path("models/production_model.pkl")

    if not eval_path.exists() or not model_path.exists():
        print("Aucun modèle ou métrique d'évaluation trouvé. Déploiement ignoré.")
        return

    eval_metrics = load_json(eval_path)
    current_acc = float(eval_metrics.get("accuracy_full_data", 0.0))
    best_metrics = load_json(best_path)
    if best_metrics is None:
        # Premier modèle déployé
        best_acc = -1.0
    else:
        best_acc = float(best_metrics.get("best_accuracy_full_data", 0.0))

    print(f"Accuracy actuelle : {current_acc:.4f}")
    print(f"Meilleure accuracy précédente : {best_acc:.4f}")

    if current_acc > best_acc:
        print("Nouveau meilleur modèle détecté. Déploiement en production...")
        prod_model_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(model_path, prod_model_path)
        new_best = {
            "best_accuracy_full_data": current_acc,
            "source_eval_metrics": eval_path.as_posix(),
            "source_model": model_path.as_posix(),
        }
        best_path.parent.mkdir(parents=True, exist_ok=True)
        with best_path.open("w") as f:
            json.dump(new_best, f, indent=4)
        print(f"Modèle de production mis à jour: {prod_model_path}")
        print(f"Métriques 'best' mises à jour dans: {best_path}")
    else:
        print("Accuracy non améliorée. Aucun déploiement effectué.")


if __name__ == "__main__":
    main()
