import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence


class BiLSTM_text(nn.Module):
    def __init__(self, input_size, hidden_size):
        super().__init__()
        self.bilstm = nn.LSTM(input_size, hidden_size, batch_first=True, bidirectional=True)

    def forward(self, text, lengths):
        packed = pack_padded_sequence(text, lengths.cpu(), batch_first=True, enforce_sorted=False)
        output, (hidden, cell) = self.bilstm(packed)
        H, _ = pad_packed_sequence(output, batch_first=True, total_length=text.size(1))
        return H, hidden, cell


class BiLSTM_keywords(nn.Module):
    def __init__(self, input_size, hidden_size):
        super().__init__()
        self.bilstm = nn.LSTM(input_size, hidden_size, batch_first=True, bidirectional=True)

    def forward(self, sequence, lengths):
        packed = pack_padded_sequence(sequence, lengths.cpu(), batch_first=True, enforce_sorted=False)
        _, (hidden, _) = self.bilstm(packed)
        return torch.cat((hidden[0], hidden[1]), dim=1)


class BiLSTM_ner(BiLSTM_keywords):
    """Même calcul que les mots-clés. Chaque instance possède ses propres poids."""


class GlobalAttention(nn.Module):
    def __init__(self, encoder_size, decoder_size, attention_size):
        super().__init__()
        self.Wh = nn.Linear(encoder_size, attention_size, bias=False)
        self.Wk = nn.Linear(encoder_size, attention_size, bias=False)
        self.Wn = nn.Linear(encoder_size, attention_size, bias=False)
        self.Ws = nn.Linear(decoder_size, attention_size, bias=False)
        self.v = nn.Linear(attention_size, 1, bias=False)

    def forward(self, H, kv, nev, st, lengths):
        h = self.Wh(H)
        k = self.Wk(kv).unsqueeze(1)
        n = self.Wn(nev).unsqueeze(1)
        s = self.Ws(st).unsqueeze(1)
        scores = self.v(torch.tanh(h + k + n + s)).squeeze(-1)

        positions = torch.arange(H.size(1), device=H.device)
        mask = positions.unsqueeze(0) < lengths.to(H.device).unsqueeze(1)
        scores = scores.masked_fill(~mask, float("-inf"))
        weights = torch.softmax(scores, dim=1)
        context = torch.bmm(weights.unsqueeze(1), H).squeeze(1)
        return context, weights


class LSTMDecoder(nn.Module):
    def __init__(self, input_size, hidden_size, encoder_size, attention_size, vocab_size, dropout):
        super().__init__()
        self.lstm = nn.LSTM(input_size, hidden_size, batch_first=True)
        self.attention = GlobalAttention(encoder_size, hidden_size, attention_size)
        # Le dropout entre couches LSTM serait inactif avec une seule couche.
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_size + 3 * encoder_size, vocab_size)

    def forward(self, word, hidden, cell, H, kv, nev, lengths):
        output, (hidden, cell) = self.lstm(word.unsqueeze(1), (hidden, cell))
        st = output.squeeze(1)
        context, weights = self.attention(H, kv, nev, st, lengths)
        combined = torch.cat((st, kv, nev, context), dim=1)
        logits = self.fc(self.dropout(combined))
        return logits, hidden, cell, weights


class Seq2Seq(nn.Module):
    def __init__(self, config, embeddings, pad_id):
        super().__init__()
        vocab_size, input_size = embeddings.shape
        hidden_size = config["hidden_size"]
        encoder_size = 2 * hidden_size
        if config["decoder_size"] != encoder_size:
            raise ValueError("La concaténation des deux directions impose decoder_size = 2 × hidden_size.")
        self.encoder_text = BiLSTM_text(input_size, hidden_size)
        self.encoder_keywords = BiLSTM_keywords(input_size, hidden_size)
        self.encoder_ner = BiLSTM_ner(input_size, hidden_size)
        self.decoder = LSTMDecoder(input_size, config["decoder_size"], encoder_size,
                                   config["attention_size"], vocab_size, config["dropout"])
        self.embedding = nn.Embedding.from_pretrained(embeddings, freeze=True, padding_idx=pad_id)

    def encode(self, batch):
        H, h, c = self.encoder_text(batch["text"], batch["text_lengths"])
        kv = self.encoder_keywords(batch["keywords"], batch["keywords_lengths"])
        nev = self.encoder_ner(batch["ner"], batch["ner_lengths"])
        hidden = torch.cat((h[0], h[1]), dim=1).unsqueeze(0)
        cell = torch.cat((c[0], c[1]), dim=1).unsqueeze(0)
        return H, kv, nev, hidden, cell

    def forward(self, batch, teacher_forcing_ratio=1.0):
        H, kv, nev, hidden, cell = self.encode(batch)
        target = batch["target"]
        token = target[:, 0]  # SOS
        outputs = []
        for step in range(1, target.size(1)):
            logits, hidden, cell, _ = self.decoder(
                self.embedding(token), hidden, cell, H, kv, nev, batch["text_lengths"])
            outputs.append(logits)
            if teacher_forcing_ratio == 1 or torch.rand(()).item() < teacher_forcing_ratio:
                token = target[:, step]
            else:
                token = logits.argmax(dim=1)
        return torch.stack(outputs, dim=1)
