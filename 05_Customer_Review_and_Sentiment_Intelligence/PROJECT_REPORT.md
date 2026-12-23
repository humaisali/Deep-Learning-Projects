# Project 05 · Session notes

## Session 01 · How much of a review reaches the model?

I followed one 312-token negative movie review through two possible input windows. At 128 tokens the text breaks in the middle of “hit-man.” At 256 it reaches the reviewer’s compliment about the music and ends on “tunes.” The final 56 tokens return to criticism, including a question about the editing. A model using the longer window can read the compliment and still miss the closing complaint. [Executed notebook](01_Explore_IMDb.ipynb) · [Tokens, IDs and discarded endings](Artifacts/session01_imdb_audit/review_trace.json)

### Which reviews went into each split?

I verified the archive checksum and read all 50,000 labeled reviews. HTML line breaks occurred in 29,200 reviews. Every review retained at least one token after normalization. I found 95 repeated-text groups within the original training set and 193 within the official test set. No normalized group in the original training set had conflicting sentiment labels. [Audit](Artifacts/session01_imdb_audit/audit.json)

| Assignment | Negative | Positive | Total |
|---|---:|---:|---:|
| Fitting | 9,924 | 9,978 | 19,902 |
| Validation | 2,481 | 2,494 | 4,975 |
| Excluded training copies of official test text | 95 | 28 | 123 |
| Official test, reserved for Session 07 | 12,500 | 12,500 | 25,000 |

I kept normalized copies together during the development split. Every eligible fitting group is disjoint from validation and official test groups. The manifest also flags the 123 official test reviews that matched original training text, so I can reproduce the overlap-free benchmark subset in Session 07. [Split manifest](Artifacts/session01_imdb_audit/split_manifest.csv)

### What the model sees

I built a dictionary of 20,000 token types from fitting reviews, then reserved two additional IDs for padding and unknown words. The dictionary covers 97.74% of fitting token occurrences and 97.48% of validation occurrences before truncation. Apostrophes inside words survive tokenization, so a contraction such as “didn’t” stays together. The batch example shows a real unknown token receiving ID 1 and unused positions receiving ID 0. [Tokenizer settings](Artifacts/session01_imdb_audit/tokenizer.json) · [Vocabulary](Artifacts/session01_imdb_audit/vocabulary.json)

| Leading tokens retained | Fitting reviews truncated | All fitting tokens discarded | CPU reviews/second | Estimated time per epoch |
|---|---:|---:|---:|---:|
| 128 | 16,837 (84.60%) | 54.78% | 656 | 0.51 min |
| 256 | 7,179 (36.07%) | 28.26% | 492 | 0.67 min |

The median fitting review was 201 tokens. Doubling the window preserved the complete text of 9,658 additional fitting reviews. I measured 12 updates per cap after two warm-ups on the same CPU, with the same batches, two PyTorch threads, and a 32-unit vanilla RNN. Three passes at 256 tokens would take about two minutes of model updates at the measured rate, plus time for preprocessing and validation. This estimate applies to the small pilot architecture. [Length distribution](Artifacts/session01_imdb_audit/review_lengths.png) · [Pilot configuration and per-step times](Artifacts/session01_imdb_audit/audit.json)

### What carries into Session 02

I’ll fit the unigram TF–IDF baseline on the first **256 tokens** of each fitting review. I’ll use the same frozen split and compare the word-order pair from the notebook, which has identical unigram counts. Two fresh-kernel runs produced byte-identical split manifests, vocabulary files, tokenizer settings and review traces. [Implementation plan](PROJECT_PLAN.md)
