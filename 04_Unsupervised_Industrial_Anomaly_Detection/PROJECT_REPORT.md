# Project 04 · Session notes

## Session 01 · What can the autoencoder see?

I started with the bottle category because I can inspect its circular rim at several resolutions. I wanted to know how much of that rim survives preprocessing and whether my laptop can handle a higher-resolution comparison later.

### Data and split

I downloaded the 355 bottle PNGs from a pinned mirror after the legacy bottle archive returned HTTP 404. Each file matched the SHA-256 recorded by the mirror. I decoded 292 photos at 900 × 900 and paired each of the 63 defective test photos with a binary mask of the same dimensions. There were 20 good test photos. These counts agree with Table 1 in the dataset paper. The test files were used only for integrity and duplicate checks. [MVTec dataset paper](https://www.mvtec.com/fileadmin/Redaktion/mvtec.com/05_research_teaching/datasets/mvtec_ad.pdf) · [Mirror revision](https://huggingface.co/datasets/foersben/mvtec-ad/tree/c75b39616f84db43677bcc8228caaafaf5096d7f/bottle)

| Split | Photos | Role |
|---|---:|---|
| Fitting | 146 | Update model weights and compute the mean-image baseline |
| Validation | 31 | Compare reconstructions and choose checkpoints |
| Calibration | 32 | Set an image-level threshold after fixing the scoring rule |
| Official test | 83 | Evaluate detection and localization after locking the methods |

I found zero exact duplicates among decoded RGB photos. The check would miss small crops and near-duplicates. I froze the split with seed 404. A future notebook can look up any photo by its relative path and check its split before loading pixels. [Split manifest](Artifacts/session01_bottle_audit/split_manifest.csv)

### The first tensor

I resized fitting image `train/good/000.png` from 900 × 900 to 64 × 64 without cropping. Its center pixel after resizing was RGB (40, 40, 51). Dividing by 255 gave approximately (0.157, 0.157, 0.200) in a float32 tensor of shape (3, 64, 64). At 64 × 64 the outline is visible, but the narrow bands around the rim blend together. At 128 × 128 the bands are easier to distinguish. Any detail lost here is also missing from the autoencoder’s reconstruction target. [Resize comparison](Artifacts/session01_bottle_audit/resize_comparison.png)

### CPU budget for a first comparison

I timed a small two-stage convolutional autoencoder on an Intel Core i7-8650U with four PyTorch threads and batches of eight. I used two warm-up updates followed by six measured updates on the same photos at each size. Timers include PNG decoding, resizing, forward and backward passes, and the optimizer update. I ran 64 px first, so filesystem and process caches can affect the comparison.

| Input | Measured images/s | Median batch | Estimated fitting epoch, 146 photos | Highest sampled process RSS |
|---|---:|---:|---:|---:|
| 64 × 64 | 43.97 | 177 ms | 3.32 s | 390 MiB |
| 128 × 128 | 41.67 | 188 ms | 3.50 s | 405 MiB |

These are short pilot measurements. The projections exclude validation and checkpoint writing. Memory includes the notebook kernel and allocations retained between sizes. The dense model in Session 02 has a different parameter count and will get its own timing. [Raw batch times and audit](Artifacts/session01_bottle_audit/audit.json)

### Decision for Session 02

I’ll start at 64 × 64 and give the dense autoencoder a simple opponent. The baseline will always return the mean of the 146 fitting images. On the same 31 validation images I’ll compare that fixed average with reconstructions produced from a 64-value latent vector. If the network has learned anything specific to an individual bottle, the difference should be visible in the paired outputs. The later 128 × 128 convolutional experiment is feasible on this laptop under the pilot settings. [Executed notebook](01_Explore_MVTec_AD.ipynb)

