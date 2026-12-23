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

## Reproduce Session 01

1. From this directory, install the notebook dependencies into your Python environment with `python -m pip install -r requirements.txt`.
2. Create a `Dataset` directory and save the original compressed archive as `Dataset/aclImdb_v1.tar.gz`. The notebook reads the archive directly and verifies its SHA-256 before processing it. [Stanford download](https://ai.stanford.edu/~amaas/data/sentiment/aclImdb_v1.tar.gz) · [Dive into Deep Learning mirror](https://d2l-data.s3-accelerate.amazonaws.com/aclImdb_v1.tar.gz)
3. Start `python -m jupyterlab`, open `01_Explore_IMDb.ipynb`, select the environment with the installed dependencies, and run all cells. Session artifacts are written under `Artifacts/session01_imdb_audit/`. Timings depend on the machine and current load.

For subsequent sessions, use the IDs and split assignments in the [manifest](Artifacts/session01_imdb_audit/split_manifest.csv), the saved [vocabulary](Artifacts/session01_imdb_audit/vocabulary.json), the [preprocessing settings](Artifacts/session01_imdb_audit/tokenizer.json), and the shared [tokenizer and encoder](imdb_text.py). A review ID is its member path relative to `aclImdb/` inside the archive.

## Reproduce Session 02

Install the updated `requirements.txt` in the notebook environment and keep the IMDb archive and Session 01 artifacts in place. Run all cells in `02_TFIDF_Bag_of_Words.ipynb` from the project directory. It writes the fitted pipeline, validation scores, exact review contributions, and the comparison figure under `Artifacts/session02_tfidf_baseline/`. The saved pipeline expects raw review bodies and applies the 256-token window itself.
