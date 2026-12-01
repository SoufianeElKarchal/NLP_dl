# Mockups de livraison — Résumé automatique de textes arabes

## Attention : données synthétiques, non issues du corpus final

Ce paquet imite **exactement la forme des cinq livrables** convenus pour la partie préparation des données.
Il est destiné à tester les entrées, le chargement CSV/JSON/NumPy, le pipeline encodeur–décodeur et l'entraînement de démonstration.
**Il ne prouve aucune capacité de généralisation** à de vrais articles de presse.

## Où placer les fichiers

Décompresser le ZIP **à la racine de NLP_dl/** : `data/mockups/` sera alors créé.
Le dossier `data/final/` recevra ensuite les fichiers réels produits par Mohamed, sans modifier les noms ni les structures.

## Fichiers livrés

- `train.csv` : 145 exemples (dont `doc_001` fourni par l'utilisateur).
- `validation.csv` : 25 exemples (dont `doc_002` fourni par l'utilisateur).
- `test.csv` : 24 exemples **gelés**. Ne pas les ouvrir pour choisir des paramètres ou ajuster le modèle.
- `vocabulary.json` : dictionnaire `token -> id`, construit **uniquement à partir du train** (source + résumé).
- `embeddings.npy` : matrice NumPy `float32` de dimension `[taille_vocabulaire, 300]`, dans l'ordre de `vocabulary.json`.

## Contrat CSV

Colonnes dans cet ordre :
`document_id,source_text,reference_summary,text_tokens,keyword_tokens,named_entities`.

Les champs `text_tokens`, `keyword_tokens`, `named_entities` contiennent **des tableaux JSON encodés dans des cellules CSV**.
`text_tokens` couvre tous les tokens nettoyés de `source_text` (pas une liste tronquée).
`reference_summary` est une chaîne arabe normale ; sa tokenisation est à effectuer par la pipeline de modèle.
Limites de contrat : source ≤ 600 tokens, résumé ≤ 15 tokens.

## Séparation et fuite

- Le jeu synthétique contient 96 événements artificiels, chacun décrit par 2 formulations.
- Toutes les formulations d'un même événement restent dans la même partition.
- Répartition des 96 événements : 72 train / 12 validation / 12 test.
- `doc_001` et `doc_002` sont des exemples indépendants ajoutés aux partitions train et validation.
- Le vocabulaire et les fréquences utilisées par le générateur fictif des mots-clés sont calculés sur **train seulement**.
- Les règles de nettoyage (suppression de ponctuation et de diacritiques) sont déterministes.

## Réserves importantes

1. `embeddings.npy` contient des **valeurs simulées, tirées aléatoirement avec seed 41**. Ce ne sont PAS des vecteurs AraVec préentraînés. Mohamed devra remplacer ce fichier par ses vrais vecteurs AraVec de dimension 300 et conserver l'alignement des lignes avec le vocabulaire.
2. Les entités nommées des événements synthétiques ont été renseignées à partir de gabarits. Elles ne viennent pas de Farasa. Les deux exemples d'origine conservent les listes d'entités fournies.
3. Les mots-clés des événements synthétiques sont des valeurs illustratives obtenues par une heuristique simple sur les fréquences du train (fréquence > 3, stopwords exclus, au plus 6 termes). Les deux exemples fournis conservent leurs mots-clés d'origine.
4. Les articles synthétiques sont des scénarios fictifs, sans prétention de rapporter des faits réels.
5. La comparaison finale RNN / GRU / LSTM devra se faire sur les véritables données, et le test réel ne devra être utilisé qu'une fois le protocole figé.

## Tokens spéciaux

`<PAD>: 0` · `<UNK>: 1` · `<SOS>: 2` · `<EOS>: 3`.

## Vérification du contenu

`manifest.json` contient les comptes, dimensions et empreintes SHA-256 des cinq livrables.
