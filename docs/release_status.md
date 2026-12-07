# État de livraison

| Périmètre du guide cible | Preuve reproductible |
| --- | --- |
| Bronze, Silver, Gold, rejets et idempotence | Tests des décimaux, dates, doublons, lignes orphelines, rejeu, lot incomplet et interruption. Sur l’exemple, deux commandes et trois lignes acceptées, zéro rejet. |
| FastAPI et React | Le lanceur publie le lot, sert le client et réconcilie le mois de février à 30 €. Le tableau de bord permet de changer de mois, consulter un passage et ouvrir une citation datée par son lot. |
| Power BI | Sept tables, neuf relations entre faits et dimensions, quatre pages et dix mesures. Les liaisons des visuels et l’export CSV sont testés. Les contrôles dans Desktop sont détaillés dans le [guide](retail_reporting.md). |
| Qwen2.5 et Ollama | [Résultats par question](evaluation_results.json) et [protocole](document_evaluation.md). |
| GitHub Actions | La [PR nº 8](https://github.com/Xerow42/enterprise-data-intelligence/pull/8/checks) associe au commit les tests Windows et Ubuntu, le build React, le lanceur, le benchmark et les 60 décisions RAG par système. |

La vérification indépendante dans Power BI Desktop consiste à ouvrir le projet livré, actualiser les quatre pages et reproduire les sélections et valeurs de référence. Les tests de structure et de données facilitent ce contrôle. Desktop assure le rendu et exécute les mesures DAX.
