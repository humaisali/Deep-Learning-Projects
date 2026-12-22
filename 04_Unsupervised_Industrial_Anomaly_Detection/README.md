# Project 04 · Unsupervised Industrial Anomaly Detection

Can a model trained on good bottles flag an unfamiliar defect and show an inspector where to look? I’m building a normal-only inspection prototype in PyTorch. The experiments progress from a dense autoencoder to a convolutional autoencoder and a frozen ResNet patch-feature detector.

## Session 01 · Exploring MVTec AD

The [exploration notebook](01_Explore_MVTec_AD.ipynb) audits the bottle category, freezes the fitting, validation and calibration sets, and traces one fitting image through resizing. A small CPU training experiment helps budget the first model comparison. [Session notes](PROJECT_REPORT.md)

I verified **292 photos and 63 masks** and found **zero exact RGB duplicates**. The 209 good training photos are split into 146 for fitting, 31 for validation, and 32 for calibration. The official test set contains 83 photos. [Frozen split](Artifacts/session01_bottle_audit/split_manifest.csv) · [Audit and timings](Artifacts/session01_bottle_audit/audit.json)

![The same fitting bottle at its original 900-pixel resolution and resized to 64 and 128 pixels, with matching rim details below.](Artifacts/session01_bottle_audit/resize_comparison.png)

At 64 × 64 the thin rings merge. At 128 × 128 they are easier to distinguish, and the small CPU pilot still processed about 42 images per second. I’ll start with the 64-pixel dense baseline, then test the effect of resolution with the convolutional model.

## Session 02 · Reconstructing an individual bottle

I trained a dense autoencoder on the 146 fitting bottles. Its decoder starts with the fitting mean and uses a 64-value code to adjust each pixel. On the 31 good validation bottles, mean squared error fell from **0.001111** for the fixed mean to **0.000170** at epoch 34. Every bottle improved. Reassigning each code to a different bottle raised the error to **0.002077**. [Executed notebook](02_Dense_Autoencoder.ipynb) · [Per-bottle scores](Artifacts/session02_dense_autoencoder/validation_predictions.csv)

![Three validation bottles, their mean-image and dense reconstructions, and the corresponding residuals on one color scale.](Artifacts/session02_dense_autoencoder/paired_reconstructions.png)

Look at the bottom row. The fixed mean misses much of the rim of bottle `195.png`. Its own code recovers much of that outline, although some rim highlights still give a visible error on this good part. [Session report](PROJECT_REPORT.md) · [Learning curves](Artifacts/session02_dense_autoencoder/learning_curves.png) · [Selected checkpoint](Artifacts/session02_dense_autoencoder/best.pt)

## Session 03 · Reconstructing the rim with convolutions

I compared the dense and convolutional models using the same 64 × 64 inputs, 64 latent values and 400 updates. The dense model had lower reconstruction error on all 31 good validation bottles. Mean squared error was **0.000170** for dense and **0.000822** for convolutional. The convolutional model used **10,711 trainable parameters**, about 1/148 as many as the dense model. [Executed notebook](03_Convolutional_Autoencoder.ipynb) · [Learning curves](Artifacts/session03_convolutional_autoencoder/learning_curves.png)

![The three Session 02 bottles with convolutional reconstructions and paired error maps at 64- and 128-pixel target resolutions.](Artifacts/session03_convolutional_autoencoder/paired_reconstructions.png)

On a common 128 × 128 target, training the convolutional model at 128 reduced mean error by **26.99%** compared with enlarging its 64-pixel reconstruction. It helped 29 of 31 bottles. Bottle `195.png` in the bottom row was one of the two exceptions. Its good rim still produces a strong residual. [Paired scores](Artifacts/session03_convolutional_autoencoder/validation_predictions.csv) · [Session report](PROJECT_REPORT.md)

## Session 04 · How much should the bottleneck remember?

I compared 16, 64 and 256 latent values at 128 × 128. The original 64-value checkpoint had the lowest mean squared error on the 31 good validation bottles, **0.001329**. Widening the code to 256 helped only two bottles relative to the control. [Executed notebook](04_Bottleneck_and_Error_Maps.ipynb) · [Bottleneck comparison](Artifacts/session04_bottleneck_and_error_maps/capacity_comparison.png)

![Bottle 195 unchanged and with a small central mark. Both error maps respond to the mark, and their cyan peak markers stay on the natural lower rim.](Artifacts/session04_bottleneck_and_error_maps/mark_diagnostic.png)

In the bottom row I added a 5 × 5 mark inside the bottle. Both maps picked it up. The highest score in each map stayed at the same rim pixel as in the unmodified photo. This is the case I’ll revisit when turning a heatmap into an image score. [Paired scores](Artifacts/session04_bottleneck_and_error_maps/validation_predictions.csv) · [Session notes](PROJECT_REPORT.md)

## Session 05 · Turning a heatmap into an inspection decision

I send a bottle for review when the mean of its 164 largest pixel errors exceeds **0.203274** (rounded here). Two of the 32 good bottles used to calibrate the threshold exceeded it. Bottle `132.png` illustrates why the scoring rule matters. Its strongest errors triggered review even though its whole-image average passed. [Executed notebook](05_Anomaly_Score_Calibration.ipynb) · [Full-precision decision rules](Artifacts/session05_score_calibration/thresholds.json)

![Ranked scores for the 32 good calibration bottles with a separate 95th-percentile boundary for each scoring rule.](Artifacts/session05_score_calibration/calibration_distribution.png)

## Session 06 · Comparing patches with good bottles

I built a bank of 4,096 patch features from 146 good fitting bottles using a frozen ImageNet ResNet-18. On the 31 good validation bottles, the patch detector sent one for review and the autoencoder sent four. The patch detector passed clean bottle `195.png` and flagged the copy with the artificial mark. The autoencoder sent both for review. [Executed notebook](06_ResNet_Patch_Features.ipynb) · [Paired scores](Artifacts/session06_patch_features/paired_scores.csv)

![The same bottles shown with autoencoder residual maps and ResNet patch-distance maps. On bottle 195, the patch detector passes the clean image and highlights the artificial mark in the altered copy.](Artifacts/session06_patch_features/paired_heatmaps.png)

## Session 07 · Testing on real defects

The locked benchmark scored **360 official test photos** across bottle, carpet and screw. Averaged across the three categories, patch features reached **0.864 image AUROC** and **0.910 pixel AUROC**. The convolutional autoencoder reached **0.745** and **0.734**. At their calibrated thresholds, patch features caught more defects and flagged more good parts. On screw, the autoencoder had **0.925 image AUROC** but caught only **10 of 119** defects at its frozen threshold. [Executed notebook](07_Locked_MVTec_Benchmark.ipynb) · [Full metrics](Artifacts/session07_locked_benchmark/metrics.json) · [Per-photo decisions](Artifacts/session07_locked_benchmark/test_predictions.csv)

![Official bottle, carpet and screw test examples with their masks, reconstruction residuals, and patch-distance maps.](Artifacts/session07_locked_benchmark/benchmark_cases.png)

## Session 08 · Inspection Lab

The local demo compares the locked autoencoder and ResNet patch detector on bottle, carpet and screw. It displays each detector’s **Pass** or **Review** decision, score, threshold and CPU scoring time. Switch between the overlay and heatmap, or view the autoencoder reconstruction. Six benchmark samples are included, and the demo accepts PNG, JPEG and WebP uploads.

From the project folder, install the existing dependencies and start the demo.

```sh
python -m pip install -r requirements.txt
python inspection_demo.py
```

Open [Inspection Lab](http://127.0.0.1:7860). The first run may download the standard ResNet-18 weights if they are absent from the local Torch cache. The demo reads the checkpoints and thresholds shipped in this repository. The included samples work without downloading the full MVTec AD dataset. [Session report](PROJECT_REPORT.md) · [Demo verification](Artifacts/session08_inspection_demo/demo_validation.json)

![Inspection Lab comparing both detectors on a contaminated bottle, with the input, anomaly overlay, scores and review thresholds visible.](Artifacts/session08_inspection_demo/inspection_lab.png)

## Run the notebooks locally

1. Create a Python environment in this folder. The recorded run used Python 3.14 on Windows with CPU PyTorch. Install the dependencies with `python -m pip install -r requirements.txt`.
2. Place the original MVTec AD bottle folders under `Dataset/bottle/{train,test,ground_truth}`. Alternatively run `python prepare_bottle.py` to fetch this category from the pinned public mirror. It checks each PNG against the mirror’s SHA-256 and reuses verified files. [Official dataset](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) · [Mirror revision](https://huggingface.co/datasets/foersben/mvtec-ad/tree/c75b39616f84db43677bcc8228caaafaf5096d7f/bottle)
3. Run `python -m jupyterlab` from the project directory and select the project environment. Run all cells in the Session 01 notebook to regenerate the manifest, figure and timing report. The CSV paths are relative to `Dataset/bottle`. Wall-clock and memory measurements depend on the machine.
4. Run all cells in `02_Dense_Autoencoder.ipynb` with the frozen Session 01 manifest and audit present. It trains on the CPU and writes the selected weights, curves, validation scores and gallery under `Artifacts/session02_dense_autoencoder/`.
5. Run all cells in `03_Convolutional_Autoencoder.ipynb` from the same directory. It reads the Session 02 checkpoint, results and per-bottle CSV, verifies the dense scores, and trains both convolutional models using `conv_autoencoder.py`. The notebook writes its own checkpoints and plots under `Artifacts/session03_convolutional_autoencoder/`.
6. Run all cells in `04_Bottleneck_and_Error_Maps.ipynb`. It reuses the selected 128-pixel checkpoint and per-bottle results from Session 03, trains the two new bottleneck widths, and regenerates the paired validation scores and diagnostic galleries under `Artifacts/session04_bottleneck_and_error_maps/`.

7. Run all cells in `05_Anomaly_Score_Calibration.ipynb` to replay the Session 04 mark, calibrate the Session 03 checkpoint and regenerate the thresholds, score table and distribution plot.
8. Run all cells in `06_ResNet_Patch_Features.ipynb` using the same environment with Torchvision installed. The first run downloads the ResNet-18 ImageNet weights if the local Torch cache lacks them. The notebook uses the earlier checkpoint and calibration artifacts and saves its bank, threshold, paired scores and gallery under `Artifacts/session06_patch_features/`.
9. Run `python prepare_benchmark_categories.py carpet` and `python prepare_benchmark_categories.py screw` to obtain the two extra MVTec AD categories from the pinned mirror. Run all cells in `07_Locked_MVTec_Benchmark.ipynb`. The notebook selects and calibrates on good training photos, writes the locked protocol, then scores the official test splits. It saves predictions, masks, anomaly maps and metrics under `Artifacts/session07_locked_benchmark/`.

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

MVTec Software GmbH provides the MVTec Anomaly Detection dataset under CC BY-NC-SA 4.0. The session galleries use resized images, crops, model reconstructions and error maps derived from these photos. The raw data stays local. [Dataset and citation](https://www.mvtec.com/research-teaching/datasets/mvtec-ad) · [License](https://creativecommons.org/licenses/by-nc-sa/4.0/)

