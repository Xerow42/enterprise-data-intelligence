# Publication locale avec PySpark

Un lot représente une photographie des fichiers d’entrée. Bronze conserve les deux CSV de ventes, les rapports Markdown et, pour la démonstration BI, les cinq CSV produits, magasins, affectations, retours et stock. Le manifeste enregistre l’empreinte SHA-256 de chaque copie et la version des règles. Modifier un fichier ou la version produit un autre identifiant de lot.

Silver contient les commandes acceptées et leurs lignes typées. Gold contient les ventes par mois calendaire. Les tables de qualité conservent les lignes rejetées, leur contenu initial et leur motif. Les sommes utilisent des décimaux. Avant publication, le pipeline vérifie que le nombre de lignes d’entrée est égal aux lignes acceptées plus les lignes rejetées, pour chaque fichier de ventes.

Un seul processus publie à la fois. Il prépare le lot dans un répertoire temporaire sur le même disque puis le renomme après validation. Les lecteurs voient un lot complet. Un rejeu identique vérifie le manifeste et la présence des fichiers attendus, puis restitue le lot existant. Les empreintes identifient les entrées. Le rejeu ne recalcule pas l’intégrité de chaque Parquet.

Sous Linux, Spark produit le Parquet natif. Sous Windows, PyArrow écrit le même schéma par groupes de 2 048 lignes pour les configurations dépourvues des composants Hadoop natifs. Spark effectue les transformations sur les deux systèmes.

L’API lit le manifeste publié le plus récent. `GET /health` expose sa version et sa date, `GET /kpis?month=2026-02` lit Gold. `GET /reports/search?q=réserve` recherche un passage. `POST /chat` vérifie la citation choisie par le modèle. L’URL de la citation contient l’identifiant du lot et reste vérifiable après une publication ultérieure.
