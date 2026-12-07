# Northstar Retail

Projet pédagogique de Big Data et d’IA appliqué à des opérations de magasin fictives. PySpark publie les ventes dans des fichiers Parquet. FastAPI les expose au tableau de bord React. Power BI analyse les ventes, les retours et le stock. Pour les questions documentaires, Qwen2.5 sélectionne un extrait des consignes du lot publié.

## Lancer la démonstration

Installer Python 3.12, Java 17 et Node.js 22 avec npm. Depuis le répertoire du projet, créer un environnement Python isolé. Le premier lancement installe les dépendances et construit le client React.

**Windows** — ouvrir `Lancer-Northstar.cmd`. Pour les vérifications, ouvrir `Verifier-Northstar.cmd`.

**Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m scripts.start_dashboard
```

Le terminal affiche l’adresse locale et le navigateur ouvre le tableau de bord. Pour poser une question, installer Ollama et télécharger le modèle avec `ollama pull qwen2.5:1.5b`. Démarrer le service avec `ollama serve` si nécessaire. En cas d’indisponibilité, le tableau de bord le signale et la recherche par mots-clés reste accessible.

Sur l’exemple, les deux commandes totalisent **80 € nets avant remboursements**, dont 50 € en janvier et 30 € en février. Le filtre de mois met à jour les six indicateurs. Demander « Qui vérifie la réserve à Lille ? », puis ouvrir la source. Pour Paris, aucune consigne du lot ne justifie une réponse.

## Reproduire les contrôles

Dans l’environnement Python activé, lancer les commandes depuis la racine.

```bash
python -m pip install -r requirements.txt
python -m src.pipeline
python -m src.pipeline
python -m unittest discover -s tests -v
python -m scripts.benchmark_sales
```

La deuxième publication doit renvoyer le même `batch_id`, la même date et `reused: true`. La CI exécute les tests, le tableau de bord, le benchmark et les trois jeux RAG sous Windows et Ubuntu. Les commandes de l’évaluation et la lecture des erreurs figurent dans les [notes RAG](docs/document_evaluation.md).

## Explorer le projet

| Besoin | Point d’entrée |
| --- | --- |
| Suivre un lot de la source au Parquet ou comprendre l’adaptateur Windows | [Pipeline local](docs/local_platform.md) |
| Recalculer les montants et comprendre les rejets | [Dictionnaire de données](docs/data_dictionary.md) |
| Ouvrir les quatre pages et retrouver les dix mesures DAX | [Projet Power BI](powerbi/Northstar.pbip) · [Guide de vérification](docs/retail_reporting.md) |
| Refaire le parcours de bout en bout | [Guide technique](docs/guide_technique_fr.md) · [Vidéo](docs/demo/retail-walkthrough.mp4) |
| Situer les acquis et les vérifications restantes | [Étude de cas](docs/case_study.md) · [État de livraison](docs/release_status.md) |
