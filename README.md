# Inspection and evidence edition

Start with Start.cmd on Windows. The Inspections tab uses the bundled xBD dataset only. It works from computed scores in results/rankings.csv and never calls a random data generator. Its ranking is independent of the currently open Assessment tile. Uploads and regional NASA scenes never enter the benchmark.

- Select a held-out event, ranking method and inspection fraction. Download PDF creates the selected event report. Both events produces a five-page comparison at the 10% cutoff using hybrid rankings. Each report includes seven methods, three budget cutoffs, counts, ground truth, imagery and limitations.
- Building CSV includes the full ranked selection and its proximity order. UID links a selection to the source annotation. Local browser notes are private and separate from ground truth. No visits are claimed to have taken place.
- Priorities maximize the sum of ranking scores subject to an equal cost per footprint and the chosen cutoff. The proximity order starts at the first selected building, choosing the nearest unused point and retaining priority order if shorter. Separations use a spherical Earth radius of 6,371 km and mean pre-event polygon vertex positions. These are straight-line distances only. No fabricated routes, road availability, facilities, staffing, costs or arrival times are used.
- DINOv2 patch change is (1 - cosine similarity) / 2 at 518 px input, interpolated to 256 px. Local grayscale SSIM is computed with a Gaussian window. The feature forest uses paired color statistics and both change scores. Hybrid is the equal mean of within-event percentile ranks for SSIM, DINOv2, feature forest and the balanced Siamese severe score. It is a transductive ranking that requires the event cohort. It is not a calibrated probability or a new segmentation mask.
- Run python research/pilot.py and python hybrid.py to regenerate ranking features and scores from the supplied data. The bundled frozen DINOv2 encoder is a general vision model. Training the other neural networks with Train.cmd creates independent experiments and does not replace the supplied results. Restart the server after regenerating data. Run python -m pytest -q for checks including held-out label perturbation. For a manual browser check install Playwright and a Chromium browser separately.
- The five-tile events are too small for operational conclusions. The comparison across these two already examined events is exploratory. An untouched independent benchmark is required for publication claims.

# REVAMP | DisasterIQ research workstation

Standalone adaptation. No upstream checkout, API key or training required for the included demo. For noncommercial research only. Keep on localhost. The system has poor cross-event performance. Never infer that a location is safe from a blank prediction.

## Run on Windows

1. Extract the entire folder to a short path such as C:\REVAMP. Use 64-bit Python 3.12.
2. Double-click Start.cmd. The first run installs packages in .venv and needs an internet connection and several GB of free space. If nvidia-smi is detected the launcher tries the PyTorch CUDA 12.6 build. Actual training falls back to CPU when torch.cuda.is_available() is false. For driver or installer problems, run Setup.cmd from a terminal to see errors. To choose the CPU wheels manually use the commands below in a fresh virtual environment.
3. Open http://127.0.0.1:8765 if the browser did not open. Keep the terminal open. Stop with Ctrl+C.
4. Train.cmd is optional. It runs both event folds, writes separate outputs to runs/ and leaves the bundled models intact. The first transfer retraining downloads torchvision weights. Inference is intentionally CPU-based for portability. The optional CUDA training path has not been tested on a Windows GPU.

## Manual setup

Run from this folder in a Python 3.12 virtual environment.

    python -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
    python -m pip install -r requirements.txt
    python server.py

## Demo

- Assessment opens on a paired Midwest flood tile. Drag the divider, compare models, inspect masks and entropy, then choose a 3D zone. Coordinates are estimated using xBD metadata. Grad-CAM explains the spatial average of major and destroyed logits.
- Rank by expected severe count, mean intensity or review count. Choose a budget and click a row to see conditional class probabilities. Export the shortlist or use Print / PDF. Changing the source clears the active view. The local question box answers predefined topics only.
- Upload two aligned, equal-size square RGB images. The adapter estimates translation and uses nearest-edge padding. Arbitrary drone photos need orthorectification first. Uploads estimate connected regions with at least eight pixels. They lack known footprints and were not used to validate performance. No drone flight controller is included.
- Research displays saved out-of-event results. Select model rows to inspect curves, confusion matrices and per-class metrics. The Satellite page requests a four-degree NASA GIBS scene for the date and centre selected. Clouds, acquisition dates, coverage and resolution limit its use. It is separate from the damage classifier.
- Audit verifies local hash links. No public blockchain, consensus network or external timestamping. The browser client has a responsive layout, manifest and shell cache. It requires the running local API. It is not a standalone Android or iOS client.

## Reproduction and testing

    python -m pytest -q
    python research/check.py
    python research/pilot.py
    python evaluate.py

The last two commands regenerate the baseline and budget exports respectively. The browser smoke test requires a separate Playwright installation and Chromium. It starts its own instance on port 8765. Close the normal app first. To reproduce the neural runs without replacing shipped weights use python retrain.py. A single seed (42) was used, so variation across training seeds is unknown. Details and checkpoint selection are saved in models/*.json. The transfer models share the identical frozen encoder in models/encoder.pt.

For larger licensed data use an extracted folder with images/ and targets/ directories containing xBD paired PNGs and 0–4 indexed post-event masks. Only stage data authorized for training. Keep any official test data outside this folder.

    python prepare.py PATH_TO_EXTRACTED_DATA data/expanded
    python train.py --data data/expanded --out runs/expanded --epochs 36 --modes post siamese attention balanced transfer

Use representative subsets first. Training holds out each event in turn and can be expensive. prepare.py detects byte-duplicate pre-images and validates sizes. Check geographic overlap separately. The expanded command outputs pixel metrics and weights. The bundled building-ranking evaluator expects the ten original tiles and footprint CSVs. Expanded evaluation requires matching building annotations and an independent split. Never select the final model by optimizing against these two demo test events.

## Interpretation

The two events have five tiles each. For each fold four source tiles train the network, one source tile selects a checkpoint and temperature, and the other event is held out. Tiles are resized to 256 by 256 and random aligned 96 by 96 crops are augmented. The post-only and compact Siamese networks use cross-entropy. Balanced and frozen ResNet-34 transfer runs combine weighted focal loss, Dice and damage-biased cropping. This last comparison changes several factors together. Validation and calibration share one tile and therefore cannot establish reliability.

Pixel metrics use four dropout passes and include all mask pixels. Foreground macro-F1 averages classes 1–4 and scores missing classes as zero. ECE uses ten confidence bins including background. Inference timing includes data loading and metric preparation. Building results use eight passes, average probabilities over pre-event outlines and renormalize non-background classes. Near-zero foreground support makes this ranking particularly unreliable. Inspect the background score. Manual review flags use entropy above 0.65 or background above 0.5. The discounted score multiplies severe probability by one minus normalized conditional entropy.

The budget evaluator excludes ten unclassified buildings. The UI shows all pre-event outlines. Each occupied zone contains at least one eligible footprint in evaluation. A zone is assigned by footprint centroid. Intensity weights are 0, 0.4, 0.7, 1. Budget ties break by UID. The zone verification experiment sums uncertainty while the interface counts flags. The original heuristic baseline averages change codes within known footprints. Read NOTICE-REVAMP.txt for data and code attribution. Never claim this pilot is a validated emergency service or a novel architecture based on these experiments alone.
