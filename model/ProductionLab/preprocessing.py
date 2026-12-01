"""Préparation temporaire commune au notebook et au service FastAPI."""
import re
import unicodedata
from collections import Counter

VERSION = "source-lexique-v1"
MAX_TEXT = 600
MAX_AUX = 10
MAX_SUMMARY = 15


def clean_text(text):
    text = unicodedata.normalize("NFC", text).replace("ـ", "")
    # Retirer les voyelles courtes, conserver les lettres comme أ et إ.
    return re.sub(r"[\u064b-\u0652\u0670]", "", text)


def tokenize(text):
    return re.findall(r"[^\W_]+", clean_text(text), flags=re.UNICODE)


def extract_keywords(tokens):
    counts = Counter(tokens)
    return [word for word in counts if counts[word] > 3]


def build_entity_lexicon(train_rows):
    """Garder une annotation du train seulement si la phrase figure dans sa source."""
    lexicon = set()
    for row in train_rows:
        source = " " + " ".join(tokenize(row["source_text"])) + " "
        for entity in row["named_entities"]:
            phrase = " ".join(tokenize(entity))
            if phrase and " " + phrase + " " in source:
                lexicon.add(phrase)
    return sorted(lexicon)


def extract_named_entities(text, lexicon=()):
    # Repérage par lexique du train. Une expression longue est prioritaire.
    words = tokenize(text)[:MAX_TEXT]
    entities = []
    position = 0
    phrases = sorted(lexicon, key=lambda phrase: len(phrase.split()), reverse=True)
    while position < len(words):
        for phrase in phrases:
            tokens = phrase.split()
            if words[position:position + len(tokens)] == tokens:
                entities.append(phrase)
                position += len(tokens)
                break
        else:
            position += 1
    return entities


def preprocess(text, lexicon=()):
    tokens = tokenize(text)[:MAX_TEXT]
    if not tokens:
        raise ValueError("Le texte doit contenir au moins un mot.")
    return {
        "text_tokens": tokens,
        "keyword_tokens": extract_keywords(tokens)[:MAX_AUX],
        "named_entities": extract_named_entities(text, lexicon),
    }
