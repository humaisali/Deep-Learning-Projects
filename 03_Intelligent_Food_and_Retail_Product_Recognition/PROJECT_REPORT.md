# Project 03 · Session notes

## Session 01 · Food-101 audit and CPU training budget

I wanted a split I could reuse for every model and a realistic starting point for training on my laptop. I checked the 101,000 Food-101 photos from the supplied Kaggle ZIP against the authors’ train and test lists. The preparation helper verified the archive entries and reused matching files from the earlier partial extraction. [Preparation script](prepare_food101.py) · [Executed notebook](01_Explore_Food_101.ipynb)

### Two reasons to set a photo aside

I found 58 groups of identical decoded images, covering 118 files. In the baby back ribs class, training file `620996.jpg` has the same pixels as official test file `620997.jpg`. Learning from the training copy could reward the model for remembering that photo during evaluation. I excluded the training copy. I found 22 training entries like this.

Four other entries formed two pairs with conflicting labels. The same photo appeared under `omelette` and `pancakes`, and another appeared under `prime_rib` and `steak`. The pixels alone give me no basis to choose the intended label from the metadata. I excluded both entries in each pair. For same-label duplicates inside the training pool, I kept each group in a single split. This check detects exact decoded RGB matches. Edited crops and similar shots of the same meal would require a separate near-duplicate review.

| Use | Photos | Photos per dish |
|---|---:|---:|
| Training | 65,624 | 647–650 |
| Validation | 10,100 | 100 |
| Official test | 25,250 | 250 |
| Excluded from the official training pool | 26 | Varies |

I saved the class order and split assignments, then independently checked official membership and confirmed that no exact RGB match crosses the three active splits. Test photos were read for file integrity and duplicate detection only. [Class map](Artifacts/class_map.json) · [Split manifest](Artifacts/split_manifest.csv)

### What resizing changes

Three input photos were grayscale. Converting every input to RGB gives the model three channels consistently. In the gallery, the original pizza has a visible outer crust. The crop keeps the toppings but cuts off much of the rim. That makes a difference if the whole outline is useful for distinguishing dishes. [Originals and center crops](Artifacts/training_gallery.png)

In the ramen example, a 384 × 512 photo became a tensor of shape `(3, 224, 224)`. At the center, the RGB values `(131, 132, 56)` scaled to approximately `(0.514, 0.518, 0.220)`. Subtracting the ImageNet channel means and dividing by their standard deviations gave `(0.125, 0.275, −0.828)`. The negative blue value means this channel is below its reference mean.

### Choosing the first training budget

I measured the cost of one ResNet-18 training update, from reading a JPEG through backpropagation and the optimizer step. Both input sizes used the same training photos and random initialization. The machine was an Intel Core i7-8650U with CPU PyTorch, four compute threads, and batches of eight. I warmed up for three batches, then timed twelve batches per size. The files were recently read. The epoch figures below are projections from those short runs.

| Input crop | Measured images/s | Median time per batch | Estimated full training epoch | Estimated 2,525-image training epoch |
|---|---:|---:|---:|---:|
| 224 × 224 | 6.75 | 1.14 s | 162.1 min | 6.2 min |
| 160 × 160 | 12.03 | 0.68 s | 90.9 min | 3.5 min |

I’ll run Session 02 on a Colab GPU with **224 × 224 crops, all 65,624 training images, and all 10,100 validation images**. The larger crop keeps more input pixels for fine details, and using every eligible photo gives the scratch model more examples per dish. The test set stays reserved. Session 02 measures the assigned GPU, chooses a time budget, and saves its progress to Drive after each epoch.

The 160-pixel pilot figures above are the measured laptop alternative. [Session 02 notebook](02_ResNet18_From_Scratch.ipynb)

## Session 02 · Train ResNet-18 from scratch

I trained every layer on 65,624 photos at 224 × 224. Across ten epochs, validation Top-1 accuracy rose from 11.16% to 54.36%. Epoch 10 had the highest validation macro F1 (0.5437) and reached 80.17% Top-5. Reloading the selected weights reproduced the validation confusion matrix. Among the 100 Greek salad photos, 27 were classified as caprese salad. This is the specific mistake I want to revisit after transfer learning. [Validation results](Artifacts/session02_resnet18_scratch/validation.json)

Colab reported a Tesla T4. Dataset staging took 6 minutes 12 seconds, and the ten epoch timers summed to 64 minutes 47 seconds. With batches of 64, each epoch required 1,026 training updates and 158 validation batches. The short GPU training benchmark measured 202.85 images per second and projected 5.39 minutes of training per epoch. The recorded epoch average of 6.48 minutes included validation. The notebook did not record GPU utilization or separate JPEG decoding from GPU computation. The final verification and export cell took another 57 seconds. [Executed baseline](02_ResNet18_From_Scratch.ipynb)

## Session 03 · Freeze the pretrained backbone

I trained the 51,813 parameters of a new classifier and kept the ImageNet backbone and its batch-normalization statistics fixed. I used the same split, crop, optimizer settings and ten epochs as Session 02. The best macro F1 came at epoch 7. When I reloaded that head, it reproduced the validation confusion matrix. [Executed notebook](03_Frozen_Pretrained_ResNet18.ipynb)

The selected model reached 51.81% Top-1, 77.98% Top-5 and 0.5146 macro F1. The scratch model led by 2.54 percentage points in Top-1. The frozen model called 3 Greek salads caprese salad, down from 27. Its largest error went in a different direction. In total, 44 of 100 hamburgers were called pulled pork sandwiches. These runs change both the initial weights and which layers can learn, so the difference cannot be attributed to initialization alone.

The T4 spent 54.74 minutes in training and 8.99 minutes in validation. Together that was only about one minute faster than Session 02. Every augmented crop still needed decoding and a full forward pass. The log separates training from validation but does not isolate CPU data loading from GPU computation. The next planned experiment is partial fine-tuning. [Session 03 report](Artifacts/session03_resnet18_frozen/validation.json) · [Learning curves](Artifacts/session03_resnet18_frozen/learning_curves.png)

## Session 04 · Does adapting the last residual stage help?

I started both runs from the Session 03 epoch-7 checkpoint. Each saw the same shuffled crops across three additional epochs on a Tesla T4. In the control, only the 51,813 classifier parameters could learn. In the second run, I also trained the last two residual blocks, bringing the total to 8,445,541 trainable parameters. I gave the classifier a learning rate of 0.003 in both runs and the pretrained stage a smaller rate of 0.0003. Batch-normalization running statistics stayed fixed. [Executed notebook](04_Partial_Fine_Tuning.ipynb)

| Validation checkpoint | Additional epoch | Top-1 | Top-5 | Macro F1 |
|---|---:|---:|---:|---:|
| Session 03 starting weights | 0 | 51.81% | 77.98% | 0.5146 |
| Classifier only, highest macro F1 | 2 | 58.47% | 82.16% | 0.5829 |
| Classifier only, final epoch | 3 | 58.44% | 82.17% | 0.5809 |
| Final residual stage and classifier, highest macro F1 and final epoch | 3 | 63.03% | 85.63% | 0.6289 |

More classifier training already improved Top-1 from 51.81% to 58.44% at epoch 3. Unfreezing the final stage added another 4.59 percentage points at that same epoch. Across all three epochs, the recorded training and validation loops took 19.77 minutes for the control and 18.36 minutes for partial fine-tuning. These timings cover one run per setting and exclude staging and final checkpoint verification. [Epoch metrics and confusion matrices](Artifacts/session04_partial_finetuning/validation.json)

Comparing the selected checkpoints photo by photo, partial fine-tuning corrected 869 mistakes and introduced 408, for a net gain of 461. Hamburgers called pulled pork sandwiches fell from 44 per 100 at the start to 9 in the control and 3 with partial fine-tuning. Greek salads called caprese salad went from 3 at the start to 9 in both selected models. The overall gain came with a persistent error on that dish pair. [Per-photo predictions](Artifacts/session04_partial_finetuning/validation_predictions.csv) · [Examples of corrections and regressions](Artifacts/session04_partial_finetuning/paired_changes.png)

As an export check, I rebuilt both validation confusion matrices from the 10,100 saved predictions. I also loaded both published checkpoints on CPU and compared 16 photos against the T4 predictions. The partial model matched all 16. The control matched 15. For pizza image `3314176.jpg`, the CPU model ranked pizza 0.0055 logit units above grilled cheese sandwich, which the T4 had ranked first. The table uses the recorded T4 results.

Session 04 is complete. In Session 05 I plan to compare full fine-tuning with this partial model. The 25,250 official test photos remain reserved for final evaluation.

## Session 05 · Can the earlier layers improve on partial fine-tuning?

I started both models from the selected Session 04 checkpoint and trained for three more epochs on the same 65,624 photos. The partial model updated the classifier and last residual stage. The full model also updated the earlier layers. I gave those earlier layers a small initial learning rate of 0.00003 to adjust their pretrained features gradually. The last stage started at 0.0003 and the classifier at 0.003 in both runs. Each rate halved after each epoch, and batch-normalization running statistics stayed fixed. [Executed notebook](05_Full_Fine_Tuning.ipynb)

| Validation checkpoint | Additional epoch | Top-1 | Top-5 | Macro F1 | Training and validation time |
|---|---:|---:|---:|---:|---:|
| Session 04 starting weights | 0 | 63.03% | 85.63% | 0.6289 | — |
| Continued partial training | 3 | 65.82% | 87.40% | 0.6573 | 20.37 min |
| Full fine-tuning | 3 | 66.59% | 87.97% | 0.6652 | 19.36 min |

Both runs had their highest validation macro F1 at the final epoch. Continuing partial training gained 2.79 percentage points in Top-1 over the starting checkpoint. Updating the earlier layers added 0.77 points over that matched control. The timings sum the three training and validation loops on a Tesla T4. They exclude data staging and final checkpoint verification and represent one run per recipe. [Epoch metrics and confusion matrices](Artifacts/session05_full_finetuning/validation.json)

On the same 10,100 validation photos, full fine-tuning corrected 202 mistakes made by the partial model and introduced 124. Greek salads called caprese salad fell from 9 per 100 at the start to 4 with continued partial training and 3 with full training. Hamburgers called pulled pork sandwiches went from 3 per 100 to 6 in both runs. [Per-photo predictions](Artifacts/session05_full_finetuning/validation_predictions.csv) · [Examples of corrections and regressions](Artifacts/session05_full_finetuning/paired_changes.png)

I verified that the exported predictions follow the Session 01 validation manifest and reproduced both confusion matrices, Top-1 scores, macro F1 scores and paired counts. The Top-5 results come from the notebook's saved evaluation. I carry the full checkpoint forward as the ResNet-18 reference for later model comparisons. The 25,250 official test photos remain reserved. [Selected full checkpoint](Artifacts/session05_full_finetuning/full/best.pt) · [Partial control checkpoint](Artifacts/session05_full_finetuning/partial/best.pt)

## Session 06 · Which model should go into the demo?

I trained ImageNet-pretrained MobileNetV3-Large and EfficientNet-B0 on the same 65,624 training photos at 224 × 224. Each had one classifier-only epoch followed by three full fine-tuning epochs on a Tesla T4. Both had their highest validation macro F1 at epoch 4. The Session 05 ResNet-18 had a different training history and served as my deployment reference. [Executed notebook](06_Compare_Mobile_Candidates.ipynb)

| Model | Top-1 | Top-5 | Macro F1 | FP32 size (MiB) | Median (ms) | p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| ResNet-18 | 66.59% | 87.97% | 0.6652 | 43.02 | 55.68 | 80.55 |
| MobileNetV3-Large | 68.82% | 88.51% | 0.6859 | 17.13 | 17.33 | 26.40 |
| EfficientNet-B0 | 66.54% | 87.72% | 0.6620 | 16.60 | 30.23 | 46.58 |

My selection rule kept models within 0.01 macro F1 of the best score, then favored the shortest median latency. Only MobileNetV3-Large qualified. It gained 2.23 percentage points in Top-1 over ResNet-18, used about 60% less export space, and ran about 3.2 times as fast by median latency. EfficientNet-B0 saved another 0.53 MiB but took about 13 ms longer per image than MobileNetV3-Large. I carry MobileNetV3-Large forward for ONNX export and device testing. The 25,250 test photos remain reserved. [Comparison and class-level confusion matrices](Artifacts/session06_mobile_candidates/comparison.json) · [Per-photo predictions](Artifacts/session06_mobile_candidates/validation_predictions.csv)

I benchmarked the three FP32 TorchScript exports on one Colab CPU thread, batch size one, with 10 warm-up calls and 100 timed calls per model in interleaved order. Median describes a typical call and p95 describes a slower one. JPEG decoding and preprocessing are outside the timer. Phone latency still needs a device measurement. I checked the saved timings and reconstructed Top-1, macro F1 and the confusion matrices from the validation predictions. [MobileNetV3-Large export](Artifacts/session06_mobile_candidates/mobilenet_v3_large_fp32.ts) · [EfficientNet-B0 export](Artifacts/session06_mobile_candidates/efficientnet_b0_fp32.ts) · [ResNet-18 export](Artifacts/session06_mobile_candidates/resnet18_fp32.ts)

## Session 07 · Held-out evaluation and upload demo

I froze the Session 06 MobileNetV3-Large checkpoint and exported a single FP32 ONNX graph. On one validation image per dish, the demo input tensor matched the original torchvision transform within 0.000001 per value. The top class matched PyTorch on all 101 images, and the largest absolute logit difference was about 0.000021. I saved the checkpoint, export, labels and split hashes before opening the test results. [Deployment record](Artifacts/session07_deployment/deployment.json)

The official test split contains 250 photos for each of the 101 dishes. The model placed the correct dish first on **18,421 of 25,250** photos and reached **72.95% Top-1, 92.10% Top-5 and 0.7269 macro F1**. I rebuilt the scores and confusion matrix from the saved top-five guesses. Rerunning the notebook with the same deployment reads the saved test report. [Per-photo predictions](Artifacts/session07_deployment/test_predictions.csv) · [Test metrics and confusion matrix](Artifacts/session07_deployment/test_results.json)

ONNX Runtime on the Windows laptop CPU took **10.43 ms median and 12.97 ms p95** over 100 timed forward passes on one prepared 224 × 224 image, with one CPU thread and ten warm-ups. This excludes upload and image preparation. The browser sends the photo to the laptop and presents five class scores. An unfamiliar dish can receive a high score because the classifier always chooses among its 101 labels. Direct phone inference and its latency remain unmeasured. [Session notebook](07_Export_Evaluate_and_Demo.ipynb) · [Browser interface](food101_demo.html)

The next session extends the label set with local Pakistani dishes. I will need labeled photos and a way to keep pictures from the same meal or photo session together when splitting the data.

## Session 08 · Can I add biryani and haleem while retaining Food-101 accuracy?

I used the two collections in useractivated’s public Pakistani Dishes Dataset on Kaggle. Each contributed explicitly labeled biryani and haleem photos. I kept the original file paths in the image audit. The Kaggle listing credits the image contents to their original authors. The source ZIP has SHA-256 `f08f512ce64e81b4151c43f7f3a1c12a633de524f8145e0bd019b72cabf20a7c`. Nihari and chapli kebab still need explicitly labeled examples. [Source dataset](https://www.kaggle.com/datasets/useractivated/dataset) · [Image audit](Artifacts/session08_pakistani_extension/public_image_audit.csv)

| Dish | Source photos | Duplicate photos set aside | Train | Validation | Test |
|---|---:|---:|---:|---:|---:|
| Biryani | 865 | 67 | 558 | 120 | 120 |
| Haleem | 865 | 63 | 562 | 120 | 120 |

I grouped likely copies by perceptual hash, including rotated and reflected versions, and kept one photo per group. I checked decoded pixels against the Food-101 manifest and found no exact overlap. The source lacks meal and restaurant IDs. Different shots of one meal or differently cropped copies could still cross splits, so this test measures recognition within the public collection. [Notebook](08_Pakistani_Dish_Extension.ipynb)

I copied the selected Session 06 MobileNetV3-Large and trained two additional output rows on its frozen image features. During training I mixed the 1,120 new training photos with 20 original training photos from each of the 101 dishes. This technique, called replay, teaches the new outputs to give low scores to familiar dishes. Partial fine-tuning could adapt the features to finer differences, but it would also change the features used by all 101 original outputs. I selected an epoch using the average of Food-101 validation Top-1 and mean recall on the two new validation classes, giving each task equal weight.

Epoch 7 of 8 had the highest selection score. All 103 labels competed for every prediction. The held-out biryani and haleem photos came from the same public archive as the training photos. On these 240 examples, Top-1 was **99.17%** and Top-5 was **100%**. Both errors were biryani photos predicted as haleem. [Held-out predictions](Artifacts/session08_pakistani_extension/local_test_predictions.csv)

| Evaluation split | Images | Model | Top-1 | Top-5 |
|---|---:|---|---:|---:|
| Original Food-101 validation | 10,100 | 101 labels, rerun on CPU | 68.80% | — |
| Same original validation | 10,100 | 103 labels | 68.45% | 88.37% |
| Biryani test | 120 | 103 labels | 98.33% | 100% |
| Haleem test | 120 | 103 labels | 100% | 100% |

The two added scores displaced 36 correct Food-101 predictions, including six paella and five ramen photos. The original 101 output rows and the backbone matched the base checkpoint exactly. Accuracy still fell because a new score can rank ahead of every original score. Across all 10,340 validation photos and all 103 labels, Top-1 was 69.15% and macro F1 was 0.6882. I used the original validation split for this paired comparison and kept the Session 07 official test result tied to its original model. [Paired validation predictions](Artifacts/session08_pakistani_extension/original_validation_predictions.csv) · [Evaluation record](Artifacts/session08_pakistani_extension/evaluation.json)

I reloaded the 16.70 MiB checkpoint and reproduced a saved prediction from its source JPEG. On one laptop CPU thread, FP32 PyTorch inference on a prepared 224 × 224 input took 25.35 ms median and 31.46 ms p95 across 100 calls after 10 warm-ups. The Session 07 timing used ONNX Runtime, so these timings cover different inference engines. Photos from independent kitchens would provide a separate check before deploying the extension. [Checkpoint](Artifacts/session08_pakistani_extension/best.pt)
