# DisasterIQ inspection ranking pilot

Unzip at the root of DarkNem4377/DisasterIQ with data/demo present. In a separate Python 3.12 virtual environment run

    python -m pip install -r research/requirements.txt
    python research/pilot.py
    python research/check.py

This offline experiment uses the repository's _diff_mask function. It does not modify the API or dashboard. The tests check demo label counts, UID separation and ranking regression. The included CSVs are reproducible pilot outputs. Each event file contains held-out scores, RGB summary features and labels for auditing. Never train on those prediction columns.

Each annotated pre-event footprint is rasterized and joined to its post-event label by UID. Ten unclassified examples are excluded. Major and destroyed count as severe. Stub averages heuristic class codes inside each footprint (a new ranking baseline distinct from the app's zone score). Change averages absolute raw RGB change. Forests use per-channel means and standard deviations from post alone or pre, post and absolute difference. Scores are uncalibrated. Rank within each held-out event, break ties by UID and inspect ceil(10% of buildings). AP means average precision. These are curated demo tiles, unsuitable for final validation. No deployment or rescue decisions.

Data attribution: xBD, Gupta et al., https://arxiv.org/abs/1911.09296 via https://github.com/DarkNem4377/DisasterIQ/tree/main/data (see repository NOTICE). Derived demo data under CC BY-NC-SA 4.0 https://creativecommons.org/licenses/by-nc-sa/4.0/ . No imagery included.
