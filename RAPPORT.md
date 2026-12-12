# Rapport — Exercice 4 : Chaîne MLOps complète avec DVC, Backblaze B2, GitHub Actions et Docker

**Module :** MLOps — Chapitre 4 (Exercice 4)
**Projet :** `ml-dvc-iris` — Classification Iris (Random Forest)
**Dépôt GitHub :** https://github.com/AyoubElho/ml-dvc-iris
**Date :** 12 décembre 2026

---

## 1. Contexte et objectifs

L'objectif de ce travail est de mettre en place une chaîne MLOps complète et reproductible pour un
pipeline de machine learning simple (classification du dataset Iris), en appliquant les bonnes
pratiques de sécurité et de gestion de versions :

- **Versionnement des données et des modèles** avec DVC, dont le contenu est stocké dans un bucket
  privé Backblaze B2 (remote `b2remote`), tandis que les empreintes (md5) voyagent dans Git ;
- **Intégration et déploiement continus (CI/CD)** avec GitHub Actions : exécution du pipeline,
  publication d'un rapport de métriques CML dans les Pull Requests ;
- **Promotion automatique du meilleur modèle** : comparaison de l'accuracy courante avec la
  meilleure accuracy connue, promotion conditionnelle vers `models/production_model.pkl` ;
- **Containerisation** avec Docker, les identifiants étant fournis à l'exécution et jamais
  embarqués dans l'image ;
- **Publication d'une image de production** sur GitHub Container Registry (ghcr.io).

Hypothèse de travail majeure : **aucun secret ne quitte jamais le poste local, les secrets GitHub
chiffrés ou le runner éphémère.**

## 2. Architecture de la solution

```
Poste de dev                GitHub                        Backblaze B2
─────────────              ─────────                      ────────────
params.yaml, code ──push──> Git (dvc.lock, *.dvc,        Bucket privé
                             metrics/, .dvc/config)  <──── dvc push/pull
                             │
                             ▼ CI (GitHub Actions)
                    dvc pull → dvc repro → rapport CML (PR)
                    deploy: promotion si accuracy > best
                    dvc push → git push [skip ci]
                             │
                             ▼
                    ghcr.io : iris-production:latest
```

Répartition des éléments :

| Élément | Versionné où ? | Contenu |
|---|---|---|
| `.dvc/config` | Git | remote `b2remote`, endpoint, région (aucun secret) |
| `.dvc/config.local` | nulle part (local) | clés B2 (option B) |
| `dvc.lock`, `*.dvc`, `metrics/` | Git | empreintes md5, métriques |
| données, modèles | DVC → B2 | `iris.csv`, `random_forest.pkl`, `production_model.pkl` |
| secrets `AWS_*` | GitHub (chiffrés) | clé B2 restreinte utilisée par la CI |

## 3. Étape 1 — Stockage distant B2 et sécurité des clés

### 3.1 Moindre privilège

Deux types de clés existent chez Backblaze B2 (Figure 4 de l'énoncé) :

- la **Master Application Key**, qui possède toutes les capacités du compte (listage et création
  de buckets, gestion des clés, suppression, contournement de la gouvernance) — elle ne sert
  qu'à créer des clés restreintes et ne doit jamais être utilisée ailleurs ;
- une **clé restreinte** `dvc-ci-key`, limitée à un seul bucket et au préfixe `dvc-storage/`,
  en lecture/écriture sur les fichiers uniquement.

**Q1 — Comparaison des deux clés.** Si un attaquant récupère la clé `dvc-ci-key` dans les logs
de la CI, il peut lire et écrire les données et modèles sous `dvc-storage/` : vol de datasets
et **empoisonnement du pipeline** (substitution de modèles malveillants qui seraient ensuite
déployés automatiquement). Il ne peut ni sortir du préfixe, ni toucher aux autres buckets, ni
créer de clés ; la révocation ferme la brèche. Avec la **Master Application Key**, l'attaquant
a le contrôle total et durable du compte : lecture/suppression de tous les buckets, création de
ses propres clés (**persistance** même après révocation), modification du chiffrement et des
rétentions. D'où la règle : une clé est un mot de passe — jamais dans le code, un fichier
versionné, une image Docker, un commentaire de PR ou les logs ; si elle fuite, on la supprime
dans B2 (Delete Key) et on en crée une nouvelle, car la retirer du dernier commit ne suffit
pas : elle reste dans l'historique Git.

### 3.2 Configuration du remote

```ini
[core]
    remote = b2remote
['remote "b2remote"']
    url = s3://mlops-dvc-votrenom-2026/dvc-storage/iris
    endpointurl = https://s3.us-east-005.backblazeb2.com
    region = us-east-005
```

Les identifiants ne figurent pas dans ce fichier. Deux options ont été envisagées ; l'**option B**
(fichier local non versionné) a été retenue :

```bash
dvc remote modify --local b2remote access_key_id "<keyID>"
dvc remote modify --local b2remote secret_access_key "<applicationKey>"
```

Vérification : `git check-ignore -v .dvc/config.local` retourne
`.dvc/.gitignore:1:/config.local .dvc/config.local` — le fichier des clés ne peut pas être
commité par accident.

### 3.3 Suivi des données et test du remote

```bash
python scripts/download_iris.py   # 150 lignes -> data/iris.csv
dvc add data/iris.csv             # data/iris.csv.dvc : md5 4224576f..., 2757 octets
dvc repro                         # prepare → train → evaluate → deploy
dvc push                          # 3 files pushed
dvc status -c                     # "Cache and remote 'b2remote' are in sync."
rm data/iris_preprocessed.csv && dvc pull   # 1 file added (restauration)
```

Dans le tableau de bord B2, les objets apparaissent sous `dvc-storage/iris/files/md5/`.

**Corrections apportées au `.gitignore` initial.** L'ancienne version ignorait `.dvc/`,
`metrics/`, `models/` et `data/*.csv`, ce qui cassait la chaîne : avec `.dvc/` ignoré, le remote
n'arrivait jamais sur GitHub et la CI ne savait pas où chercher les données ; avec `metrics/`
ignoré, les métriques `cache: false` n'étaient versionnées nulle part. Enfin, `data/` et
`models/` n'ont pas besoin d'être ignorés manuellement : **DVC écrit lui-même** `data/.gitignore`
et `models/.gitignore` pour les fichiers qu'il suit. Le fichier `.gitattributes` (`* text=auto
eol=lf`, `*.pkl binary`) garantit que Windows et le runner Linux calculent les mêmes empreintes
md5 malgré les différences de fins de ligne.

## 4. Étape 2 — Workflow GitHub Actions avec DVC et CML

Le workflow `.github/workflows/mlops-pipeline.yml` se déclenche sur chaque push vers `main` et
chaque Pull Request. Le job `run-pipeline` :

1. installe Python 3.11, CML et les dépendances (`requirements.txt`, dont `dvc[s3]`) ;
2. exécute `dvc pull` **sans garde-fou** (`|| echo` supprimé) : une erreur de stockage doit
   faire échouer le job, pas continuer sur des données absentes ;
3. exécute `dvc repro` (prepare, train, evaluate, deploy) ;
4. génère le rapport CML (`scripts/generate_cml_report.py`) — texte et tableaux uniquement, car
   le serveur d'images par défaut de CML refuse les téléversements (`Invalid URL` sur
   `cml comment create`) — et le poste en commentaire de PR (`cml comment create --target=pr`)
   tout en le recopiant dans le résumé du run (`$GITHUB_STEP_SUMMARY`) ;
5. **sur `main` seulement** : le bot commite `dvc.lock` et `metrics/`, puis `dvc push`, puis
   `git push`.

Points clés de sécurité : `permissions` limitées à `contents: write` et `pull-requests: write` ;
les secrets B2 sont exposés comme variables d'environnement `AWS_*` au niveau du job ;
`AWS_EC2_METADATA_DISABLED=true` évite les recherches d'identifiants EC2 et les deux variables
`when_required` assurent la compatibilité checksum B2 ; `REPO_TOKEN` est le `GITHUB_TOKEN` lu
par CML. Le message de commit du bot contient `[skip ci]` — sans quoi son push relancerait le
workflow indéfiniment.

**Q3 — Pourquoi `dvc push` avant `git push` ?** Le `dvc.lock` publié pointe vers les empreintes
md5 des artefacts produits par le run. Si `git push` publiait le nouveau `dvc.lock` alors que
`dvc push` a échoué, un collègue qui ferait `git pull` puis `dvc pull` obtiendrait un lock
référençant des fichiers **absents du remote B2** : son `dvc pull` échouerait (ou restaurerait
des artefacts obsolètes) et il serait incapable de reproduire le pipeline. L'ordre choisi
garantit l'invariant : *tout ce qui est référencé dans Git existe dans B2*.

## 5. Étape 3 — Containerisation avec Docker

Le `Dockerfile` (base `python:3.11-slim`) installe `dvc[s3]`, copie le code filtré par
`.dockerignore`, règle `core.no_scm true` (indispensable : sans `.git` copié, DVC refuse de
démarrer) et définit `CMD ["sh", "-c", "dvc pull && dvc repro"]`.

Le `.dockerignore` exclut `.git`, `.dvc/config.local`, `.dvc/cache`, `.venv`, `reports`,
`b2.env`, et les données/modèles (`data/*`, `models/*`) **tout en gardant** les `*.dvc` et
`dvc.lock`, qui disent à `dvc pull` quoi télécharger — ainsi que
`!models/production_model.pkl` pour le job de production.

**Jamais d'identifiants dans l'image** : ni `ENV AWS_SECRET_ACCESS_KEY=...`, ni `COPY` de
`.dvc/config.local`, ni `ARG` — quiconque récupère l'image (`docker history`, registre) pourrait
les lire. Les clés sont passées à l'exécution :

```bash
docker build -t ml-dvc-iris:latest .
docker run --rm --env-file b2.env ml-dvc-iris:latest
```

Résultat observé : `3 files fetched and 4 files added`, puis tous les stages « didn't change,
skipping » (capture `docker_run_screenshot.png`). Preuve inverse : lancé sans identifiants, le
conteneur échoue avec « Unable to locate credentials » — les clés ne sont pas dans l'image.

## 6. Étape 4 — Déploiement automatique du meilleur modèle

### 6.1 Logique de promotion

`scripts/deploy.py` compare l'accuracy courante (`metrics/eval_metrics.json`) à la meilleure
connue (`metrics/best_metrics.json`) et ne copie `models/random_forest.pkl` vers
`models/production_model.pkl` que si elle est strictement supérieure, en réécrivant
`best_metrics.json` au nouveau format. Les chemins sont écrits avec `as_posix()` pour éviter les
antislashs Windows.

**Q4 — Le piège de `persist: true`.** Sans `persist: true`, DVC supprime les sorties d'un stage
avant de l'exécuter ; `best_metrics.json` est donc effacé juste avant que `deploy.py` ne le
lise, et « Meilleure accuracy précédente » affiche **toujours -1.0000** (ou 0.0000). Le bug
passe inaperçu tant que chaque modèle bat le précédent, car « toujours déployer » et « déployer
si meilleur » se comportent alors de façon identique ; il ne se révèle qu'au premier modèle
dégradé, qui est alors **promu par erreur**.

**Constat expérimental (DVC 3.63).** En rejouant la configuration exacte de l'énoncé
(`cache: false` + `persist: true` sur `best_metrics.json`), le bug **persiste** : `persist`
est respecté pour une sortie mise en cache mais ignoré pour une sortie `cache: false`. La
solution retenue : déclarer `metrics/best_metrics.json` comme **dépendance** du stage deploy
(DVC ne supprime jamais ses dépendances) au lieu d'une sortie ; `production_model.pkl` garde
`persist: true`. Un second bug a été découvert et corrigé : `evaluate.py` réécrivait
`best_metrics.json` à l'ancien format à chaque exécution, réintroduisant la lecture à 0.0000.

Test local (capture `deploy_test_screenshot.png`) :

```
Running stage 'train':
Accuracy (test): 1.0000
Running stage 'evaluate':
Accuracy (données complètes): 0.9667          ← max_depth: 3 (modèle volontairement dégradé)
Running stage 'deploy':
Accuracy actuelle : 0.9667
Meilleure accuracy précédente : 1.0000
Accuracy non améliorée. Aucun déploiement effectué.
```

### 6.2 Image de production sur ghcr.io

Un second job `build-and-push-image` (`needs: run-pipeline`, `main` uniquement, permission
`packages: write`) récupère `main` fraîche (`ref: main`, pour le `dvc.lock` du bot), télécharge
uniquement `models/production_model.pkl` depuis B2, puis construit et pousse
`ghcr.io/<user>/ml-dvc-iris/iris-production:latest` — nom forcé en minuscules
(`${GITHUB_REPOSITORY,,}`), car ghcr.io les refuse. L'authentification utilise le
`GITHUB_TOKEN` (expire en fin de job) plutôt qu'un PAT.

## 7. Étape 5 — Test end-to-end par Pull Request

### 7.1 Déroulement

1. Branche `feature/test-mlops` : `max_depth: 5 → 4`, push.
2. Ouverture de la PR n°1 → le workflow se déclenche (`pull_request`).
3. Résultat du run : `dvc pull` ✅ (les 3 secrets fonctionnent), `dvc repro` ✅, rapport CML
   posté en commentaire de la PR (accuracy test `1.0`, accuracy full data `0.9867`, tableaux
   d'importances et de F1 par classe) ; les étapes « Commit bot », « DVC push » et « Git push »
   sont **skipped**, et le job image aussi — une PR ne modifie ni B2 ni `main`.
4. Fusion de la PR → nouveau run sur `main` : deploy refuse la promotion (0.9867 < 1.0), le bot
   commite (`0323b29 Update DVC pipeline outputs [skip ci]`), `dvc push` puis `git push`, et le
   job image reconstruit l'image sur ghcr.io.
5. Récupération locale : `git checkout main && git pull && dvc pull` →
   `metrics/best_metrics.json` confirme `best_accuracy_full_data: 1.0`.

La non-promotion après fusion est le comportement **attendu** : le garde-fou fonctionne en
conditions réelles de CI.

Remarque : une PR issue d'un fork échouerait à `dvc pull`, GitHub ne transmettant pas les
secrets aux workflows de fork — d'où des branches du même dépôt.

### 7.2 Captures d'écran

- `docker_run_screenshot.png` : exécution du conteneur (`3 files fetched`, stages skipping) ;
- `deploy_test_screenshot.png` : rejet d'un modèle dégradé par le stage deploy ;
- captures GitHub : commentaire CML de la PR, run vert avec étapes skipped, onglet Packages
  (image ghcr.io), objets sous `dvc-storage/iris/files/md5/` dans B2.

## 8. Difficultés rencontrées et solutions

| Problème | Cause | Solution |
|---|---|---|
| `.dvc/` ignoré par Git | ancien `.gitignore` | ne jamais ignorer `.dvc/` ; métriques en `cache: false` versionnées |
| `dvc add` refusé | `dvc.lock` vide du squelette | supprimer le fichier, régénéré par `dvc repro` |
| « Meilleure accuracy : 0.0000 » | `persist: true` ignoré sur sortie `cache: false` (DVC 3.63) | `best_metrics.json` en **dépendance** du stage deploy |
| Idem après correction | `evaluate.py` réécrivait `best_metrics.json` (ancien format) | seul `deploy.py` écrit ce fichier |
| `dvc push` : bucket inexistant | nom placeholder vs bucket réel | aligner l'URL du remote sur le bucket existant |
| `python: command not found` dans la CI locale | venv non activé | activer le venv ou utiliser `python3` |
| Image ghcr refusée au 1er push | `denied` transitoire sur nouveau package | résolu au run suivant (nom en minuscules, `packages: write`) |

## 9. Conclusion

L'atelier livre une chaîne MLOps cohérente et sécurisée : du code au modèle de production en
passant par la CI/CD, le versionnement des données et modèles (DVC + B2), les métriques
visibles dans les PR (CML) et la containerisation (Docker + ghcr.io). Les identifiants ne
quittent jamais le poste local, les secrets GitHub chiffrés ou le runner éphémère ; la clé
utilisée est restreinte au bucket et au préfixe nécessaires, et révocable en un clic. La
promotion du modèle est conditionnelle et testée, y compris dans son cas limite (modèle dégradé
rejeté en CI comme en local). La leçon principale reste la gestion des secrets dans un projet
versionné : une clé exposée n'est jamais « rattrapable » par un simple commit correctif, car
elle demeure dans l'historique Git — seule la révocation côté fournisseur ferme la brèche.
