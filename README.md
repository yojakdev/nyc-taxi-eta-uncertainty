# NYC Taxi ETA with Uncertainty
**How long will the ride take, and how wide should the ETA range be?**

This portfolio case study estimates in-car travel time from a pickup zone to a supplied destination zone. It compares an ML model with a route-median baseline and measures the trade-off between predicted interval reliability and width.

## Results on real NYC TLC records
50,000 eligible Yellow Taxi trips sampled from **March 2025**, reserved for final testing.

| March holdout | Result |
|---|---:|
| Historical route-median baseline MAE | 5.84 min |
| Gradient-boosted median MAE | 4.10 min |
| Relative reduction in mean absolute error | 29.7% |
| Interval coverage, before → after calibration | 76.13% → 79.42% |
| Mean interval width, before → after calibration | 11.68 → 12.36 min |
| Below range / above range after calibration | 7.58% / 13.00% |

MAE = average absolute error. Coverage is the share of actual durations inside the interval, not point prediction “accuracy.” The target was 80%; March came slightly below it. The intervals covered about four in five sampled trips overall, not every route, hour, or future month.

## Quick start (Ubuntu, tested with Python 3.12)
Extract the ZIP and open a terminal in its project folder. To run the notebook and app:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-notebook.txt
jupyter lab nyc_taxi_eta.ipynb
```

In a second terminal with the same environment activated, run `python app.py` and open **http://127.0.0.1:8000**. Try **Midtown Center (161) → Times Sq/Theatre District (230)** at **2025-03-12 17:30** NYC local time. The dashboard works offline after dependency installation; it uses the included fitted model and test summaries. Only load serialized models from sources you trust. For a lighter app-only install, use `requirements.txt`.

## Reproduce the training
The dataset is [NYC Taxi & Limousine Commission trip records](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). It includes vendor-reported data; the TLC does not guarantee accuracy. Public monthly Parquet files are not bundled.

```bash
python -m pip install -r requirements-train.txt
OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=2 python train.py
python -m unittest discover -s tests -v
```

Training downloads about 181 MB into the ignored `data/` directory and writes fitted models and results into `artifacts/`. The source months and SHA-256 file hashes are logged in `artifacts/metrics.json`. Sampling is reproducible within the pinned environment. The archive includes small model and report artifacts, never individual taxi records. Download the zone labels separately only if you need to replace them; the official lookup is bundled.

## Method and limits
1. Read pickup and drop-off timestamps and zone IDs with **pandas**. Retain same-month trips of 1–180 minutes with known zones. Exclude March 9 daylight-saving-crossing records conservatively because source times are naive. Dropped rows may differ systematically from those included.
2. Sample **80,000 January trips** for training, **35,000 February trips** for calibration and **50,000 March trips** for evaluation. Use pickup and destination zones, pickup hour, weekday and whether both zones match. Destination is assumed to be known at pickup; observed drop-off is a proxy. Do not use actual distance, fare or drop-off time as predictors.
3. Compare the January route median (global median fallback if fewer than 15 train trips on that route) with a **scikit-learn** quantile gradient-boosted median. Fit 10th- and 90th-percentile models separately. Calibrate their interval with split conformal scores on February. Show coverage and width alongside point error, by time band and by difficult routes.
4. The point model and intervals omit current road conditions and rider waiting time. Historical associations are not causal. Exchangeability may fail across months; coverage is not guaranteed for a future period or a subgroup. A production version would evaluate multiple later months and monitor route-level calibration.

## Files
- `nyc_taxi_eta.ipynb` — six executed analysis cells with explanations, plots, and a sample prediction.
- `eta.py`, `train.py` — sampling, feature engineering, modeling, calibration and metric calculation.
- `app.py` — local interactive dashboard with a route/time selector, holdout metrics, and route error slices.
- `sql/` — MySQL 8 schema, slow routes by pickup hour, and window-function route medians. Training exports the clean March sample to `data/mysql_clean_trips.csv`. Import it into a fresh `clean_trips` table with Workbench before running the queries. The analytics query semantics were tested using SQLite with MySQL's HOUR emulated; the MySQL server/schema itself was not run here.
- `tests/` — seven checks covering time boundaries, leakage, conformal rank, intervals, SQL semantics, HTTP predictions and invalid inputs.
- `docs/INTERVIEW.md`, `docs/LINKEDIN_DRAFT.md` — talk track and an unpublished draft.

### Get the code
Clone this repository or download it as a ZIP from the GitHub Code menu.
