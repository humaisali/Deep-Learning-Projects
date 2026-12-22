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

## Session 03 · How much does the architecture change reconstruction?

I reused the 146 fitting photos, 31 validation photos, fitting-mean reference, 64 latent values, MSE loss, Adam learning rate of 0.001, batch size of 16 and 400 updates from Session 02. I checked the dense checkpoint against every saved validation score. Both new models started at the fitting mean for their own resolution and had the same trainable parameter count and minibatch order. I selected each checkpoint by minimum validation MSE over epochs 0–40. [Executed notebook](03_Convolutional_Autoencoder.ipynb) · [Model definition](conv_autoencoder.py)

At 64 pixels, the three strided layers map a 3 × 64 × 64 image to 8 × 32 × 32, then 16 × 16 × 16, then 24 × 8 × 8. Pooling reduces each feature map to 4 × 4. A pointwise convolution mixes its channels into a 4 × 4 × 4 code. Each group of four channel values belongs to a location on this coarse grid. I enlarge the grid in stages and apply learned filters to reconstruct RGB corrections to the fitting mean. The 128-pixel run uses the same filters by shape and the same code dimensions. Its third strided layer produces 24 × 16 × 16 before pooling. [Tensor shapes and settings](Artifacts/session03_convolutional_autoencoder/results.json)

| Model | Input / scoring target | Validation MSE | Trainable parameters | Selected epoch | 40 epochs on cached images |
|---|---|---:|---:|---:|---:|
| Dense, Session 02 | 64 / 64 | 0.00016984 | 1,585,216 | 34 | 5.56 s |
| Convolutional | 64 / 64 | 0.00082233 | 10,711 | 39 | 15.91 s |
| Same 64-pixel checkpoint, output enlarged | 64 / 128 | 0.00182015 | 10,711 | 39 | Same run |
| Convolutional | 128 / 128 | 0.00132885 | 10,711 | 40 | 46.49 s |

**Architecture.** The 64-pixel convolutional model reduced validation MSE by 25.96% from the mean-image baseline of 0.00111073. The dense model reconstructed every validation bottle more accurately under this budget. The convolutional model used approximately 148 times fewer parameters. Its shared filters, coarse spatial code and decoder all differ from the dense model, so the experiment cannot attribute the gap to one design choice. The timing includes fitting updates and end-of-epoch evaluations on four CPU threads. [Training curves](Artifacts/session03_convolutional_autoencoder/learning_curves.png) · [64-pixel checkpoint](Artifacts/session03_convolutional_autoencoder/conv64_best.pt)

**Resolution.** I compared the two convolutional outputs against the same 128 × 128 target, using bilinear interpolation to enlarge the 64-pixel output. The native 128-pixel system reduced aggregate MSE by 26.99%. Its fitting mean also contains higher-resolution detail, so this measures the complete reconstruction system at each resolution. The 128-pixel fitting mean alone scored 0.00162388. The selected 128-pixel checkpoint occurred at the final epoch of the fixed budget. [Per-bottle scores](Artifacts/session03_convolutional_autoencoder/validation_predictions.csv) · [128-pixel checkpoint](Artifacts/session03_convolutional_autoencoder/conv128_best.pt)

**Three familiar bottles.** On the 128-pixel target, native training lowered MSE from 0.001281 to 0.000465 for `168.png` and from 0.001712 to 0.001214 for `006.png`. For `195.png`, it rose from 0.003548 to 0.004125. Both `195.png` and `060.png` had higher errors at the larger resolution. The gallery shows a broad bright band around the lower rim of `195.png` even though the part is good. In Session 04 I’ll keep 128 × 128 fixed, vary the bottleneck channel count, and compare absolute-error and structural-similarity maps on this rim. Calibration and benchmark testing are reserved for later sessions. [Paired reconstructions](Artifacts/session03_convolutional_autoencoder/paired_reconstructions.png)


## Session 04 · Bottleneck width and two ways to measure local error

I held the input at 128 × 128 and the latent grid at 4 × 4. One, four or sixteen channels give 16, 64 or 256 values to describe each photo. I reused the original 64-value checkpoint after reproducing all 31 validation errors. The two new models used the same 146 fitting bottles, 31 validation bottles, seed 404, Adam learning rate of 0.001, batch size of 16 and 400 updates. I used the same fitting mean, loss and lowest-validation-MSE checkpoint rule. Changing channel count also changes the number of trainable parameters and the shapes of the initialized layers. [Executed notebook](04_Bottleneck_and_Error_Maps.ipynb)

| Latent values | Parameters | Selected epoch | Good validation MSE | Bottles with lower MSE than the control |
|---:|---:|---:|---:|---:|
| 16 | 9,988 | 38 | 0.00140783 | 1 / 31 |
| 64 (control) | 10,711 | 40 | 0.00132885 | — |
| 256 | 13,603 | 40 | 0.00147839 | 2 / 31 |

The original 64-value model gave the best average reconstruction under this training budget. On bottle `195.png`, widening its code raised MSE from 0.004125 to 0.004946 and left a larger residual across the dark center. The narrower model scored 0.004543 and also struggled with the lower rim. The single-seed comparison leaves open how other initializations or longer training would affect the ranking. [Gallery](Artifacts/session04_bottleneck_and_error_maps/capacity_comparison.png) · [Per-bottle errors](Artifacts/session04_bottleneck_and_error_maps/validation_predictions.csv) · [Epoch histories](Artifacts/session04_bottleneck_and_error_maps/results.json)

### Can I find a change when I know exactly where I made it?

I added 0.30 to each RGB channel in rows 61–65 and columns 61–65 of a copy of bottle 195, using zero-based coordinates. The raw input change inside the square averaged 0.300. The average absolute change in the reconstruction inside that square was 0.00623, 0.00424 and 0.00448 for the 16-, 64- and 256-value codes. All three decoders reproduced little of this particular change. [Measured responses](Artifacts/session04_bottleneck_and_error_maps/results.json)

For the heatmaps I used the same 64-value checkpoint on both inputs. The absolute-error map measures mean absolute RGB difference. My structural dissimilarity map uses Gaussian-weighted local SSIM in each RGB channel and averages (1 − SSIM) / 2. Each column shares its display scale across the two photos, and the cross marks the maximum before display scaling. [Paired diagnostic](Artifacts/session04_bottleneck_and_error_maps/mark_diagnostic.png) · [Original SSIM paper](https://ece.uwaterloo.ca/~z70wang/publications/ssim.html)

| Map | Mean in the 25 pixels before marking | Mean after marking | Highest score on the marked photo | Location of that peak (x, y) |
|---|---:|---:|---:|---|
| Absolute RGB error | 0.01687 | 0.27889 | 0.50123 | (27, 90), lower-left rim |
| Structural dissimilarity | 0.00951 | 0.47585 | 0.77916 | (38, 109), lower rim |

The square stands out in both maps, and the SSIM response extends into the surrounding pixels. Meanwhile each map’s maximum stayed at its original rim location. A maximum-only score changed from 0.50168 to 0.50123 for absolute error and from 0.77897 to 0.77916 for structural dissimilarity. This example shows how a local change can be visible while barely moving the image maximum. It supplies no estimate of sensitivity to real defects. For Session 05 I’ll keep the 64-value checkpoint and compare whole-image and top-1% aggregation before calibrating a review threshold.

## Session 05 · When does a bottle go to review?

I fixed the 128-pixel, 64-value bottle checkpoint and chose the mean of the largest 1% of absolute RGB pixel errors before reading the 32 good calibration bottles. At 128 × 128, rounding up gives 164 pixels. I also measured the whole-image average. Each method received its own linearly interpolated 95th-percentile threshold. Scores strictly above the saved full-precision threshold trigger Review. All other scores receive Pass. [Executed notebook](05_Anomaly_Score_Calibration.ipynb) · [Frozen rules and checkpoint fingerprint](Artifacts/session05_score_calibration/thresholds.json)

| Scoring rule | Review threshold (rounded) | Calibration reviews | Good validation bottle 195 | With artificial mark |
|---|---:|---:|---:|---:|
| Highest 1% mean (primary) | 0.203274 | 2/32 | 0.321255 | 0.323488 |
| Whole-image mean | 0.022978 | 2/32 | 0.033966 | 0.034565 |

Both rules sent the original good bottle 195 for review. The mark raised both scores, but its presence did not change either decision. On good calibration bottle 132, the primary score was 0.207022 and the whole-image mean was 0.021379. Only the localized score crossed its own boundary. Bottle 007 passed both rules. I independently replayed both scores on all 32 calibration images and verified the two thresholds and probe scores. [Per-bottle decisions](Artifacts/session05_score_calibration/calibration_scores.csv) · [Score distributions](Artifacts/session05_score_calibration/calibration_distribution.png)

The nominal false-alarm target was 5%. Two calibration reviews correspond to 6.25% on the images used to set the rule. Independent false-positive rate, defect recall and AUROC remain for the locked benchmark. Session 06 can compare this reconstruction detector with a normal-patch feature bank.

## Session 06 · How unfamiliar is this patch?

I used a frozen ImageNet ResNet-18 on the same 128 × 128 whole-image inputs. I kept intermediate feature maps from layer2 and layer3, averaged each feature over its neighborhood, aligned both maps to the 16 × 16 grid and concatenated their normalized channel vectors. I sampled 4,096 of the 37,376 candidate patches from the 146 good fitting bottles with seed 404. Each bank row has 384 float32 values and the full bank tensor occupies 6.0 MiB. Its saved indices resolve each row back to a fitting photo and grid location. [Executed notebook](06_ResNet_Patch_Features.ipynb) · [Saved patch bank](Artifacts/session06_patch_features/bottle_patch_bank.pt) · [PatchCore paper](https://openaccess.thecvf.com/content/CVPR2022/html/Roth_Towards_Total_Recall_in_Industrial_Anomaly_Detection_CVPR_2022_paper.html)

For each query location I find the exact nearest stored vector and take its Euclidean distance. I average the three highest native-grid scores and interpolate the native heatmap for display. Three patches cover a coarser grid than the 164 pixels used by the autoencoder, and the detectors measure different quantities. For example, the top-left patch of validation bottle `168.png` matched the top-left patch of fitting bottle `025.png` at distance 0.03243. That match traces a single feature back to an actual good bottle. [Model and distance implementation](patch_detector.py) · [Thresholds, bank fingerprint and example match](Artifacts/session06_patch_features/results.json)

| Detector | Review boundary | Good calibration reviews | Good validation reviews | Median and p95 CPU latency |
|---|---:|---:|---:|---:|
| ResNet patch distance | 0.413018 | 2 / 32 | 1 / 31 | 27.19 ms / 32.39 ms |
| Convolutional reconstruction | 0.203274 | 2 / 32 | 4 / 31 | 4.42 ms / 5.33 ms |

The patch threshold uses the linearly interpolated 95th percentile of the 32 good calibration scores. Each detector reviews a score strictly above its own full-precision boundary. Timings use four CPU threads and 31 preprocessed images scored one at a time after warm-up. They include model inference, map generation and score pooling. [Paired scores](Artifacts/session06_patch_features/paired_scores.csv) · [Timing details](Artifacts/session06_patch_features/results.json)

Clean bottle `195.png` scored 0.3304 on patch distance and passed. Adding the same 5 × 5 mark as Session 04 raised the score to 0.7144 and moved the strongest feature response to the center. The autoencoder's score moved from 0.3213 to 0.3235 and both versions went to review. The patch map highlights a broader area around the mark because a feature summarizes a neighborhood. These examples cover good bottles and one synthetic change. Session 07 will measure AUROC, false positives and defect recall on the reserved official test set. [Paired heatmaps](Artifacts/session06_patch_features/paired_heatmaps.png)

## Session 07 · What happens at the calibrated threshold?

I used 360 official test photos across bottle, carpet and screw. I kept the bottle checkpoints and both prior bottle thresholds. I calibrated the dense bottle model on the same good calibration set. For carpet and screw I fitted new 128-pixel convolutional models and separate 4,096-row patch banks. The good fitting, validation and calibration splits were 196/42/42 for carpet and 224/48/48 for screw. I saved the detector hashes, manifests and thresholds before opening official test images. [Locked protocol](Artifacts/session07_locked_benchmark/locked_protocol.json) · [Executed notebook](07_Locked_MVTec_Benchmark.ipynb)

| Category | Detector | Image AUROC | Pixel AUROC | Pixel AP | False positives / good | Defects caught / defective |
|---|---|---:|---:|---:|---:|---:|
| Bottle | Dense | 0.983 | 0.901 | 0.502 | 4 / 20 | 61 / 63 |
| Bottle | Convolutional | 0.908 | 0.821 | 0.277 | 2 / 20 | 49 / 63 |
| Bottle | Patches | 0.996 | 0.968 | 0.573 | 1 / 20 | 61 / 63 |
| Carpet | Convolutional | 0.402 | 0.559 | 0.028 | 0 / 28 | 2 / 89 |
| Carpet | Patches | 0.941 | 0.971 | 0.444 | 8 / 28 | 82 / 89 |
| Screw | Convolutional | 0.925 | 0.822 | 0.033 | 0 / 41 | 10 / 119 |
| Screw | Patches | 0.654 | 0.789 | 0.028 | 4 / 41 | 42 / 119 |

Pixel metrics use the same 128 × 128 evaluation grid across methods. Each downsampled mask cell is positive if its source bin contains a positive pixel. I report pixel average precision alongside AUROC because defects occupy a small fraction of pixels. The 0.822 pixel AUROC and 0.033 pixel AP for the screw autoencoder illustrate how differently these measures can describe sparse defects. [Full metrics and macro averages](Artifacts/session07_locked_benchmark/metrics.json)

The largest gap was carpet. On the color defect in `test/color/000.png`, the convolutional score was 0.197 against a 0.229 threshold. Patch distance was 1.032 against a 0.460 threshold. The patch detector caught 82 of 89 carpet defects and also sent 8 of 28 good carpets for review. Screw shows a different problem: the autoencoder ranked defects comparatively well, but the fixed threshold captured only 10 of 119. This is why I need both ranking metrics and measured operating decisions. [All 803 model–photo decisions](Artifacts/session07_locked_benchmark/test_predictions.csv)

The case gallery follows one false alarm, one difficult defect and one localized detection per category. Both methods missed `thread_side/021.png` on screw. For `thread/008.png` on carpet, both flagged the part, and the feature heatmap concentrated around the loose thread. The saved score maps and masks support replay of the pixel measurements. [Test gallery](Artifacts/session07_locked_benchmark/benchmark_cases.png)

## Session 08 · From benchmark to local inspection

I built a browser interface that runs both locked Session 07 detectors on the local CPU. It loads and checks the protocol, convolutional checkpoints and patch banks. For each selected category, it shows both model scores, their own review thresholds and their decisions. The decision uses the full score before display rounding. There is no threshold adjustment in the demo. [Demo launcher](inspection_demo.py) · [Locked protocol](Artifacts/session07_locked_benchmark/locked_protocol.json)

I included two benchmark examples per category and an upload option for PNG, JPEG or WebP. The app shows the 128 × 128 model input, the chosen detector’s heatmap or overlay, and the convolutional reconstruction. Each detector’s color scale runs from zero to twice its category-specific image threshold, with clipping for display. The rendered map does not enter the decision. The included carpet color defect illustrates a disagreement from Session 07: the autoencoder passes it and the patch detector sends it for review. [Inspection screenshot](Artifacts/session08_inspection_demo/inspection_lab.png) · [Sample provenance](inspection_web/samples.json)

I replayed all 360 official test photos one at a time and compared 720 decisions with the batch predictions from Session 07. Every decision matched. The largest absolute score difference was 0.000000954 and the largest map value difference was 0.0000124, consistent with floating-point differences between batch-one and batched inference. Median CPU scoring time across the replay was 4.0 ms for the autoencoder and 26.1 ms for the patch detector, excluding image decoding and browser rendering. I also checked all six packaged samples, the upload and invalid-image paths, detector and view switching, and the 375-pixel portrait and 812-pixel landscape layouts in Chrome. [Validation record](Artifacts/session08_inspection_demo/demo_validation.json)
