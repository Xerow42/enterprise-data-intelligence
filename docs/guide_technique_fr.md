# Reconstruire Northstar Retail

Deux demandes métier structurent le projet. Un responsable veut suivre les ventes mensuelles avant remboursement. Un collaborateur veut retrouver la procédure écrite qui répond à une question. Les montants sont calculés par Spark. Les réponses documentaires citent les rapports du batch publié.

## Partir de deux fichiers

Ouvrir `data/sample/orders.csv` et `order_items.csv` dans le même dossier. Une commande porte une date, et chaque ligne porte une quantité, un prix unitaire et une remise totale de ligne. Pour janvier, deux unités à 20 € avec 5 € de remise et une unité à 15 € donnent 50 €. Pour février, trois unités à 10 € donnent 30 €. Ces chiffres sont les résultats attendus avant d’écrire le code.

## Suivre un batch

| Étape | Code à lire | Ce qui se passe |
|---|---|---|
| Bronze | `src/pipeline.py`, fonction `copy_inputs` | Copie des CSV, référentiels, procédures et catalogue de questions. Les empreintes des fichiers et la version des règles identifient le batch. |
| Silver | `src/etl/monthly_sales.py` | Conversion des types, vérification des clés et des montants, rejet des lignes orphelines. Les enregistrements rejetés gardent un motif. Les lignes acceptées sont jointes aux commandes. |
| Gold | `monthly_totals` | Agrégation par année et mois. Le montant net est le brut moins les remises, avant remboursement. |
| Publication | `publish` dans `src/pipeline.py` | Construction dans un dossier temporaire, rapprochement des nombres de lignes, écriture du manifeste puis renommage. Un rejeu identique réutilise le batch après contrôle de ses empreintes. |
| Web | `src/api.py` et `frontend/app.jsx` | FastAPI lit le Parquet Gold du batch publié. React appelle l’API et affiche les KPI. |

Sur Linux, Spark produit un fichier Parquet par petite table locale. Sous Windows, PyArrow écrit par groupes de 2 048 lignes pour contourner la dépendance de l’écriture Spark aux utilitaires Hadoop natifs. Le contrat de lecture est identique. Pour de grands volumes, produire une seule partie par table limiterait le débit.

## Comprendre le modèle Power BI

Le modèle contient trois tables de faits. Sales a une ligne par article commandé, Returns une ligne par retour et Inventory une ligne par observation de stock, magasin et produit. Product, Store et Calendar filtrent les faits. Publication conserve les informations de qualité du batch. L’agrégat mensuel du dashboard ne permet pas de retrouver le détail produit.

Le projet PBIP contient un échantillon embarqué. Les quatre pages et dix mesures sont éditables. Une actualisation dans Desktop relit les données embarquées. Pour utiliser un autre batch, suivre la procédure d’export dans [le guide du rapport](retail_reporting.md). Le total de contrôle sur les deux mois est de 80 € nets avant remboursement.

## Comprendre les réponses documentaires

1. L’API sélectionne les rapports Markdown du batch. Les titres de niveau deux délimitent les passages.
2. En mode Ollama, le moteur classe les passages par nombre de mots significatifs distincts en commun avec la question. Il envoie au plus quatre passages à Qwen2.5. Toute question suit ce chemin, y compris une formulation déjà connue.
3. Le modèle renvoie un index et une citation. Le serveur vérifie l’index, la présence littérale de la citation et certaines contraintes de la question. Une réponse acceptée donne le document, la section et une URL liée au batch.
4. Si les preuves sont insuffisantes, l’API s’abstient. Si le service Ollama est indisponible, elle le signale et la recherche par mots-clés reste accessible. Une citation présente dans un document peut quand même répondre à une autre question. Les jeux d’évaluation mesurent ce risque.
5. Avec le modèle désactivé, le mode hors ligne utilise uniquement les formulations revues du catalogue. La CLI de consultation du catalogue utilise aussi ce mode.

## Exécuter sur Windows

Télécharger la branche de la PR et extraire l’archive. Installer Python 3.12, Java 17 et Node.js 22 ou ultérieur. Dans le dossier extrait, lancer `Lancer-Northstar.cmd`. Pour activer Qwen, démarrer Ollama, puis exécuter dans PowerShell :

```powershell
ollama pull qwen2.5:1.5b
$env:NORTHSTAR_OLLAMA_MODEL = "qwen2.5:1.5b"
.\Lancer-Northstar.cmd
```

Vérifier janvier et février sur le dashboard. Poser « Qui vérifie la réserve à Lille ? », ouvrir la source et lire le passage. Tester aussi une question hors périmètre. Pour contrôler le rapport interactif, ouvrir `powerbi/Northstar.pbip` avec ses deux dossiers voisins, actualiser et vérifier les sélections décrites dans le guide du rapport. Le test du lanceur sur un runner Windows couvre le démarrage sans ouverture du navigateur. Le rendu Desktop et l’exécution sur le poste personnel se vérifient séparément.

## Rederive

Sur une feuille vierge, redessiner les deux parcours en deux minutes. Recalculer les 50 € de janvier à la main. Depuis les CSV, écrire la jointure et l’agrégation, puis injecter une ligne orpheline. Prévoir le résultat et le rejet avant d’exécuter. Rejouer le même lot et vérifier son identifiant. Reconstituer enfin la réponse documentaire et son lien jusqu’au rapport brut. Chaque fois, comparer sa solution au code après sa propre tentative.
