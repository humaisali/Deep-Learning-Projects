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

## Session 02 · How far can individual words take me?

I used the frozen 19,902 fitting and 4,975 validation IDs and checked each review’s normalized text against the manifest. I trained a unigram TF–IDF vectorizer with 20,000 features and a logistic classifier on the first 256 tokens of each fitting review. The vectorizer learned its vocabulary and document frequencies from those retained fitting windows. The majority classifier used the same fitting labels and always predicted positive. [Executed notebook](02_TFIDF_Bag_of_Words.ipynb) · [Fitted pipeline](Artifacts/session02_tfidf_baseline/tfidf_logistic.joblib)

| Model | Macro F1 | Accuracy | Negative precision | Negative recall |
|---|---:|---:|---:|---:|
| Fitting majority | 0.3339 | 50.13% | 0.00% | 0.00% |
| TF–IDF + logistic regression | 0.8663 | 86.63% | 87.24% | 85.73% |

At a negative score of 0.50 or higher, TF–IDF caught **2,127 of 2,481** negative reviews, missed **354**, and flagged **311 of 2,494** positive reviews. I used only fitting and validation bodies in this session. I’ll keep the official test scores for Session 07. [Metrics and raw counts](Artifacts/session02_tfidf_baseline/metrics.json) · [Per-review scores](Artifacts/session02_tfidf_baseline/validation_predictions.csv)

Two fresh-kernel runs produced byte-identical prediction tables, token weights, case scores, contributions, and confusion matrices. Reloading the saved pipeline reproduced every validation score in each run.

### Which words moved one score?

One mixed review praises the scares and calls the plot weak. The token `bad` appears three times, including in “wasn’t too bad.” All three occurrences contribute together, reducing the positive log-odds by **1.313**. The seven asterisks contribute another **−0.662**. The tokens `liked` and `good` move the score in the positive direction. Adding every term and the intercept reproduces the model’s **92.68% negative score**. The asterisks illustrate how review formatting can influence the model alongside sentiment words. [Token contribution table](Artifacts/session02_tfidf_baseline/worked_review_contributions.csv) · [Largest vocabulary coefficients](Artifacts/session02_tfidf_baseline/token_weights.csv)

### Which cases will I carry into the RNN?

I swapped “good” and “bad” in the word-order pair. Both versions produced identical TF–IDF vectors and **88.66% negative scores**. I also fixed three real validation IDs before training, covering negation, mixed opinions and a late reversal. In the late-reversal case, the author criticized the action and plot, then said the ideas outweighed those shortcomings. All 169 tokens were visible and the model still scored the review **56.60% negative**. I’ll compare the RNN on these same cases and on overall validation macro F1. [Fixed cases and scores](Artifacts/session02_tfidf_baseline/review_examples.json)

## Session 03 · What did word order change?

I trained a one-layer tanh RNN with 32-value embeddings and a 32-value hidden state on the first 256 tokens of each frozen fitting review. Its 642,209 trainable parameters include the embeddings from the Session 01 vocabulary. I used Adam at learning rate 0.001 and clipped gradient norms at 1.0. Three CPU epochs took 69 seconds of training updates, with 622 updates each. Validation macro F1 rose from **0.5746** to **0.6819** to **0.7106**, so I saved epoch 3. [Executed notebook](03_Vanilla_RNN.ipynb) · [Training history](Artifacts/session03_vanilla_rnn/training_history.csv) · [Checkpoint](Artifacts/session03_vanilla_rnn/best.pt)

| Model | Macro F1 | Accuracy | Negative precision | Negative recall |
|---|---:|---:|---:|---:|
| TF–IDF + logistic regression | 0.8663 | 86.63% | 87.24% | 85.73% |
| Vanilla RNN | 0.7106 | 71.08% | 71.95% | 68.84% |

On the same validation IDs, the RNN alone was correct on **291** reviews and TF–IDF alone was correct on **1,065**. Both were correct on **3,245** and both missed **374**. At the shared 0.50 threshold, the RNN caught **1,708 of 2,481** negatives and flagged **666 of 2,494** positives. I kept the official test split closed. [Metrics](Artifacts/session03_vanilla_rnn/metrics.json) · [Paired validation predictions](Artifacts/session03_vanilla_rnn/paired_validation_predictions.csv)

### Which review changed?

TF–IDF scored both word-order probes **88.66% negative**. The RNN assigned **79.67%** to the sentence ending in “good” and **86.36%** to the one ending in “bad.” Both still landed above the negative threshold. On the real late-reversal review, the RNN’s **18.66% negative score** correctly yielded a positive label. TF–IDF had scored it **56.60% negative**. Both models correctly classified the fixed negation and mixed-opinion cases. [Probe scores and fixed cases](Artifacts/session03_vanilla_rnn/review_examples.json)

### What carries into the LSTM comparison?

Before training, I recomputed two tanh hidden-state updates from the initialized weights and checked them against PyTorch. After training, scoring the same 11-token review alone and in a 111-token-wide padded batch changed its logit by about **7.5 × 10⁻⁸**. The classifier reads the state at the true final token. By epoch 3, gradient clipping activated on **429 of 622** updates. In Session 04 I’ll use the controlled memory task to measure how the training signal changes as a cue moves farther from the final prediction. [Hidden-state and padding checks](Artifacts/session03_vanilla_rnn/review_examples.json) · [Learning curves](Artifacts/session03_vanilla_rnn/learning_curves.png)
