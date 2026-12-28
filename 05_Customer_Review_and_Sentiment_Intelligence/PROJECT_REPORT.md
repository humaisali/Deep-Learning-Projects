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

## Session 04 · How far back does the gradient reach?

### Cue recall and gradients

I put the class cue first and varied the distractor count from 0 to 128. Each distractor sequence was presented with both cue labels. Each model trained on the same 640 batches, and I evaluated 256 balanced sequences per distance. Both reached **100% cue accuracy at every tested distance**. The two accuracy lines overlap in the figure. [Executed notebook](04_LSTM_and_Gradient_Flow.ipynb) · [Distance summary](Artifacts/session04_lstm/memory_by_distance.csv)

I measured the median L2 norm of the loss gradient at the first token’s embedding. At initialization, the gradient at 128 distractors was **6.68 × 10⁻⁴²** for the vanilla RNN and **8.19 × 10⁻²⁶** for the LSTM. After training, the LSTM retained a larger measured gradient at longer distances in this run.

| Distractors after cue | Vanilla RNN, trained | LSTM, trained |
|---:|---:|---:|
| 0 | 4.42 × 10⁻⁴ | 6.84 × 10⁻⁴ |
| 16 | 1.14 × 10⁻²⁰ | 3.09 × 10⁻⁹ |
| 64 | 0 in float32 | 5.67 × 10⁻¹² |
| 128 | 0 in float32 | 1.11 × 10⁻¹⁴ |

The trained RNN predicted the cue correctly even where its measured gradient rounded to zero. A gradient of the loss measures how a small change would affect the loss at the current weights. Cue accuracy measures what the model can already recall. I use this one-seed exercise to study the dynamics and the separate IMDb experiment to measure review classification. [Gradient plot](Artifacts/session04_lstm/memory_gradients.png) · [Per-example measurements](Artifacts/session04_lstm/memory_gradient_samples.csv)

### IMDb at the same update budget

I used the frozen 19,902 fitting and 4,975 validation reviews, the 256-token window, and the same 32-value embedding and hidden widths. The LSTM has **648,545** parameters and the vanilla RNN has **642,209**. The LSTM’s three epochs took about **55 seconds** of CPU updates. Validation macro F1 was **0.6934**, **0.7602**, and **0.7515**. I saved epoch 2 by the same validation rule as Session 03. [Learning curves](Artifacts/session04_lstm/imdb_learning_curves.png) · [Training history](Artifacts/session04_lstm/training_history.csv) · [Checkpoint](Artifacts/session04_lstm/best.pt)

| Model | Macro F1 | Accuracy | Negative precision | Negative recall |
|---|---:|---:|---:|---:|
| Vanilla RNN | 0.7106 | 71.08% | 71.95% | 68.84% |
| LSTM | 0.7602 | 76.14% | 80.29% | 69.13% |

The LSTM caught **1,715 of 2,481** negatives, seven more than the RNN, and reduced false flags on positive reviews from **666 to 421**. The LSTM alone was correct on 665 reviews and the RNN alone on 413. At batch size one, median CPU forward times on the same 48 pre-encoded reviews were 1.05 ms for the LSTM and 2.45 ms for the RNN on this machine. TF–IDF’s Session 02 macro F1 of 0.8663 remains the highest of the three models evaluated so far. [Metrics and timing scope](Artifacts/session04_lstm/metrics.json) · [Paired predictions](Artifacts/session04_lstm/paired_validation_predictions.csv)

### What the gates did on one review

At the second token of the mixed-opinion review, the forget gate retained −0.0655 of the previous cell value and the input gate wrote −0.0603 into that coordinate. Their sum produced a cell value of −0.1257. Applying tanh and the 0.614 output gate gave a hidden value of −0.0768, which matched PyTorch. Padding changed the short review’s logit by about 1.2 × 10⁻⁷. Clipping activated on 445 of 622 IMDb updates in the selected epoch. [Gate and padding trace](Artifacts/session04_lstm/review_examples.json) · [Pre-clipping update norms](Artifacts/session04_lstm/imdb_update_gradients.csv)

The LSTM assigned negative scores of **54.79%** and **62.34%** to the word-order probes. Both still crossed the negative threshold. It classified the late-reversal review correctly and missed the fixed negation case that the vanilla RNN got right. I’ll reuse these cases when I test whether a bidirectional LSTM handles them differently. [Probe scores and fixed cases](Artifacts/session04_lstm/review_examples.json)

## Session 05 · What changes when the model reads both ways?

I used the frozen 19,902 fitting and 4,975 validation reviews, the Session 01 vocabulary, and the first 256 tokens. I split the LSTM’s 32-value representation into 16 forward and 16 reverse values. Packing lets the reverse pass start at the last real token even in a padded batch. I checked that the concatenated terminal states match the forward state at the last token and the reverse state at the first token. The update budget and checkpoint rule match Session 04. [Executed notebook](05_Bidirectional_LSTM.ipynb)

### IMDb validation

| Model | Macro F1 | Accuracy | Negative precision | Negative recall | Trainable parameters |
|---|---:|---:|---:|---:|---:|
| Forward LSTM | 0.7602 | 76.14% | 80.29% | 69.13% | 648,545 |
| Bidirectional LSTM | 0.7827 | 78.55% | 86.71% | 67.31% | 646,497 |

I saved epoch 3 after 1,866 updates. Validation macro F1 rose from **0.6581** to **0.7570** to **0.7827**. The three epochs took about **7 minutes 44 seconds** of CPU updates. At the shared decision threshold, the bidirectional model made 165 fewer false flags on positive reviews and caught 45 fewer negatives. It alone was correct on 529 reviews, and the forward model alone was correct on 409. [Checkpoint](Artifacts/session05_bidirectional_lstm/best.pt) · [Training history](Artifacts/session05_bidirectional_lstm/training_history.csv) · [Paired predictions](Artifacts/session05_bidirectional_lstm/paired_validation_predictions.csv)

The bidirectional model’s macro F1 rose from **0.7781 to 0.8059** on reviews of 129 to 256 tokens and from **0.7198 to 0.7324** on reviews longer than 256 tokens. In windows containing “but,” it rose from **0.7519 to 0.7675**. These slices compare outcomes on the same reviews. On 48 pre-encoded reviews, the warmed-up median batch-one CPU forward pass took **1.58 ms** for the forward model and **1.68 ms** for the bidirectional model with packing. [Validation slices](Artifacts/session05_bidirectional_lstm/validation_slices.csv) · [Metrics and timing setup](Artifacts/session05_bidirectional_lstm/metrics.json)

### Fixed reviews and the missing ending

The bidirectional LSTM corrected the fixed positive negation review, lowering its negative score from **84.56% to 43.24%**. Both LSTMs correctly classified the mixed-opinion and late-reversal reviews. The bidirectional LSTM scored the word-order probes **91.00%** and **96.64%** negative, so both still crossed the threshold. I also saved the biggest score disagreement in each direction where only one model was correct. [Fixed cases, probes and disagreements](Artifacts/session05_bidirectional_lstm/review_examples.json)

The same 312-token review from Session 01 ends its retained window with praise for the music. The 56 discarded tokens include the writer’s original closing criticism about the editing. The reverse pass starts at token 256 and reads toward the first token, so it begins with the retained praise. The notebook prints the full cutoff and the original closing words. [Truncation example](Artifacts/session05_bidirectional_lstm/review_examples.json)

## Session 06 · Which recurrent model should carry forward?

I trained a forward GRU with a 32-value embedding and 32-value hidden state at the same 1,866-update budget as the other recurrent models. I used the frozen 19,902 fitting reviews and the same first 256 tokens. I reloaded all five model files to score the same 4,975 validation reviews. I ranked the recurrent models by macro F1, with median raw-review CPU latency reserved for an exact tie. [Executed notebook](06_GRU_and_Model_Selection.ipynb)

| Model | Macro F1 | Negative precision | Negative recall | Trainable scalars | Median CPU latency |
|---|---:|---:|---:|---:|---:|
| TF–IDF + logistic regression | 0.8663 | 87.24% | 85.73% | 20,001 | 1.10 ms |
| Vanilla RNN | 0.7106 | 71.95% | 68.84% | 642,209 | 2.91 ms |
| Forward LSTM | 0.7602 | 80.29% | 69.13% | 648,545 | 1.46 ms |
| Bidirectional LSTM | 0.7827 | 86.71% | 67.31% | 646,497 | 1.94 ms |
| GRU | 0.7953 | 89.23% | 67.75% | 646,433 | 7.12 ms |

The median times cover one raw review through its negative score on this CPU, measured on the same 48 reviews after an eight-review warm-up. This includes preprocessing. The TF–IDF scalar count covers the fitted logistic coefficients and intercept. The comparison file also records model file sizes and 90th-percentile latency. [Comparison table](Artifacts/session06_gru/five_model_comparison.csv) · [Confusion counts and per-class results](Artifacts/session06_gru/metrics.json)

### Why the GRU carries forward

The GRU improved from **0.6917** to **0.7720** to **0.7953** macro F1 in about three minutes of CPU training. At the shared threshold it caught **1,681 of 2,481** negatives and flagged **203 of 2,494** positives. Compared with the bidirectional LSTM, it caught 11 more negatives and made 53 fewer false flags. The GRU took first place among the recurrent models by macro F1 and had the highest measured median latency. TF–IDF retained the highest overall macro F1 and negative recall. The comparison uses one matched training seed, 42. I kept the original run budget for each recurrent architecture. [Training history](Artifacts/session06_gru/training_history.csv) · [Paired validation predictions](Artifacts/session06_gru/five_model_validation_predictions.csv) · [Epoch 3 GRU checkpoint](Artifacts/session06_gru/best.pt)

The GRU correctly classified the mixed-opinion and late-reversal reviews and missed the fixed negation case. It scored the two word-order probes **56.05%** and **71.85%** negative, so both crossed the shared threshold. I recomputed one reset and update gate calculation from the checkpoint and confirmed that the short review’s score was stable when padded in a batch. [Fixed reviews, gate trace and padding check](Artifacts/session06_gru/review_examples.json)

I froze the five model files, the split and preprocessing fingerprints, and the 0.50 decision rule. The Session 07 recipe specifies all five models for official IMDb and pairs TF–IDF with the GRU for Amazon All Beauty. It records the rating mapping, duplicate and overlap rules, and seeded 5,000-review sampling cap before those scores are computed. [Frozen selection and benchmark recipe](Artifacts/session06_gru/selection.json)

## Session 07 · What transferred to product reviews?

I used the five Session 06 model files and the shared 256-token window and 0.50 negative cutoff. I froze the Amazon sample by source row number and normalized text fingerprint before inference. I scored review bodies as written, with 1–2 stars treated as negative and 4–5 as positive. The official IMDb benchmark contains 25,000 reviews. Its overlap-free subset drops the 123 rows flagged by the Session 01 audit and uses the same predictions. [Executed benchmark](07_Locked_Sentiment_Benchmark.ipynb) · [Frozen input lock](Artifacts/session07_locked_benchmark/benchmark_lock.json)

I verified the authors’ pinned All Beauty file and scanned **701,528** source rows. The audit excluded 56,307 three-star rows, 696 empty normalized bodies, 16,840 rows in conflicting-label groups, and 42,155 extra copies in same-label groups. No eligible body matched a normalized IMDb review. I sampled 5,000 of the 585,530 eligible unique rows with seed 42. The resulting cohort contains **1,201 negative** and **3,799 positive** reviews. [Sample manifest](Artifacts/session07_locked_benchmark/amazon_sample_manifest.csv) · [Amazon release and schema](https://amazon-reviews-2023.github.io/)

### Official IMDb test

| Model | Macro F1, all 25,000 | Macro F1, overlap-free 24,877 | Negative precision | Negative recall |
|---|---:|---:|---:|---:|
| TF–IDF | 0.8644 | 0.8646 | 86.75% | 86.02% |
| GRU | 0.7908 | 0.7912 | 88.76% | 67.29% |
| Bidirectional LSTM | 0.7677 | 0.7681 | 84.22% | 66.52% |
| LSTM | 0.7566 | 0.7570 | 79.50% | 69.41% |
| Vanilla RNN | 0.7015 | 0.7018 | 71.14% | 67.86% |

TF–IDF caught 10,752 of 12,500 negative IMDb reviews and the GRU caught 8,411. The GRU made 1,065 false flags on positive reviews, compared with TF–IDF’s 1,642. The model order by macro F1 was the same on the full test and overlap-free subset. The precision and recall columns above use the full test. [IMDb predictions](Artifacts/session07_locked_benchmark/imdb_test_predictions.csv) · [Full per-class results and confusion matrices](Artifacts/session07_locked_benchmark/metrics.json)

### Amazon All Beauty transfer

| Model | Macro F1 | Negative precision | Negative recall | Negative caught | Negative missed | Positive flagged |
|---|---:|---:|---:|---:|---:|---:|
| TF–IDF | 0.7568 | 61.35% | 65.70% | 789 | 412 | 497 |
| GRU | 0.7120 | 58.74% | 52.62% | 632 | 569 | 444 |

On the sampled ratings, TF–IDF caught **157 more** negative-rated reviews and made **53 more** false flags on positive-rated reviews. On the retained windows, the recurrent unknown-token rate rose from **2.78% on IMDb to 4.96% on Amazon**. The fraction of truncated reviews fell from **34.72% to 0.90%**. Short inputs can still contain unfamiliar product vocabulary. The macro F1 comparison also reflects the shift from IMDb labels to product stars and the more positive class mix in this sample. [Amazon predictions](Artifacts/session07_locked_benchmark/amazon_sample_predictions.csv) · [Comparison figure](Artifacts/session07_locked_benchmark/benchmark_comparison.png)

### Where the two models disagreed

The one-star review `All_Beauty:155588` opens with a sarcastic comparison, complains about a hair product, and ends by saying the reviewer is done with it. The two models received all 163 tokens. Product terms including “conditioner” and the brand name mapped to the GRU’s unknown ID. TF–IDF’s negative score was **0.689**, and the GRU’s was **0.072**. The notebook traces the opening and closing text to both decisions. The unknown tokens and sarcasm show challenges in the input. The scores alone cannot identify what caused the disagreement. [Worked review trace](Artifacts/session07_locked_benchmark/amazon_error_cases.json)

The four-star spray-bottle review `All_Beauty:127024` praises the bottle and complains about its spray head. Both models flagged it. The review illustrates the gap between a positive rating and a complaint within the text. In the one-star scent review `All_Beauty:299534`, truncation dropped the final period and kept the complaint. Both models still passed it. The four-star review `All_Beauty:103491` retained an explicit star phrase and lost its closing recommendation. TF–IDF flagged it and the GRU passed it. I’ll carry the locked checkpoints and benchmark cases into the demo. [Failure cases](Artifacts/session07_locked_benchmark/amazon_error_cases.json)

## Session 08 · Using the models in Review Desk

I built a local app with one inference path for pasted reviews and CSV batches. At startup it checks the Session 06 selection, Session 07 benchmark lock, frozen vocabulary and tokenizer, and both model files. The first 256 tokens supply the input, and a negative score of 0.50 or higher enters the complaint queue for the selected ranking model. The single-review panel shows both scores, their decisions, and any truncation. [Run instructions](README.md#run-review-desk) · [Single-review preview](Artifacts/session08_feedback_demo/review_desk.png)

I defaulted the queue to TF–IDF because it caught 157 more negative-rated reviews in the locked All Beauty sample. I can switch the queue to GRU or display every scored review in descending score order. The example CSV produces two flags for each model and two disagreements. In the leaking-package example, TF–IDF flags the review at **51.7%** negative and the GRU scores it **42.3%**. The demo keeps that disagreement visible for whoever reviews the queue. [Example CSV](feedback_web/example_reviews.csv) · [Queue preview](Artifacts/session08_feedback_demo/complaint_queue.png)

I replayed **24 IMDb** and **29 Amazon** benchmark reviews through the running app, including the five Amazon cases saved in Session 07. The labels matched for both models and the largest score difference was **5.82 × 10⁻⁸**. I checked empty input, unseen tokens, truncation, quoted multiline CSV rows, skipped empty rows, and queue sorting and pagination. On this machine, the median loopback request for both scores was **20.01 ms** over 24 single-review requests after warm-up. [Verification record](Artifacts/session08_feedback_demo/demo_verification.json)
