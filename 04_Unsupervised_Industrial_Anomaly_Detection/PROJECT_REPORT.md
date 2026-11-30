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

## Session 02 · What does the 64-value code remember?

The mean of 146 fitting photos gives me a recognizable outline before training. I used that mean as a fixed reference in both methods. The encoder sees the difference between a bottle and the reference. It projects 12,288 RGB values through a dense layer and tanh to 64 numbers. A dense decoder turns the code back into pixel corrections, adds the reference, and clips the result to the original [0, 1] range. With its decoder initialized to zero the network exactly reproduces the baseline at epoch zero. The two dense layers have 1,585,216 trainable parameters. [Executed notebook](02_Dense_Autoencoder.ipynb)

I trained for 40 epochs with Adam, learning rate 0.001, batches of 16 and seed 404. The 400 updates and end-of-epoch evaluations took 5.56 seconds on four CPU threads with images already resized and cached. I selected epoch 34 by the lowest validation MSE. These 31 validation photos contributed to checkpoint selection. The 32 calibration photos and 83 official test photos stayed outside this experiment. [Epoch history and settings](Artifacts/session02_dense_autoencoder/results.json) · [Learning curves](Artifacts/session02_dense_autoencoder/learning_curves.png)

| Reconstruction on the same 31 good validation bottles | Mean squared RGB error |
|---|---:|
| Fitting mean for every bottle | 0.00111073 |
| Decoder with the bottle’s own code | 0.00016984 |
| Decoder with the preceding bottle’s code in sorted filename order | 0.00207749 |

Each bottle had lower error with its own reconstruction than with the fixed mean. Across the split, MSE fell by 84.71%. The code-swap experiment kept the decoder and all 31 codes fixed. Reassigning the codes raised aggregate error above the mean-image baseline. This shows that the codes preserved information specific to the individual photos. Reloading the saved weights and independently reconstructing the validation set reproduced all three scores for every bottle. [Per-bottle results and donor paths](Artifacts/session02_dense_autoencoder/validation_predictions.csv) · [Selected weights](Artifacts/session02_dense_autoencoder/best.pt)

The gallery shows three bottles selected by the lowest, middle and highest mean-image errors. For `195.png`, the error fell from 0.003890 to 0.000310. The broad bright band around the rim recedes, but several highlights remain. Since this bottle is good, a detector that flags the brightest residual could raise a false alarm here. The images in this session establish reconstruction quality on good bottles. Defect sensitivity requires the later locked benchmark. [Paired reconstructions](Artifacts/session02_dense_autoencoder/paired_reconstructions.png)

In Session 03 I’ll start the convolutional comparison at 64 × 64 with the same manifest, fitting mean, reconstruction loss, 64-value bottleneck and update budget. I’ll revisit these three validation photos before changing the resolution.

