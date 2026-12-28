# Project 05 · Customer Review and Sentiment Intelligence

Can a model tell the difference between “I expected it to be bad, but it was good” and “I expected it to be good, but it was bad”? I’m building a sentiment classifier in PyTorch and following the same reviews from raw words to predictions. The [project plan](PROJECT_PLAN.md) describes the eight sessions.

## Session 01 · Exploring IMDb

The [executed notebook](01_Explore_IMDb.ipynb) audits Stanford’s labeled movie reviews, freezes a duplicate-aware split, builds a fitting-only vocabulary, and measures the cost of reading longer sequences on CPU. The [session report](PROJECT_REPORT.md) records the measurements and the settings I carry into the bag-of-words baseline.

At **128 tokens**, 84.6% of fitting reviews lose their ending. At **256**, that falls to 36.1%. I’ll use 256 for the baseline. On the [worked review](Artifacts/session01_imdb_audit/review_trace.json), even this longer window ends just after a compliment about the music and drops the writer’s closing criticism.

![Fitting review lengths with the 128- and 256-token windows marked](Artifacts/session01_imdb_audit/review_lengths.png)

## Session 02 · A TF–IDF bag of words

With the first 256 tokens of each review, TF–IDF and logistic regression reached **0.8663 macro F1** on the 4,975 validation reviews. The fitting-majority baseline reached **0.3339**. TF–IDF assigned the same **88.66% negative score** to both versions of the opening example. It also flagged a positive review whose late praise was inside the window. I’ll reuse those cases when I train the vanilla RNN.

![Validation confusion matrices for the majority classifier and TF–IDF logistic regression](Artifacts/session02_tfidf_baseline/confusion_matrices.png)

[Executed notebook](02_TFIDF_Bag_of_Words.ipynb) · [Validation predictions](Artifacts/session02_tfidf_baseline/validation_predictions.csv) · [Session report](PROJECT_REPORT.md#session-02--how-far-can-individual-words-take-me)

## Session 03 · A vanilla RNN

On the same 4,975 validation reviews, the vanilla RNN reached **0.7106 macro F1** and TF–IDF reached **0.8663**. Swapping “good” and “bad” changed the RNN’s negative score from **79.67% to 86.36%**. Both scores cleared the negative threshold. The RNN correctly classified the real late-reversal review that TF–IDF missed.

![Vanilla RNN fitting and validation loss, with validation macro F1 compared against TF–IDF](Artifacts/session03_vanilla_rnn/learning_curves.png)

[Executed notebook](03_Vanilla_RNN.ipynb) · [Paired validation predictions](Artifacts/session03_vanilla_rnn/paired_validation_predictions.csv) · [Session report](PROJECT_REPORT.md#session-03--what-did-word-order-change)

## Session 04 · LSTM and gradient flow

Both models recalled the synthetic cue at every tested distance. After training, the vanilla RNN’s measured cue gradient reached zero in float32 at 64 distractors. The LSTM still showed a gradient at 128. On the same IMDb validation reviews and update budget, the LSTM reached **0.7602 macro F1** and the vanilla RNN reached **0.7106**.

![Cue gradients by distractor count before and after training, alongside cue recall](Artifacts/session04_lstm/memory_gradients.png)

[Executed notebook](04_LSTM_and_Gradient_Flow.ipynb) · [Paired IMDb predictions](Artifacts/session04_lstm/paired_validation_predictions.csv) · [Session report](PROJECT_REPORT.md#session-04--how-far-back-does-the-gradient-reach)

## Session 05 · A bidirectional LSTM

With the same 256-token windows and update budget, the bidirectional LSTM reached **0.7827 macro F1** on the frozen IMDb validation split. The forward LSTM reached **0.7602**. At the shared threshold, the bidirectional model made **165 fewer false flags** on positive reviews and caught **45 fewer negatives**. It also corrected the fixed negation case.

![Validation loss and macro F1 for the forward and bidirectional LSTMs](Artifacts/session05_bidirectional_lstm/imdb_learning_curves.png)

[Executed notebook](05_Bidirectional_LSTM.ipynb) · [Paired IMDb predictions](Artifacts/session05_bidirectional_lstm/paired_validation_predictions.csv) · [Session report](PROJECT_REPORT.md#session-05--what-changes-when-the-model-reads-both-ways)

## Session 06 · GRU and model selection

The **GRU** led the recurrent models at **0.7953 validation macro F1**, ahead of the bidirectional LSTM at **0.7827**. TF–IDF led the full five-model comparison at **0.8663**. I selected the epoch 3 GRU as the recurrent candidate for the transfer test.

![GRU training curves and validation macro F1 for all five IMDb models](Artifacts/session06_gru/validation_comparison.png)

[Executed notebook](06_GRU_and_Model_Selection.ipynb) · [Five-model comparison](Artifacts/session06_gru/five_model_comparison.csv) · [Frozen selection](Artifacts/session06_gru/selection.json) · [Session report](PROJECT_REPORT.md#session-06--which-recurrent-model-should-carry-forward)

## Session 07 · Locked IMDb and Amazon benchmark

On the official IMDb test split, TF–IDF led at **0.8644 macro F1** and the GRU led the recurrent models at **0.7908**. On the frozen 5,000-review Amazon All Beauty sample, TF–IDF reached **0.7568** and the GRU reached **0.7120**. At the shared cutoff, TF–IDF caught **789 of 1,201** negative-rated product reviews and the GRU caught **632**.

![IMDb test macro F1 for all five models and the IMDb-to-Amazon transfer comparison](Artifacts/session07_locked_benchmark/benchmark_comparison.png)

[Executed notebook](07_Locked_Sentiment_Benchmark.ipynb) · [Benchmark summary](Artifacts/session07_locked_benchmark/benchmark_summary.csv) · [Frozen Amazon sample](Artifacts/session07_locked_benchmark/amazon_sample_manifest.csv) · [Session report](PROJECT_REPORT.md#session-07--what-transferred-to-product-reviews)

## Session 08 · Review Desk

Review Desk runs the frozen TF–IDF and GRU together. It shows their negative scores side by side and ranks CSV complaints at the shared **50%** cutoff. TF–IDF is the default queue because it caught more negative-rated All Beauty reviews in Session 07. Switch the ranking to GRU or view all scored rows. [Example CSV](feedback_web/example_reviews.csv) · [Complaint queue preview](Artifacts/session08_feedback_demo/complaint_queue.png)

![Review Desk comparing TF–IDF and GRU on a leaking-package review](Artifacts/session08_feedback_demo/review_desk.png)

## Reproduce Session 01

1. From this directory, install the notebook dependencies into your Python environment with `python -m pip install -r requirements.txt`.
2. Create a `Dataset` directory and save the original compressed archive as `Dataset/aclImdb_v1.tar.gz`. The notebook reads the archive directly and verifies its SHA-256 before processing it. [Stanford download](https://ai.stanford.edu/~amaas/data/sentiment/aclImdb_v1.tar.gz) · [Dive into Deep Learning mirror](https://d2l-data.s3-accelerate.amazonaws.com/aclImdb_v1.tar.gz)
3. Start `python -m jupyterlab`, open `01_Explore_IMDb.ipynb`, select the environment with the installed dependencies, and run all cells. Session artifacts are written under `Artifacts/session01_imdb_audit/`. Timings depend on the machine and current load.

For subsequent sessions, use the IDs and split assignments in the [manifest](Artifacts/session01_imdb_audit/split_manifest.csv), the saved [vocabulary](Artifacts/session01_imdb_audit/vocabulary.json), the [preprocessing settings](Artifacts/session01_imdb_audit/tokenizer.json), and the shared [tokenizer and encoder](imdb_text.py). A review ID is its member path relative to `aclImdb/` inside the archive.

## Reproduce Session 02

Install the updated `requirements.txt` in the notebook environment and keep the IMDb archive and Session 01 artifacts in place. Run all cells in `02_TFIDF_Bag_of_Words.ipynb` from the project directory. It writes the fitted pipeline, validation scores, exact review contributions, and the comparison figure under `Artifacts/session02_tfidf_baseline/`. The saved pipeline expects raw review bodies and applies the 256-token window itself.

## Reproduce Session 03

Keep the IMDb archive and Session 01–02 artifacts in place, then run all cells in `03_Vanilla_RNN.ipynb` from the project directory. The notebook trains three CPU epochs and writes the best validation checkpoint, learning curves, paired predictions, and worked examples to `Artifacts/session03_vanilla_rnn/`. The checkpoint uses the Session 01 vocabulary and the model class in `sentiment_rnn.py`.

## Reproduce Session 04

Keep the IMDb archive and Session 01–03 artifacts in place, then run all cells in `04_LSTM_and_Gradient_Flow.ipynb` from the project directory. The notebook trains both models on seeded cue sequences and trains the LSTM on IMDb using the Session 03 update budget. It writes the memory results, best IMDb checkpoint, paired predictions, and gate trace to `Artifacts/session04_lstm/`.

## Reproduce Session 05

Keep the IMDb archive and Session 01 and 04 artifacts in place, then run all cells in `05_Bidirectional_LSTM.ipynb` from the project directory. The notebook trains three CPU epochs and replays the Session 04 checkpoint on the same validation IDs. It writes the selected bidirectional checkpoint, paired predictions, length comparisons, and fixed review scores to `Artifacts/session05_bidirectional_lstm/`.

## Reproduce Session 06

Keep the IMDb archive and Session 01–05 artifacts in place, then run all cells in `06_GRU_and_Model_Selection.ipynb` from the project directory. The notebook trains three CPU epochs, replays all five model files, and measures latency from raw review text. It writes the GRU checkpoint, paired validation predictions, comparison table, and model selection to `Artifacts/session06_gru/`.

## Reproduce Session 07

1. Keep the IMDb archive and the frozen Session 01–06 artifacts in place. Use the All Beauty source path and SHA-256 in the [benchmark lock](Artifacts/session07_locked_benchmark/benchmark_lock.json). The sampler accepts the official compressed archive or the authors’ pinned plain JSONL file. [Amazon release and schema](https://amazon-reviews-2023.github.io/) · [Pinned author-hosted file](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/blob/2b6d039ed471f2ba5fd2acb718bf33b0a7e5598e/raw/review_categories/All_Beauty.jsonl)
2. Run `python prepare_amazon_sample.py` from this folder. It reconstructs the seeded sample and verifies the existing lock and manifest byte for byte.
3. Run all cells in `07_Locked_Sentiment_Benchmark.ipynb`. The notebook verifies the source files, sample rows, and checkpoint hashes before scoring. Predictions and metrics go to `Artifacts/session07_locked_benchmark/`.

## Run Review Desk

From the project directory, install the existing requirements and start the local server.

```shell
python -m pip install -r requirements.txt
python feedback_demo.py
```

Open [Review Desk](http://127.0.0.1:7861). Use **Single review** to paste a review or try an example. Use **CSV batch** to upload a UTF-8 file of up to 1,000 rows and 2 MiB. Use `review_text` as the text column. The aliases `review` and `text` also work. The queue skips empty text and displays the original CSV record number, counting the header as row 1. To try it immediately, choose **Run example CSV**.

The app loads the model and preprocessing files already in the repository. Long reviews use the first 256 tokens and display a truncation message. [Session 08 verification](Artifacts/session08_feedback_demo/demo_verification.json)
