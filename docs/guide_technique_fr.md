# Refaire la démonstration Northstar

1. Installer Python 3.12, Java 17, Node.js 22 et Ollama. Depuis la racine du dépôt, suivre le [démarrage](../README.md#lancer-la-démonstration).
2. Publier avec `python -m src.pipeline`. Ouvrir le manifeste dans le répertoire indiqué par `directory`. Comparer les compteurs d’entrée, de Silver et des rejets. Relancer la commande et vérifier le même lot et la même date.
3. Dans le tableau de bord, naviguer de janvier à février. Recalculer les 50 € et les 30 € à partir des prix, quantités et remises du [dictionnaire](data_dictionary.md).
4. Lancer Ollama avec Qwen2.5 1.5B installé. Poser la question sur la réserve de Lille, ouvrir la citation et retrouver les mots dans la section du document. Changer la ville pour Paris et observer l’abstention.
5. Ouvrir le projet Power BI dans Desktop et manipuler les filtres suivant le [guide des quatre pages](retail_reporting.md). Pour reconstruire le modèle depuis un lot, utiliser son export CSV.
6. Rejouer les tests et les trois séries de questions. Une panne du modèle interrompt l’évaluation. Vérifier les décisions incorrectes dans le [détail](document_evaluation.md).

Pour l’entretien, savoir expliquer pourquoi une remise est soustraite une fois par ligne, comment un rejeu conserve la date de publication, et pourquoi une phrase authentique citant Lille ne constitue pas une preuve pour Paris.
