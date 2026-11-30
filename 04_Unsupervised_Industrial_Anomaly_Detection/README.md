# Project 04 · Unsupervised Industrial Anomaly Detection

Can a model trained on good bottles flag an unfamiliar defect and show an inspector where to look? I’m building a normal-only inspection prototype in PyTorch. The experiments progress from a dense autoencoder to a convolutional autoencoder and a frozen ResNet patch-feature detector.

## Session 01 · Exploring MVTec AD

The [exploration notebook](01_Explore_MVTec_AD.ipynb) audits the bottle category, freezes the fitting, validation and calibration sets, and traces one fitting image through resizing. A small CPU training experiment helps budget the first model comparison. [Session notes](PROJECT_REPORT.md)

I verified **292 photos and 63 masks** and found **zero exact RGB duplicates**. The 209 good training photos are split into 146 for fitting, 31 for validation, and 32 for calibration. The official test set contains 83 photos. [Frozen split](Artifacts/session01_bottle_audit/split_manifest.csv) · [Audit and timings](Artifacts/session01_bottle_audit/audit.json)

![The same fitting bottle at its original 900-pixel resolution and resized to 64 and 128 pixels, with matching rim details below.](Artifacts/session01_bottle_audit/resize_comparison.png)

At 64 × 64 the thin rings merge. At 128 × 128 they are easier to distinguish, and the small CPU pilot still processed about 42 images per second. I’ll start with the 64-pixel dense baseline, then test the effect of resolution with the convolutional model.

## Run Session 01 locally

1. Create a Python environment in this folder. The recorded run used Python 3.14 on Windows with CPU PyTorch. Install the dependencies with `python -m pip install -r requirements.txt`.
2. Place the original MVTec AD bottle folders under `Dataset/bottle/{train,test,ground_truth}`. Alternatively run `python prepare_bottle.py` to fetch this category from the pinned public mirror. It checks each PNG against the mirror’s SHA-256 and reuses verified files. [Official dataset](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) · [Mirror revision](https://huggingface.co/datasets/foersben/mvtec-ad/tree/c75b39616f84db43677bcc8228caaafaf5096d7f/bottle)
3. Run `python -m jupyterlab` from the project directory, open the notebook, select the project environment, and run all cells. The CSV paths are relative to `Dataset/bottle`. The notebook regenerates the manifest, figure and timing report. Wall-clock and memory measurements depend on the machine.

## Build sequence

| Session | Experiment |
|---|---|
| 01 | Audit bottle images and masks, freeze the split, and measure a CPU training budget |
| 02 | Compare a dense autoencoder with the mean fitting image at 64 × 64 |
| 03 | Compare dense and convolutional autoencoders at 64 × 64, then test 128 × 128 |
| 04 | Vary the bottleneck and compare residual and structural-similarity maps |
| 05 | Aggregate pixel scores and calibrate a review threshold on held-out good images |
| 06 | Compare reconstruction with distance to a bank of normal ResNet patch features |
| 07 | Benchmark locked methods on bottle, carpet and screw using image and pixel AUROC, false-positive rate and defect recall |
| 08 | Package the inspection workflow and verify that the demo reproduces notebook predictions |

MVTec Software GmbH provides the MVTec Anomaly Detection dataset under CC BY-NC-SA 4.0. The Session 01 figure resizes and crops one of its images. The raw data stays local. [Dataset and citation](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) · [License](https://creativecommons.org/licenses/by-nc-sa/4.0/)

