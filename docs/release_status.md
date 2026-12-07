# État de livraison

| Périmètre du guide cible | Preuve reproductible |
| --- | --- |
| Bronze, Silver, Gold, rejets et idempotence | Tests des décimaux, dates, doublons, lignes orphelines, rejeu, lot incomplet et interruption. Sur l’exemple, deux commandes et trois lignes acceptées, zéro rejet. |
| FastAPI et React | Le lanceur publie le lot, sert le client et réconcilie le mois de février à 30 €. Le tableau de bord permet de changer de mois, consulter un passage et ouvrir une citation datée par son lot. |
| Power BI | Sept tables, neuf relations entre faits et dimensions, quatre pages et dix mesures. Les liaisons des visuels et l’export CSV sont testés. Les contrôles dans Desktop sont détaillés dans le [guide](retail_reporting.md). |
| Qwen2.5 et Ollama | [Résultats par question](evaluation_results.json) et [protocole](document_evaluation.md). |
| GitHub Actions | La [PR nº 8](https://github.com/Xerow42/enterprise-data-intelligence/pull/8/checks) associe au commit les tests Windows et Ubuntu, le build React, le lanceur, le benchmark et les 60 décisions RAG par système. |

L’exécution locale du 7 décembre 2026 a fourni les observations suivantes.

- Les deux publications du même exemple ont renvoyé le lot `88ed9446a84191ded44f8eefff27e419095bc5b217fc03819fb6582250b51ea7` et le même horodatage UTC. Seul l’indicateur de réutilisation a changé.
- Le benchmark Linux a publié 100 000 lignes en 10,05 secondes avec Spark 4.0.3 en mode local à deux threads. Chaque mois totalise 500 000 €. La durée dépend de la machine.
- Dans Chromium, les six indicateurs, les filtres de janvier et février, la réponse citée pour Lille, l’ouverture du document, l’abstention pour Paris et la recherche d’un passage ont été contrôlés. [Capture](demo/dashboard.png) · [Démonstration enregistrée](demo/retail-walkthrough.mp4)
- Les 20 fichiers de définition du rapport, dont quatre pages et treize visuels, ont passé la validation des schémas JSON publiés par Microsoft. Les sept tableaux de la publication ont été exportés en CSV. Les six tables métier du modèle correspondent à l’exemple publié et la table Publication reprend le lot et sa date.

La vérification indépendante dans Power BI Desktop consiste à ouvrir le projet livré, actualiser les quatre pages et reproduire les sélections et valeurs de référence. Les tests de structure et de données facilitent ce contrôle. Desktop assure le rendu et exécute les mesures DAX.
