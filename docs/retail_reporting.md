# Vérifier le rapport Power BI

Ouvrir `powerbi/Northstar.pbip` dans Power BI Desktop pour Windows en conservant à côté les dossiers `Northstar.Report` et `Northstar.SemanticModel`. Si Desktop le demande, activer la prise en charge du format de rapport amélioré PBIR. Choisir **Accueil → Actualiser**. Le projet fourni incorpore les données synthétiques de son lot.

## Modèle en étoile

Le projet utilise désormais TMDL : les mesures DAX se trouvent dans `powerbi/Northstar.SemanticModel/definition/tables/Sales.tmdl`, les relations dans `definition/relationships.tmdl`. Power BI ajoute également deux tables de dates cachées et une relation technique pour la hiérarchie automatique des dates. Les sept tables métier et leurs neuf relations restent inchangées.

Chaque ligne de Sales représente une ligne de vente acceptée. Returns contient un événement de retour rattaché à sa vente. Inventory contient une observation par date, produit et magasin. Product, Store et Calendar filtrent chacune les trois tables de faits, soit neuf relations. Publication reste indépendante des filtres métier pour conserver le nombre de rejets du lot complet.

| Page | Vérification à effectuer |
| --- | --- |
| Executive Overview | Tous filtres effacés, retrouver 85 € bruts, 5 € de remises, 80 € nets avant remboursements, deux commandes, six unités et un panier moyen de 40 €. |
| Regional and Product Performance | Sélectionner Hauts-de-France, Home et le 31 janvier 2026 pour obtenir 35 € et deux unités. Auvergne-Rhône-Alpes, Stationery et le 1er février donnent 30 € et trois unités. |
| Inventory and Returns | Sur toute la période, une unité retournée sur six vendues (16,7 %) et une rupture sur trois observations (33,3 %). Le 31 janvier : 0 % de retours et 50 % de ruptures. Le 1er février : 0 % pour les deux taux. Le 2 février : une unité retournée, taux de retour et de rupture vides (aucune vente ni observation de stock). |
| Data Quality and Freshness | Vérifier le lot, la date UTC et zéro ligne rejetée. |

Les dix mesures DAX sont **Net sales EUR**, **Gross sales EUR**, **Discounts EUR**, **Orders**, **Units sold**, **Average basket EUR**, **Returned units**, **Return rate**, **Stockout rate** et **Rejected rows**. Le taux de retour utilise les dates des événements. Le taux de rupture porte sur les observations effectivement présentes. Les mesures distinguent zéro (activité ou observation présente, aucun événement) et BLANK (absence de dénominateur). Les retours et les ventes sont filtrés selon leurs dates respectives ; le ratio n’est donc pas un suivi de cohorte de commandes.

## Refaire le modèle avec les CSV

Publier les sources avec `python -m src.pipeline`. Copier la valeur `directory` affichée, puis exécuter `python -m src.retail_model CHEMIN_DU_LOT export-bi` avec un dossier de destination neuf. L’export crée sept CSV UTF-8 avec en-têtes. Dans une copie du projet, importer ces tables dans Power Query ou remplacer les sources correspondantes. Conserver les identifiants en texte, les quantités en entiers, les montants en décimaux et les dates en dates. Utiliser les paramètres régionaux anglais pour interpréter le point décimal des CSV. Contrôler les relations, les mesures et les valeurs du tableau avant d’enregistrer. L’actualisation du projet livré relit son instantané intégré.
