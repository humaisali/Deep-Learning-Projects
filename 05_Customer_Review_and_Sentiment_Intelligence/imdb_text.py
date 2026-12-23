"""Session 01 text processing, shared by training and inference notebooks."""

import html
import re
import unicodedata

BREAK = re.compile(r"<br\s*/?\s*>", re.IGNORECASE)
TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)*|[^\w\s]", re.UNICODE)
PAD_ID = 0
UNK_ID = 1


def tokenize(text):
    """Lowercase words, keep internal apostrophes and separate punctuation."""
    text = unicodedata.normalize("NFKC", html.unescape(text))
    text = BREAK.sub(" ", text).replace("’", "'").casefold()
    return TOKEN.findall(text)


def encode(tokens, vocabulary, cap):
    """Keep the leading token window and map unseen tokens to the unknown ID."""
    return [vocabulary.get(token, UNK_ID) for token in tokens[:cap]]


def tokenize_window(text, cap):
    """Return the leading tokens before feature extraction."""
    return tokenize(text)[:cap]
