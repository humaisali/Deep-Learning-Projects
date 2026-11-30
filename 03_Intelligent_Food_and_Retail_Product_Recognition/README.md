# Project 03 · Intelligent Food and Retail Product Recognition

This project recognizes a single dish in a photo. I compared training ResNet-18 from scratch with transfer learning on Food-101, selected MobileNetV3-Large for a browser demo, and extended its classifier with public photos of biryani and haleem. Recognizing a packaged retail product will require a dataset with product-level labels.

[Compare validation results across Sessions 02–06](#session-06--mobile-model-selection) · [See the official test results](#session-07--try-the-food-recognizer) · [See the Pakistani dish extension](#session-08--adding-biryani-and-haleem)

## Session 01 · Auditing Food-101

I decoded all **101,000 photos**. Twenty-two official training entries had exact matches in the test set, and four more had conflicting dish labels. After setting those aside, I froze a split of **65,624 training**, **10,100 validation**, and **25,250 test** photos. The ResNet-18 timing run reached 12.03 training images per second at 160 × 160 on my laptop CPU. [Session report](PROJECT_REPORT.md) · [Verified split](Artifacts/split_manifest.csv) · [CPU measurements](Artifacts/session1_audit.json)

![Original and center-cropped training photos of ravioli, gyoza, ramen, pho, pizza and bruschetta.](Artifacts/training_gallery.png)

The top row shows the original training photos. The bottom row shows the center crop. Compare the edges of the ramen and pizza photos to see what the model loses when a plate fills the frame. [Exploration notebook](01_Explore_Food_101.ipynb)

## Session 02 · Training ResNet-18 from scratch

![Scratch ResNet-18 learning curves showing training and validation loss falling as validation scores rise over ten epochs.](Artifacts/session02_resnet18_scratch/learning_curves.png)

With randomly initialized weights, the model kept improving through epoch 10 and reached **54.36% validation Top-1**. This is the baseline for the frozen-backbone experiment.

## Session 03 · Freezing the ImageNet backbone

![Frozen ResNet-18 learning curves showing an early rise in validation scores followed by little improvement over ten epochs.](Artifacts/session03_resnet18_frozen/learning_curves.png)

Both runs used a Tesla T4, 65,624 training photos, 224 × 224 crops and ten epochs. I selected each checkpoint by validation macro F1 on the same 10,100 photos. The 25,250 official test photos are reserved for final evaluation.

| ResNet-18 training recipe | Selected epoch | Top-1 | Top-5 | Macro F1 | Ten epochs including validation |
|---|---:|---:|---:|---:|---:|
| Random initialization, all layers trained | 10 | 54.36% | 80.17% | 0.5437 | 64 min 47 s |
| ImageNet backbone frozen, new classifier trained | 7 | 51.81% | 77.98% | 0.5146 | 63 min 44 s |

The frozen model started stronger in the first epoch, but its selected checkpoint finished **2.54 percentage points below the scratch baseline** in Top-1. Freezing the backbone reduced Greek salad predictions called caprese salad from 27 to 3 per 100. Across all dishes the scratch model still had the higher macro F1. [Session report](PROJECT_REPORT.md)

| Session | Executed notebook | Selected weights | Validation details |
|---|---|---|---|
| 02 | [Train from scratch](02_ResNet18_From_Scratch.ipynb) | [Scratch checkpoint](Artifacts/session02_resnet18_scratch/best.pt) | [Metrics and confusion matrix](Artifacts/session02_resnet18_scratch/validation.json) |
| 03 | [Freeze the backbone](03_Frozen_Pretrained_ResNet18.ipynb) | [Frozen-backbone checkpoint](Artifacts/session03_resnet18_frozen/best.pt) | [Metrics and comparison](Artifacts/session03_resnet18_frozen/validation.json) |

## Session 04 · Partial fine-tuning

Starting from the Session 03 epoch-7 checkpoint, I trained each model for three more epochs on the same 224 × 224 crops. I selected the checkpoint with the highest validation macro F1 for each model.

| Trainable layers | Selected additional epoch | Top-1 | Top-5 | Macro F1 |
|---|---:|---:|---:|---:|
| Classifier only | 2 | 58.47% | 82.16% | 0.5829 |
| Final residual stage and classifier | 3 | **63.03%** | **85.63%** | **0.6289** |

Allowing the last stage to adapt yielded 461 more correct predictions on 10,100 validation photos. At the same third epoch, the partially fine-tuned model also led the control by 4.59 percentage points in Top-1. Session 05 continues from these selected partial weights. [Executed notebook](04_Partial_Fine_Tuning.ipynb) · [Session report](PROJECT_REPORT.md) · [Validation results](Artifacts/session04_partial_finetuning/validation.json)

![Session 04 validation photos showing three predictions corrected by partial fine-tuning and three newly introduced errors.](Artifacts/session04_partial_finetuning/paired_changes.png)

The top row shows errors corrected by unfreezing the final stage. The bottom row shows new errors. Across the full validation set, the partial model corrected **869** classifier-only mistakes and introduced **408**.

To reproduce the comparison, open the Session 04 notebook in the same Colab project and run all cells on a GPU. It reads the Session 03 selected weights and validation report, then saves progress after each epoch. The selected weights for both runs are available here. [Classifier-only checkpoint](Artifacts/session04_partial_finetuning/head_only/best.pt) · [Partial fine-tuning checkpoint](Artifacts/session04_partial_finetuning/layer4_and_head/best.pt)

## Session 05 · Full fine-tuning

Starting from the Session 04 checkpoint, I compared three more epochs of partial training with three epochs of full fine-tuning on a Tesla T4. Both models saw the same 224 × 224 crops. Epoch 3 had the highest validation macro F1 for each run.

| ResNet-18 checkpoint | Top-1 | Top-5 | Macro F1 |
|---|---:|---:|---:|
| Session 04 starting weights | 63.03% | 85.63% | 0.6289 |
| Continued partial training | 65.82% | 87.40% | 0.6573 |
| Full fine-tuning | **66.59%** | **87.97%** | **0.6652** |

The full model correctly classified 6,726 of 10,100 validation photos, 78 more than the matched partial model. I selected the full checkpoint as the current ResNet-18 validation reference. The official test split remains reserved. [Executed notebook](05_Full_Fine_Tuning.ipynb) · [Full checkpoint](Artifacts/session05_full_finetuning/full/best.pt) · [Partial checkpoint](Artifacts/session05_full_finetuning/partial/best.pt) · [Session report](PROJECT_REPORT.md)

![Session 05 validation photos showing examples of corrections and regressions after full fine-tuning.](Artifacts/session05_full_finetuning/paired_changes.png)

Against continued partial training, full fine-tuning corrected **202** predictions and introduced **124** new errors. The top row shows examples of corrections and the bottom row shows regressions.

## Session 06 · Mobile model selection

![Validation Top-1 by session: scratch 54.36%, frozen 51.81%, partially tuned 63.03%, fully tuned 66.59%, MobileNetV3-Large 68.82%.](Artifacts/session06_mobile_candidates/validation_progress.png)

Each bar uses the selected checkpoint on the same validation photos. Switching from fully tuned ResNet-18 to MobileNetV3-Large gained **2.23 percentage points** in Top-1 and reduced median CPU inference time from **55.68 to 17.33 ms**.

I selected **MobileNetV3-Large** for the demo. It had the highest validation macro F1 and the shortest median inference time. EfficientNet-B0 produced the smallest export.

| Model | Top-1 | Top-5 | Macro F1 | FP32 size (MiB) | Median (ms) | p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| ResNet-18 | 66.59% | 87.97% | 0.6652 | 43.02 | 55.68 | 80.55 |
| MobileNetV3-Large | 68.82% | 88.51% | 0.6859 | 17.13 | 17.33 | 26.40 |
| EfficientNet-B0 | 66.54% | 87.72% | 0.6620 | 16.60 | 30.23 | 46.58 |

The scores cover all 10,100 validation photos. Latency measures one prepared image on one Colab CPU thread. [Executed notebook](06_Compare_Mobile_Candidates.ipynb) · [Selected weights](Artifacts/session06_mobile_candidates/mobilenet_v3_large/best.pt) · [Measured export](Artifacts/session06_mobile_candidates/mobilenet_v3_large_fp32.ts) · [Session report](PROJECT_REPORT.md)

## Session 07 · Try the food recognizer

I exported the selected MobileNetV3-Large to ONNX and scored the locked classifier once on all 25,250 official Food-101 test photos. It reached **72.95% Top-1, 92.10% Top-5 and 0.7269 macro F1**. The FP32 model is 16.51 MiB. [Executed notebook](07_Export_Evaluate_and_Demo.ipynb) · [Test results](Artifacts/session07_deployment/test_results.json) · [ONNX model](Artifacts/session07_deployment/food101.onnx)

![Ranks of the correct dish on the official test split: 18,421 first, 4,835 second through fifth, and 1,994 outside the top five.](Artifacts/session07_deployment/test_ranks.png)

Showing five suggestions surfaced the correct dish on **4,835 additional photos**. This session evaluated the locked model on the official test split. The Session 06 comparison used the validation split. [Per-photo test predictions](Artifacts/session07_deployment/test_predictions.csv)

From this project directory, install the demo dependencies with `python -m pip install numpy pillow onnxruntime`, then run `python food101_demo.py`. Open `http://127.0.0.1:7860` on the same computer and choose a photo of a single dish. To try the responsive interface on a phone on your trusted Wi-Fi, start the server with `--host 0.0.0.0` and open the laptop's LAN address on port 7860. The laptop performs inference. In Colab the optional last cell accepts a photo upload. [Demo server](food101_demo.py) · [Shared preprocessing and inference](food101_inference.py)

## Session 08 · Adding biryani and haleem

I extended MobileNetV3-Large to **103 dishes**. It correctly classified 118 of 120 biryani photos and all 120 haleem photos on a held-out public dataset split. On the same 10,100 original validation photos, Top-1 went from 68.80% to 68.45% when the two new labels entered the competition. The published Session 07 demo serves the 101-class model. [Executed extension notebook](08_Pakistani_Dish_Extension.ipynb) · [103-class checkpoint](Artifacts/session08_pakistani_extension/best.pt) · [Session report](PROJECT_REPORT.md)

![First predictions on 240 held-out photos: 118 biryani correct, two biryani called haleem, and all 120 haleem correct.](Artifacts/session08_pakistani_extension/dish_predictions.png)

Both errors were biryani photos called haleem. On the original Food-101 validation set, the two new labels displaced **36** previously correct predictions. The public collection has no meal or restaurant IDs, so performance on photos from independent kitchens remains an open question. [Held-out dish predictions](Artifacts/session08_pakistani_extension/local_test_predictions.csv) · [Paired Food-101 predictions](Artifacts/session08_pakistani_extension/original_validation_predictions.csv)

To reproduce, run the notebook in the project’s Colab folder with a T4 or launch JupyterLab from the local project directory. It uses the Session 01 manifest, the Session 06 checkpoint and the existing Food-101 dataset. On the first run it downloads the public Pakistani photo archive and verifies its checksum. The recorded run used the laptop CPU. [Public dataset](https://www.kaggle.com/datasets/useractivated/dataset) · [Evaluation and timings](Artifacts/session08_pakistani_extension/evaluation.json)

## Reproducing the early sessions

### Run Session 01 locally

Use Python 3.14 and launch JupyterLab from this project folder. The checked-in manifest uses image paths relative to `Dataset/food-101`. The raw photos and source archive belong in the local `Dataset` directory.

1. Install the notebook dependencies with `python -m pip install -r requirements.txt`.
2. Download Food-101 into the local `Dataset` folder. I used the Kaggle ZIP. Run `python prepare_food101.py Dataset/food-101.zip` from this project folder. The helper opens the nested ZIP, handles the older archive's 4 GiB offset wrap, and checks each file against its stored CRC before writing. Existing identical files are reused. [Food-101 on Kaggle](https://www.kaggle.com/datasets/dansbecker/food-101)
3. Check that `Dataset/food-101/meta/train.txt` and `Dataset/food-101/images/ramen/` exist. If using the authors' `tar.gz` archive instead, extract it to the same directory. [Official Food-101 dataset](https://data.vision.ee.ethz.ch/cvl/datasets_extra/food-101/)
4. Start `python -m jupyterlab`, open [01 · Explore Food-101](01_Explore_Food_101.ipynb), and run the cells in order. Rerunning reads all 101,000 photos and regenerates the session artifacts. The timings will depend on your machine.

### Choosing the first model

ResNet-18 lets me test random initialization, frozen pretrained features, and fine-tuning with a common architecture. For an alternative starting point, DucLeTrong trains InceptionV3 with Keras on Food-101. Yueyang Yin uses MobileNetV3-Large, PyTorch Lightning, and ONNX export for a compact classifier. I’ll return to the mobile alternative after the ResNet experiments. [InceptionV3 implementation](https://github.com/DucLeTrong/food101-classification) · [MobileNetV3 implementation](https://github.com/yueyang-yin/food-101)


### Run Session 02 in Colab

Open the scratch baseline from the Project 03 folder in My Drive under Colab Notebooks. Select a GPU runtime and run the notebook. Allow Colab to mount Drive when prompted. The setup caches the verified official archive in Drive and extracts JPEGs onto runtime storage. The class map and split manifest come from Session 01.

The baseline uses 224 × 224 crops, 65,624 training photos and 10,100 validation photos. A short GPU benchmark sets the epoch count. Running again resumes the latest completed epoch. After training, the best weights, validation metrics, confusion matrix and learning curves are in `Artifacts/session02_resnet18_scratch/`. Those files can be copied back into the matching local project directory. [Session 02 notebook](02_ResNet18_From_Scratch.ipynb)

To reproduce from a fresh clone in Colab, copy this project folder into My Drive → Colab Notebooks and set `PROJECT` in the setup cell to its exact Drive path. Session 05 uses `Project 03: Intelligent Food and Retail Product Recognition`. The setup cell checks for `colab_food101.py` in that folder. Open the notebook with a GPU runtime. Keep the included `Artifacts` directory and both preparation scripts in the project. Session 03 reads the saved Session 02 validation report. Each notebook writes its own resume checkpoint to Drive. The published `best.pt` files contain the full selected model weights, class order and configuration.
