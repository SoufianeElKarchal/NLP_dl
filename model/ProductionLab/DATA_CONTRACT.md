# Données du modèle de résumé arabe

Mohamed fournit un dossier contenant `train.csv`, `validation.csv`, `test.csv`, `vocabulary.json` et `embeddings.npy`. Le notebook lit par défaut `model/mockups`. Son point d’entrée est `model/ProductionLab/BiLSTM_art.ipynb`.

## Format des exemples

Les CSV sont en UTF-8, avec en-tête. Une ligne représente un document.

| Colonne | Contenu |
|---|---|
| `document_id` | Identifiant unique, stable dans les exports |
| `source_text` | Texte source arabe complet |
| `reference_summary` | Résumé humain original, conservé pour ROUGE |
| `text_tokens` | Tableau JSON des tokens de la source, dans l’ordre |
| `keyword_tokens` | Tableau JSON des mots-clés tirés de cette source |
| `named_entities` | Tableau JSON des mentions de cette source, par exemple `["محمد السادس", "الرباط"]` |

Utiliser `[]` pour une liste vide. Le lecteur utilise le format CSV standard pour les guillemets des tableaux JSON. Une source ou une référence sans mot empêche le chargement. Regrouper les reformulations du même événement dans une seule partition. Pour les données réelles, fournir aussi l’identifiant d’événement ou la méthode de regroupement pour vérifier cette séparation.

## Indices et embeddings

Le JSON associe chaque mot à un entier unique entre 0 et V−1. Dans les mockups, PAD = 0, UNK = 1, SOS = 2 et EOS = 3, avec les clés littérales `<PAD>`, `<UNK>`, `<SOS>`, `<EOS>`. Le code lit ces quatre indices dans le fichier. La ligne `i` de la matrice correspond au mot d’indice `i`. Livrer les deux fichiers ensemble, avec un manifeste d’empreintes et la provenance des vecteurs.

La matrice NumPy est en float32, de forme (V, 300). La ligne PAD est mise à zéro en mémoire. Les vecteurs sont fixes, y compris pour l’embedding du décodeur. Construire le vocabulaire sur le train. Une vérification sur les mockups retrouve exactement les mots du train (sources et références), plus les quatre symboles spéciaux.

## Préparation temporaire

Le chargeur vérifie le format des trois listes CSV. Pour préparer les trois entrées effectives du modèle, il repart du texte source brut comme l’API. Le résumé de référence intervient dans la cible et dans l’évaluation.

- La tokenisation Unicode conserve les lettres et les chiffres, retire la ponctuation, le tatweel et les voyelles courtes. Elle conserve les formes de hamza.
- La source est limitée aux 600 premiers tokens. Un mot devient mot-clé après quatre occurrences dans cette fenêtre. Les mots-clés distincts gardent leur ordre de première apparition, avec un maximum de dix.
- Les mots-clés fournis ont été produits avec une autre règle. Dans `doc_002`, la liste contient même `الاستثمار` alors que la source contient `للاستثمار`. Le chargeur recalcule tous les mots-clés en mémoire. Sur les sources courtes des mockups, cette branche reçoit systématiquement UNK.
- Farasa est absent du venv. Un lexique temporaire est construit une fois sur les annotations du train. Une expression entre dans le lexique si tous ses mots figurent ensemble dans la source annotée. Les 32 expressions du train mock sont sauvegardées dans le checkpoint. Pour chaque nouveau texte, la recherche avance de gauche à droite et retient la mention exacte la plus longue à chaque position. Un nom inédit peut donc être manqué. Ce repérage par lexique devra être remplacé par le NER de Mohamed.
- Chaque mention multi-mot est découpée en mots pour l’encodeur NER, dans la limite totale de dix mots. Un token inconnu utilise UNK. Une liste auxiliaire vide donne un seul pas UNK avant le padding, aussi en inférence.
- Pour l’apprentissage, la cible est `SOS + les 15 premiers mots du résumé + EOS`. Le décodage greedy part de SOS, bloque PAD/SOS, puis s’arrête à EOS ou après 15 prédictions. ROUGE compare la génération à la référence originale entière, y compris ses mots hors vocabulaire.

## Un batch

| Champ | Forme | Type |
|---|---|---|
| `text`, `keywords`, `ner` | (B, longueur maximale de cette entrée dans le lot, 300) | float32 |
| `target` | (B, longueur maximale de cible du lot) | torch.long |
| `text_lengths`, `keywords_lengths`, `ner_lengths`, `target_lengths` | (B,) | torch.long sur CPU |
| `document_id`, `source_text`, `reference_summary` | B chaînes par champ | listes Python |

Les longueurs comptent les pas effectifs avant padding, dont le pas UNK d’une entrée auxiliaire vide. Le padding est calculé indépendamment avec `pad_sequence` pour chaque entrée (zéros) et pour la cible (indice PAD). Seul le chargeur du train mélange les documents.

## Passer au corpus définitif

1. Déposer les cinq fichiers dans un nouveau dossier, par exemple `data/final`. Fournir les vrais vecteurs AraVec alignés, le manifeste et le détail des partitions.
2. Livrer la préparation utilisée pour les annotations et pour un nouveau texte brut, avec sa version, les ressources Farasa et un exemple de sortie vérifié. Intégrer cette logique dans `preprocessing.py`, adapter la construction du lexique temporaire si nécessaire, et changer `VERSION`. Comparer les trois séquences obtenues à partir d’un texte brut avec les annotations livrées.
3. À la racine du projet, exécuter les commandes ci-dessous avec le venv actuel. Dans VS Code, on peut aussi sélectionner ce venv puis **Restart Kernel → Run All**. Sur le corpus réel, figer les choix sur la validation avant d’exécuter la section 21 sur le test.
4. Chaque exécution crée un sous-dossier dans `model/results_junior`. Le checkpoint contient la configuration, les poids, les empreintes du vocabulaire et de la matrice, la version du preprocessing et le lexique. Après export, `current_run.txt` donne le nom de l’exécution à servir. Pour déployer, utiliser les mêmes fichiers et redémarrer FastAPI.

```powershell
# Pour passer au nouveau corpus uniquement
$env:SUMMARY_DATA_DIR = (Resolve-Path .\data\final).Path

# Depuis la racine du projet
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\jupyter-execute.exe --inplace model/ProductionLab/BiLSTM_art.ipynb
```

## Comparaison avec l’article

Les trois BiLSTM sont parallèles et ont des paramètres indépendants. Le décodeur est un LSTM unidirectionnel à une couche. Dans cette implémentation, les deux états finaux du BiLSTM texte sont concaténés pour initialiser respectivement le caché et la cellule. Au premier pas, seul l’embedding de SOS entre dans le LSTM. Le contexte d’attention calculé à partir de ce premier état contribue aux logits. Les auteurs décrivent un contexte fourni dès l’entrée du premier pas. Le dropout de 0,3 porte sur la concaténation avant la projection finale.

Le corpus est synthétique, les embeddings du mock sont aléatoires et le NER est un lexique temporaire. L’évaluation présente les ROUGE lexicaux 1, 2 et L. Les variantes arabes NOORDER, STEM et CONTEXT et la comparaison des expériences sur corpus réel restent à réaliser. [Suleiman et Awajan, Knowledge-Based Systems, 2022](https://www.sciencedirect.com/science/article/pii/S0950705121010005)

## GPU du poste de démonstration

Le pilote NVIDIA 596.98 détecte la RTX PRO 1000 Blackwell Laptop et annonce CUDA 13.2. Le venv utilise Python 3.14.10 et PyTorch 2.15.0+cpu. La vérification donne `torch.cuda.is_available() == False` et `torch.version.cuda == None`. L’entraînement livré a donc tourné sur CPU.

Pour activer le GPU ultérieurement, fermer le noyau du notebook et le serveur puis lancer les commandes suivantes à la racine du projet. La première installe la variante CUDA 13.2 de la même version de PyTorch. Cette roue Windows pour CPython 3.14 figure dans [l’index officiel PyTorch](https://download.pytorch.org/whl/cu132/torch/).

```powershell
.\.venv\Scripts\python.exe -m pip install "torch==2.15.0+cu132" --index-url https://download.pytorch.org/whl/cu132
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
```
