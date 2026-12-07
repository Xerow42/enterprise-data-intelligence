# Évaluation de l’assistant documentaire

Le moteur classe les sections Markdown par mots partagés et propose au plus quatre extraits à Qwen2.5. Le modèle sélectionne une citation. Le programme contrôle son index, sa présence mot pour mot dans le passage et certaines contraintes de la question, dont les lieux et les nombres. Une citation insuffisante conduit à l’abstention. Une panne d’Ollama a son propre statut et interrompt l’évaluation.

## Protocole reproductible

Démarrer Ollama et installer le modèle avec `ollama pull qwen2.5:1.5b`. Depuis la racine, dans l’environnement Python du projet, exécuter les trois commandes.

```bash
python -m scripts.evaluate_reports
python -m scripts.evaluate_reports --holdout
python -m scripts.evaluate_reports --reports tests/fixtures/independent/reports --cases tests/fixtures/independent/questions.csv
```

Chaque CSV fixe douze questions avec preuve et huit qui demandent une abstention. Pour valider une réponse, la section doit être celle attendue, l’extrait doit se trouver dans le document cité et contenir l’information attendue après normalisation des accents et de la casse. Le barème est utilisé uniquement par l’évaluateur. Les deux premiers jeux portent sur les mêmes rapports de Lille et des retours. Le troisième fournit deux autres documents, sur Nantes et Roubaix. Les soixante questions restent synthétiques.

## Exécution de livraison du 7 décembre 2026

Ollama 0.6.8 sur CPU, Qwen2.5 1.5B Q4_K_M, quatre threads, température 0, contexte de 2 048 tokens. L’empreinte du modèle et la décision pour chaque question sont dans les [résultats détaillés](evaluation_results.json). Les exécutions Windows et Ubuntu de la PR conservent aussi leurs fichiers JSON en artéfacts GitHub Actions.

| Jeu | Réponses citées correctes / questions avec preuve | Abstentions correctes / questions sans preuve | Décisions correctes |
| --- | ---: | ---: | ---: |
| Initial | 9/12 | 8/8 | 17/20 |
| Deuxième jeu | 11/12 | 8/8 | 19/20 |
| Deux autres documents | 12/12 | 8/8 | 20/20 |
| **Total** | **32/36** | **24/24** | **56/60** |

Quatre questions disposaient d’une preuve et ont reçu « Preuves insuffisantes. » Deux concernaient le second comptage, deux le rapprochement du dossier de retour avec la confirmation de remboursement. Les 32 réponses affirmatives satisfont le barème sur ces jeux. Ce résultat décrit ces documents et ces questions. Il laisse ouverte la qualité sur un autre corpus. Le **19/20** cité dans le CV correspond au deuxième jeu.
