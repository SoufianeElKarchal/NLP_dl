import csv
import hashlib
import json

import numpy as np
import torch
from torch.nn.utils.rnn import pad_sequence
from torch.utils.data import Dataset

from preprocessing import MAX_AUX, MAX_SUMMARY, preprocess, tokenize


def load_resources(folder):
    with (folder / "vocabulary.json").open(encoding="utf-8-sig") as file:
        vocab = json.load(file)
    for token in ("<PAD>", "<UNK>", "<SOS>", "<EOS>"):
        if token not in vocab:
            raise ValueError(f"Token spécial manquant : {token}")
    if any(type(index) is not int for index in vocab.values()):
        raise ValueError("Les indices du vocabulaire doivent être entiers.")
    if sorted(vocab.values()) != list(range(len(vocab))):
        raise ValueError("Les indices doivent couvrir toutes les lignes, une seule fois.")

    matrix = np.load(folder / "embeddings.npy", allow_pickle=False)
    if matrix.dtype != np.float32 or matrix.shape != (len(vocab), 300):
        raise ValueError("Embeddings attendus en float32 de forme (vocabulaire, 300).")
    if not np.isfinite(matrix).all():
        raise ValueError("Valeurs non finies dans les embeddings.")
    # Deux fichiers de même taille peuvent avoir des mots ou des vecteurs différents.
    mapping = json.dumps(vocab, sort_keys=True).encode("utf-8")
    fingerprints = {
        "vocabulary": hashlib.sha256(mapping).hexdigest(),
        "embeddings": hashlib.sha256(matrix.tobytes()).hexdigest(),
    }
    matrix[vocab["<PAD>"]] = 0
    return vocab, torch.from_numpy(matrix), fingerprints


def read_rows(path):
    rows = []
    list_columns = ["text_tokens", "keyword_tokens", "named_entities"]
    required = {"document_id", "source_text", "reference_summary", *list_columns}
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Colonnes absentes dans {path.name}")
        for row in reader:
            for key in list_columns:
                values = json.loads(row[key] or "[]")
                if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                    raise ValueError(f"{row['document_id']} : liste JSON attendue pour {key}")
                row[key] = values
            if not row["document_id"] or not tokenize(row["source_text"]) or not tokenize(row["reference_summary"]):
                raise ValueError(f"Document, source ou référence vide dans {path.name}")
            rows.append(row)
    if not rows:
        raise ValueError(f"Partition vide : {path.name}")
    return rows


def check_splits(*splits):
    seen_ids, seen_sources, seen_events = set(), set(), set()
    for rows in splits:
        ids = {row["document_id"] for row in rows}
        sources = {tuple(tokenize(row["source_text"])) for row in rows}
        # Les deux formulations mock_XX_YY_1 et _2 décrivent le même événement.
        events = {key.rsplit("_", 1)[0] for key in ids if key.startswith("mock_")}
        if len(ids) != len(rows) or seen_ids & ids or seen_sources & sources or seen_events & events:
            raise ValueError("Identifiant répété ou document/événement commun entre partitions.")
        seen_ids.update(ids)
        seen_sources.update(sources)
        seen_events.update(events)


def source_tensors(features, vocab, embeddings):
    entity_words = []
    for phrase in features["named_entities"]:
        entity_words.extend(tokenize(phrase))
    sequences = {
        "text": features["text_tokens"],
        "keywords": features["keyword_tokens"],
        "ner": entity_words[:MAX_AUX],
    }
    tensors = {}
    for name, words in sequences.items():
        # Un pas UNK permet de passer une séquence auxiliaire vide au BiLSTM.
        indices = [vocab.get(word, vocab["<UNK>"]) for word in words]
        if not indices:
            indices = [vocab["<UNK>"]]
        tensors[name] = embeddings[indices]
    return tensors


class SummaryDataset(Dataset):
    def __init__(self, rows, vocab, embeddings, lexicon):
        self.rows = rows
        self.vocab = vocab
        self.embeddings = embeddings
        self.lexicon = lexicon

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        features = preprocess(row["source_text"], self.lexicon)
        item = source_tensors(features, self.vocab, self.embeddings)
        words = tokenize(row["reference_summary"])[:MAX_SUMMARY]
        ids = [self.vocab.get(word, self.vocab["<UNK>"]) for word in words]
        item["target"] = torch.tensor([self.vocab["<SOS>"], *ids, self.vocab["<EOS>"]])
        for key in ["document_id", "source_text", "reference_summary"]:
            item[key] = row[key]
        return item


def collate_fn(items, pad_id):
    batch = {}
    for key in ["text", "keywords", "ner", "target"]:
        sequences = [item[key] for item in items]
        lengths = [len(sequence) for sequence in sequences]
        batch[key + "_lengths"] = torch.tensor(lengths, dtype=torch.long)
        padding = pad_id if key == "target" else 0.0
        batch[key] = pad_sequence(sequences, batch_first=True, padding_value=padding)
    for key in ["document_id", "source_text", "reference_summary"]:
        batch[key] = [item[key] for item in items]
    return batch


def to_device(batch, device):
    for key in ["text", "keywords", "ner", "target"]:
        batch[key] = batch[key].to(device)
    return batch
