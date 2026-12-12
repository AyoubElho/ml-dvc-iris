"""Lit les métriques JSON et produit un rapport Markdown pour CML."""
import json
from pathlib import Path


def load_json(path):
    p = Path(path)
    if not p.exists():
        return {}
    with p.open("r") as f:
        return json.load(f)


def main():
    train_metrics = load_json("metrics/train_metrics.json")
    eval_metrics = load_json("metrics/eval_metrics.json")
    feature_importances = load_json("metrics/feature_importances.json")
    class_metrics = load_json("metrics/class_metrics.json")

    lines = []
    lines.append("# Rapport CML - Pipeline Iris")
    lines.append("")
    lines.append("## Résumé des métriques")
    lines.append("")
    if train_metrics:
        lines.append("**Entraînement (test split)**")
        lines.append(f"- Accuracy test : `{train_metrics.get('accuracy_test', 'N/A')}`")
        lines.append("")
    if eval_metrics:
        lines.append("**Évaluation (données complètes)**")
        lines.append(f"- Accuracy full data : `{eval_metrics.get('accuracy_full_data', 'N/A')}`")
        lines.append("")
    lines.append("## Importances des variables")
    lines.append("")
    if isinstance(feature_importances, list) and feature_importances:
        lines.append("| Feature | Importance |")
        lines.append("|---------|-----------:|")
        for item in feature_importances:
            lines.append(f"| {item['feature']} | {item['importance']:.4f} |")
        lines.append("")
    else:
        lines.append("_Aucune importance de variable disponible._")
        lines.append("")
    lines.append("## F1-score par classe")
    lines.append("")
    if isinstance(class_metrics, list) and class_metrics:
        lines.append("| Classe | Precision | Recall | F1 | Support |")
        lines.append("|--------|----------:|-------:|---:|--------:|")
        for cm in class_metrics:
            lines.append(
                f"| {cm['class']} | {cm['precision']:.3f} | {cm['recall']:.3f} "
                f"| {cm['f1']:.3f} | {cm['support']} |"
            )
        lines.append("")
    else:
        lines.append("_Aucune métrique par classe disponible._")
        lines.append("")

    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)
    md_path = reports_dir / "cml_report.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Rapport CML généré dans {md_path}")


if __name__ == "__main__":
    main()
