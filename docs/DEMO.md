# Demo guide — Football Squad & Player Position Intelligence
> **Updated for the v1.0.0 capstone stack.** It now has three containers: `fsi-frontend` (UI at http://localhost/), `fsi-backend-php` (PHP API at http://localhost:8080/api/health) and `fsi-ml-service` (internal). Start it with `Copy-Item .env.example .env; docker compose up -d --build --wait`.
> New demo steps: **Sign in** tab → register → run a prediction (it is saved to *My Account*) → in the Squad Finder market list, click **+ Shortlist**.
> Then show `bash e2e/api-e2e.sh` (49 checks), `bash ansible/run-ansible.sh`, the four GitHub Actions workflows and `paper/Journal_Manuscript.pdf`.
> Older paths below: `backend/` is now `ml-service/`, `data/` is now `dataset/`, and port 4200 is now 80.


A 10-minute script for showing the project to the instructor, with tested demo data and a short
explanation of how every part works. All numbers below were checked against the running app
(data snapshot 15 Sep 2025).

---

## 1. Before the demo (do this 15 minutes early)

1. Start **Docker Desktop** and wait until it says *Engine running*.
2. Open PowerShell in the project folder and start the stack:

   ```powershell
   cd "C:\Users\rpmh4\Downloads\DevOps Lab"
   docker compose up --build -d --wait
   docker compose ps
   ```
   Both containers must show **(healthy)**: `football-backend` (Flask, port 5000) and
   `football-frontend` (nginx + Angular, port 4200).
3. Open these tabs in the browser, in this order:
   - http://localhost:4200 — the app
   - https://github.com/s-mahadhassan/football-ml-devops — the repo
   - the repo's **Actions** tab (green runs)
   - https://s-mahadhassan.github.io/football-ml-devops/ — the static GitHub Pages site
   - `docs/research_paper.pdf`
4. Optional backup if Docker misbehaves (two terminals):
   ```powershell
   .venv\Scripts\python backend\app.py
   ```
   ```powershell
   npm --prefix frontend start
   ```
   Then use http://localhost:4200 the same way.

---

## 2. Demo script (about 10 minutes)

### Part A — the DevOps pipeline (2 min)
1. **Repo:** show the structure: `backend/` (Flask + ML), `frontend/` (Angular), `compose.yaml`,
   `.github/workflows/`, `docs/` (paper, model card, figures).
2. **Actions tab:** open the latest green run and show the three workflows:
   - *Full-stack CI*: backend tests → **retrains the model from the CSV** → **quality gate** →
     uploads the evaluation report; frontend tests → Angular build.
   - *Full Stack Docker Build*: builds both images, starts them, waits for health checks,
     then smoke-tests the API **through nginx** (including the scouting endpoints).
   - *Pages*: deploys the static Angular site.
3. **Terminal:** `docker compose ps` → two healthy containers.
4. Say: *"A model that gets worse than its baselines, or that can't be reproduced from the data,
   fails the quality gate, so it can't be merged."*
   To prove it live:
   ```powershell
   .venv\Scripts\python -m backend.ml.quality_gate backend\models\metrics.json
   ```
   This prints 9 checks, all **PASS**.

### Part B — Squad Gap & Free-Agent Finder (5 min)
This is the practical feature. Open http://localhost:4200 (it is the first tab).

| Step | Type / click | What to point out |
|---|---|---|
| 1 | Search **`Real Madrid`** → pick it | 24 players listed, **no gaps**. This is the "healthy squad" control case. |
| 2 | Search **`Juventus`** → *Juventus FC* | Pitch shows **no right-back** (red ring). Gaps: *No cover at Right-Back* (medium), *Ageing goalkeepers* (2 of 3 are 31+). |
| 3 | Click **Find options →** on *No cover at Right-Back* | Filters fill themselves (Defender / Right-Back). Tick **EU passport only** and set **Max age 24**, then search: **569** options, free agents first. |
| 4 | Search **`Inter Miami`** | The busiest example: 6 issues. 5 of 6 attackers' contracts end within 6 months, ageing goalkeepers and attackers (Messi 38, Suárez 38, Busquets 37). |
| 5 | Open **Show the squad** → **Replace** next to **Lionel Messi** | Similar right wingers aged about 36–38 from other clubs, with match %. |
| 6 | Search **`Manchester United`** | *Short of midfielders* (5 listed, want 6). Replace **Casemiro** → the top two matches are **free agents** (no transfer fee). |
| 7 | Search **`FC Barcelona`** (type the full name: plain "Barcelona" lists Barcelona SC of Ecuador first) → Replace **Robert Lewandowski** | Top match (98.2%) is a **free agent** of the same age and height. |
| 8 | Search **`Pontedera`** → *US Città di Pontedera* | The case study from the paper: **no goalkeeper listed** → high-severity gap; 20 of 22 contracts end by Sep 2026. |
| 9 | Search **`Al-Nassr`** | Only 8 players listed → the yellow warning *"treat the gaps as indicative"*. Shows the app is honest about missing data. |
| 10 | Two clubs named **`Arsenal`** | Searching shows two different "Arsenal FC" clubs (England and Argentina). This is why clubs are picked by ID. |

Talking point: *"Every position here comes from the real data, not from the model. The finder
reuses the model's similarity method for Replace, but its advice never depends on a 42%-accurate
prediction."*

### Part C — Position Predictor, the research model (2 min)
Click the **Position Predictor (research model)** tab.

| Profile to enter (other fields: active, EU, agent, social, sponsor = Yes) | Prediction | What to say |
|---|---|---|
| Preset **"Tall player (193 cm)"** | Defender | Height is the strongest signal. |
| Age **29**, height **193**, foot **right**, contract 1400 d, at club 900 d | **Goalkeeper 44%** | The "Why" bars show **height adds +40 points**. |
| Age **19**, height **176**, foot **left**, contract 1000 d, at club 200 d | **Attack 45%** | Young, shorter, left-footed. |
| Haaland-like: age **25**, height **195**, foot **left**, contract 3100 d, at club 1170 d | **Defender 43%** (wrong: he's a striker) | **Show this on purpose.** Profile data can't tell a tall striker from a centre-back. That's the honest limit reported in the paper (macro-F1 0.383). |
| Messi-like: age **38**, height **170**, foot **left** | Midfield 38% (he's a winger) | Same point: low confidence and mixed similar players warn the user. |

Then scroll to the **Model quality report**: 7 candidate models compared by 5-fold CV;
Hist Gradient Boosting selected; test accuracy 41.9%, macro-F1 0.383 vs 0.333 for the original
3-feature model and 0.121 for the majority-class baseline.

### Part D — tests and the paper (1 min)
```powershell
.venv\Scripts\python -m pytest -q backend\tests
```
35 backend tests pass. Frontend: `npx ng test --watch=false` in `frontend/` → 8 pass.
Finish on `docs/research_paper.pdf`, Section VII (Figs. 4–5 are screenshots of what you just showed).

---

## 3. Demo data (copy-paste list)

**Clubs to search**

| Club | Listed players | Result |
|---|---|---|
| Real Madrid | 24 | no gaps (control) |
| Liverpool FC / Chelsea FC / Galatasaray | 26 / 32 / 28 | no gaps |
| Juventus FC | 26 | no right-back, ageing goalkeepers |
| Manchester United | 26 | short of midfielders |
| Paris Saint-Germain / Celtic FC | 23 / 25 | short of midfielders |
| FC Barcelona / Bayern Munich / Manchester City / Inter Milan | 23 / 23 / 26 / 25 | ageing goalkeepers |
| Atlético de Madrid | 21 | short of midfielders + ageing goalkeepers |
| Ajax Amsterdam | 18 | short of goalkeepers and defenders |
| Inter Miami CF | 26 | 6 issues (contracts + ageing) |
| Al-Nassr FC | 8 | small-listing warning |
| US Città di Pontedera | 22 | no goalkeeper (paper case study) |

**Players for "Replace"**: Lionel Messi, Luis Suárez, Sergio Busquets, Jordi Alba (Inter Miami) ·
Casemiro (Man United, free agents at the top) · Robert Lewandowski (Barcelona, free agent at the top) ·
Virgil van Dijk, Mohamed Salah (Liverpool) · Erling Haaland (Man City) · Kylian Mbappé (Real Madrid) ·
Bukayo Saka (Arsenal FC, England).

**Market searches without a club**
- Availability *Free agents only*, group *Attack*, max age *23* → 238 young free-agent attackers.
- Group *Defender*, foot *Left*, max age *25* → left-footed defenders available.

---

## 4. How each part works

### a) Data and features — `backend/ml/features.py`
- Source: `data/player_profiles.csv` (Transfermarkt profiles, ~92.7k rows; 88,314 usable).
- One module converts raw columns into **12 inputs** (age, height, foot, contract length,
  days at club, club status, EU, dual nationality, agent, on loan, social media, kit sponsor)
  and then into **16 model features** (one-hot foot and club status).
- The **same functions** are used in training and in the API, so training and serving can't drift apart.
- All dates are measured at the snapshot date (2025-09-15), not "today", so results are reproducible.

### b) Training and model selection — `backend/ml/train.py`
- 70/30 stratified split, seed 42; **5-fold stratified cross-validation** on the training part.
- 7 candidates: majority baseline, the original 3-feature Random Forest, Random Forest,
  Naive Bayes, AdaBoost (the base paper's algorithms), Hist Gradient Boosting, and a class-balanced HGB.
- Best by CV macro-F1 wins → saved as `backend/models/model_bundle.joblib` together with
  metrics, figures, the model card and `frontend/public/model-report.json`.

### c) Explanations — `backend/ml/inference.py`
- **Occlusion:** for each input, replace it with a typical player's value and measure how much the
  predicted class's probability drops. Big drop = that input mattered ("+40 pts from height").
- **Similar players:** k-nearest neighbours on standardised age, height and foot over real players.
- **Drift warnings:** flags inputs outside the 1st–99th percentile of the training data.

### d) Quality gate — `backend/ml/quality_gate.py` + `quality_gate.json`
CI retrains on a clean machine, then checks: minimum macro-F1 / accuracy / ROC-AUC, beats the
majority baseline by 0.05 and the original model by 0.03, minimum F1 for every position, and
**reproducibility** (the CI result must match the committed metrics within ±0.01). Any failure
→ red build → PR can't be merged.

### e) Squad Gap & Free-Agent Finder — `backend/scouting/`
- `index.py` builds a 65,026-player index (players at clubs plus free agents, aged 15–40, alive)
  into `backend/models/scouting_index.csv.gz`; a test rebuilds it and checks it matches.
- `service.py` (pandas, in memory, ~40 ms per query):
  - **Squad check:** counts players per group and position, then applies the rules
    (GK ≥ 2, DEF ≥ 6, MID ≥ 6, ATT ≥ 4; LB, RB, CF ≥ 1; CB ≥ 2; ageing = half the group 31+;
    contracts = half the group ending within 6 months; left-footed defender). Each gap carries a
    ready-made search.
  - **Market:** free agents released in the last 12 months, or contracts ending within 6/12 months;
    filters; free agents first.
  - **Replace:** same position, other clubs, ranked by distance on age, height and foot →
    match % = 100·e^(−distance).

### f) API — `backend/app.py` (Flask + gunicorn)
`/health`, `/schema`, `/model-info`, `POST /predict`, and `/scouting/meta`, `/scouting/clubs?q=`,
`/scouting/clubs/<id>`, `/scouting/market`, `/scouting/players/<id>/replacements`.
Bad input → HTTP 400 with a clear message.

### g) Frontend — `frontend/src/app/`
Angular 21 standalone components: `app` (tabs, predictor, report) and `squad-finder`
(search, pitch diagram drawn as SVG, gap list, market table). In development a proxy sends
`/api/*` to Flask; in Docker, **nginx** does the same.

### h) Docker — `backend/Dockerfile`, `frontend/Dockerfile`, `compose.yaml`
- Backend: python:3.14-slim, pinned requirements, non-root user, gunicorn, **HEALTHCHECK** on `/health`.
- Frontend: multi-stage build (Node builds Angular → nginx serves it and proxies `/api/`).
- Compose starts the frontend **only after the backend is healthy**.

---

## 5. Questions the instructor may ask

- **Why is accuracy only ~42%?** Profile data (age, height, foot, contract) carries little
  positional signal; outfield positions overlap. It's still well above the baselines (macro-F1 0.383 vs
  0.333 and 0.121). The base paper's 0.83 used match statistics and a different target, so the
  numbers aren't comparable (paper, Section VIII).
- **Does the Squad Finder use your model?** No. It uses recorded positions. It reuses the
  similarity method only. That's deliberate, so the advice isn't based on a weak prediction.
- **What's the novelty?** (A) a quality-gated MLOps pipeline, (B) an explainable model,
  (C) a practical squad-planning tool for clubs without scouts.
- **How do you know the deployment works?** The Docker workflow builds, starts and smoke-tests
  the containers in CI on every push.
- **Is the data current?** It's a snapshot from 15 Sep 2025; the app says so and tells users to check
  a player's current status.
- **Why does GitHub Pages not search?** Pages only hosts static files; the Python API has to run
  locally or in Docker.
