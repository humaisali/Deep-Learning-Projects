"""Recurrent sentiment classifiers and their shared batch format."""

import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_sequence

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


class BidirectionalReviewLSTM(nn.Module):
    """Classify a review from the two final states over its real tokens."""

    def __init__(self, vocab_size, embedding_dim, hidden_size_per_direction):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embedding_dim, padding_idx=PAD_ID)
        self.rnn = nn.LSTM(embedding_dim, hidden_size_per_direction, batch_first=True, bidirectional=True)
        self.output = nn.Linear(2 * hidden_size_per_direction, 1)

    def forward(self, ids, lengths):
        packed = pack_padded_sequence(
            self.embedding(ids), lengths.cpu(), batch_first=True, enforce_sorted=False
        )
        _, (hidden, _) = self.rnn(packed)
        return self.output(torch.cat((hidden[0], hidden[1]), dim=1)).squeeze(-1)


class ReviewGRU(nn.Module):
    """Predict sentiment at the last real token with a single forward GRU."""

    def __init__(self, vocab_size, embedding_dim, hidden_size):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embedding_dim, padding_idx=PAD_ID)
        self.rnn = nn.GRU(embedding_dim, hidden_size, batch_first=True)
        self.output = nn.Linear(hidden_size, 1)

    def forward(self, ids, lengths):
        states, _ = self.rnn(self.embedding(ids))
        last = states[torch.arange(ids.size(0), device=ids.device), lengths.to(ids.device) - 1]
        return self.output(last).squeeze(-1)
