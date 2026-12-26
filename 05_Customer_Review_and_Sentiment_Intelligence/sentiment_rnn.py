"""Vanilla recurrent sentiment classifier and its batch format."""

import torch
from torch import nn
from torch.nn.utils.rnn import pad_sequence

from imdb_text import PAD_ID


def pad_reviews(sequences):
    """Pad on the right and return the length of each nonempty sequence."""
    lengths = torch.tensor([len(sequence) for sequence in sequences], dtype=torch.long)
    return pad_sequence(sequences, batch_first=True, padding_value=PAD_ID), lengths


class VanillaRNN(nn.Module):
    """Predict a positive-sentiment logit from the last real token state."""

    def __init__(self, vocab_size, embedding_dim, hidden_size):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embedding_dim, padding_idx=PAD_ID)
        self.rnn = nn.RNN(embedding_dim, hidden_size, batch_first=True, nonlinearity="tanh")
        self.output = nn.Linear(hidden_size, 1)

    def forward(self, ids, lengths):
        states, _ = self.rnn(self.embedding(ids))
        last = states[torch.arange(ids.size(0), device=ids.device), lengths.to(ids.device) - 1]
        return self.output(last).squeeze(-1)


class ReviewLSTM(nn.Module):
    """Predict sentiment at the last real token with a single forward LSTM."""

    def __init__(self, vocab_size, embedding_dim, hidden_size):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embedding_dim, padding_idx=PAD_ID)
        self.rnn = nn.LSTM(embedding_dim, hidden_size, batch_first=True)
        self.output = nn.Linear(hidden_size, 1)

    def forward(self, ids, lengths):
        states, _ = self.rnn(self.embedding(ids))
        last = states[torch.arange(ids.size(0), device=ids.device), lengths.to(ids.device) - 1]
        return self.output(last).squeeze(-1)
