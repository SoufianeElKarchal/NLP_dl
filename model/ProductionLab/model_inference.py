"""Chargement du meilleur checkpoint et génération à partir du texte seul."""
import pickle

import torch

from architecture import Seq2Seq
from model_data import load_resources, source_tensors
from preprocessing import VERSION, preprocess


class Summarizer:
    def __init__(self, data_dir, checkpoint):
        self.vocab, self.embeddings, fingerprints = load_resources(data_dir)
        try:
            saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
        except (EOFError, pickle.UnpicklingError, RuntimeError) as error:
            raise ValueError("Checkpoint illisible.") from error
        if not isinstance(saved, dict) or saved.get("format_version") != 1:
            raise ValueError("Checkpoint ancien ou incompatible (métadonnées manquantes).")
        if saved["fingerprints"] != fingerprints:
            raise ValueError("Le vocabulaire ou les embeddings diffèrent de ceux de l'entraînement.")
        if saved["preprocessing"] != VERSION:
            raise ValueError("Version du preprocessing incompatible.")
        self.lexicon = saved["entity_lexicon"]
        if not isinstance(self.lexicon, list) or not all(isinstance(p, str) and p.split() for p in self.lexicon):
            raise ValueError("Lexique du preprocessing invalide.")
        self.id_to_word = {index: word for word, index in self.vocab.items()}
        self.max_length = saved["config"]["max_generation"]
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = Seq2Seq(saved["config"], self.embeddings, self.vocab["<PAD>"])
        self.model.load_state_dict(saved["weights"], strict=True)
        self.model.to(self.device)
        self.model.eval()

    @torch.no_grad()
    def predict(self, text):
        features = preprocess(text, self.lexicon)
        tensors = source_tensors(features, self.vocab, self.embeddings)
        batch = {}
        for key, tensor in tensors.items():
            batch[key] = tensor.unsqueeze(0).to(self.device)
            batch[key + "_lengths"] = torch.tensor([len(tensor)])
        H, kv, nev, hidden, cell = self.model.encode(batch)
        token = torch.tensor([self.vocab["<SOS>"]], device=self.device)
        words, attention = [], []
        for step in range(self.max_length):
            logits, hidden, cell, weights = self.model.decoder(
                self.model.embedding(token), hidden, cell, H, kv, nev, batch["text_lengths"])
            logits[:, self.vocab["<SOS>"]] = float("-inf")
            logits[:, self.vocab["<PAD>"]] = float("-inf")
            token = logits.argmax(dim=1)
            if token.item() == self.vocab["<EOS>"]:
                break
            words.append(self.id_to_word[token.item()])
            attention.append(weights[0].cpu().tolist())
        return " ".join(words), features["text_tokens"], attention

    def summarize(self, text):
        summary, _, _ = self.predict(text)
        return summary
