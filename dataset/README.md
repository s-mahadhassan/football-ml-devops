# Research dataset

| File | Rows × cols | Size | Use |
|---|---|---|---|
| `player_profiles.csv` | 92,671 × 34 | 26 MB | Raw Transfermarkt player-profile export (snapshot ≈ 2025-09-15). This is the full dataset, under the 100 MB limit, so no sampling is needed. |
| `sample_inputs.csv` | 2 × 12 | 1 KB | Example rows in the model's raw API input schema |

Source: public Transfermarkt player profiles, used for research and teaching only. The instructor approved the dataset despite the nominal 100k-row / 35-column rule.

## Data dictionary (raw columns)
| Column | Type | Meaning / handling |
|---|---|---|
| `player_id` | int | Transfermarkt id. Used by the scouting index and the shortlist, not a model input |
| `player_slug`, `player_name`, `name_in_home_country`, `player_image_url` | text | Identity and display only |
| `date_of_birth` | date | Converted to **age** at the snapshot date (15–50 kept) |
| `place_of_birth`, `country_of_birth` | text | Not used |
| `height` | cm | `0` means unknown and becomes missing (19.5 %) |
| `citizenship` | text | More than one citizenship sets **dual_nationality** |
| `is_eu` | bool | **is_eu** |
| `position` | text | Detailed position (e.g. Centre-Back). Used by the Squad Finder |
| `main_position` | label | **Target**: Attack / Defender / Goalkeeper / Midfield |
| `foot` | cat | right / left / both. Missing becomes `unknown` |
| `current_club_id`, `current_club_name` | id/text | Club status (active / without_club / retired) and the squad grouping |
| `joined`, `contract_expires` | date | **days_at_club** and **contract_duration_days** (contract end missing for 56.7 %) |
| `outfitter` | text | Presence sets **has_kit_sponsor** |
| `social_media_url` | url | Presence sets **has_social_media** |
| `player_agent_id`, `player_agent_name` | id/text | Presence sets **has_agent**. The name is shown in market results |
| `on_loan_from_club_id`, `on_loan_from_club_name` | id/text | Presence sets **on_loan** |
| `contract_option`, `date_of_last_contract_extension`, `contract_there_expires` | mixed | Not used |
| `second/third/fourth_club_*` | text | Not used |
| `date_of_death` | date | Deceased players are excluded from the scouting index |

## Preprocessing scripts
Preprocessing is code, shared by training and serving:
- `ml-service/ml/features.py`: input schema, cleaning and feature engineering (12 raw inputs become 16 model features).
- `ml-service/ml/train.py`: loads this CSV, splits the data (stratified 70/30, seed 42), compares models with 5-fold CV, and writes the model bundle and metrics.
- `ml-service/scouting/index.py`: builds the 65,026-player scouting index (`ml-service/models/scouting_index.csv.gz`).

```bash
PYTHONPATH=ml-service python -m ml.train          # retrain (about 2.5 min)
PYTHONPATH=ml-service python -m scouting.index    # rebuild the scouting index
```

## Evaluation metrics (held-out 30 %, 26,495 players)
Accuracy 0.419 · balanced accuracy 0.386 · macro-F1 0.383 · macro ROC-AUC 0.689. See `docs/model_card.md`.
