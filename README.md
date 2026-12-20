# Football Squad & Position Intelligence: End-to-End Multi-Technology DevOps & Reproducible Research

**PHP backend · Angular frontend · Python ML microservice · GitHub Actions · Docker Compose · AWS EC2 · Ansible · IEEE LaTeX paper**

- **Repository:** https://github.com/s-mahadhassan/football-ml-devops
- **Live deployment (AWS EC2):** `http://<EC2_PUBLIC_IP>/` (see [docs/AWS_EC2_DEPLOYMENT.md](docs/AWS_EC2_DEPLOYMENT.md))
- **Journal manuscript:** [paper/Journal_Manuscript.pdf](paper/Journal_Manuscript.pdf) (LaTeX source in [paper/](paper/))

---

## 1. Research contribution & dataset
**Title:** *Explainable, Quality-Gated MLOps for Football Squad Planning: A Reproducible PHP, Angular and Python Platform on AWS*

**Problem.** Scouts at smaller clubs have only public profile data (age, height, foot, contract) for most players. They need (a) an *explainable* first guess at a player's position and (b) a quick way to see where their squad is thin and whom they can sign without a transfer fee.

**Baseline paper.** B. Ćwikliński, A. Giełczyk, M. Choraś, *"Who Will Score? A Machine Learning Approach to Supporting Football Team Building and Transfers,"* Entropy 23(1):90, 2021. https://doi.org/10.3390/e23010090 ([PDF](entropy-23-00090-v3.pdf))

**Approved novel contribution**
| Area | What is new |
|---|---|
| Explainable model | 16 engineered profile features. The paper's RF / Naive Bayes / AdaBoost are compared with Histogram Gradient Boosting under 5-fold stratified CV. Each prediction returns occlusion explanations, the 5 most similar real players and drift warnings |
| Squad Gap & Free-Agent Finder | Rule-based squad audit (missing positions, ageing groups, expiring contracts, no left-footed defender). Each gap becomes a shortlist of free agents and expiring contracts, plus "replace player X" by similarity |
| Quality-gated MLOps | CI retrains from raw data. A 9-check model quality gate (absolute floors, baseline margins, per-class floors, ±0.01 reproducibility) blocks regressions |
| Multi-tech platform | A PHP API owns users, sessions, history and shortlists and orchestrates the Python model. It ships through decoupled CI, a combined E2E gate, Docker Compose, AWS EC2 and Ansible |

**Dataset.** [dataset/player_profiles.csv](dataset/player_profiles.csv): Transfermarkt player profiles, snapshot ≈ 2025-09-15, 92,671 rows × 34 columns (26 MB, full file committed). 88,314 are used after cleaning. Data dictionary and preprocessing: [dataset/README.md](dataset/README.md).

**Results (held-out 30 %, 26,495 players)**
| Model | Accuracy | Macro-F1 | ROC-AUC |
|---|---|---|---|
| Majority class | 0.320 | 0.121 | 0.500 |
| Original v1 model (RF, 3 features) | 0.369 | 0.333 | 0.636 |
| **Hist Gradient Boosting, 16 features (selected)** | **0.419** | **0.383** | **0.689** |

Details: [docs/model_card.md](docs/model_card.md), [docs/figures/](docs/figures/).

---

## 2. Multi-technology architecture
```
                         ┌──────────────────────── Docker Compose · bridge network "football-net" · AWS EC2 ────────────────────────┐
Browser ──HTTP :80──►    │  frontend               /api/*        backend-php                REST          ml-service              │
                         │  Angular 21 + nginx  ───────────►     PHP 8.4 + Apache   ─────────────►      Flask + scikit-learn    │
                         │  (static SPA,                         :8080 (host)                          :5000 internal only     │
                         │   reverse proxy)                      auth, sessions, catalog,              model bundle, explanations,│
                         │                                       validation, orchestration,            similar players, scouting  │
                         │                                       history, shortlist ──► SQLite volume  index                     │
                         └──────────────────────────────────────────────────────────────────────────────────────────────────────┘
```
- **Angular → PHP.** The browser only talks to nginx. nginx proxies `/api/*` to `backend-php:80` on the Docker network, so the same origin is used and no CORS is needed. For cross-origin clients (e.g. `ng serve` on :4200), PHP sends CORS headers only to origins listed in `CORS_ORIGINS`. Preflight `OPTIONS` returns 204.
- **PHP → Python.** `backend-php` calls `http://ml-service:5000` (`ML_SERVICE_URL`) with cURL. The ML service publishes **no** host port. If it is down, PHP returns **502**, and `/api/health` reports `degraded` with HTTP 503.
- **Startup order by health.** `ml-service` (model loaded) comes first, then `backend-php` (SQLite + ML reachable), then `frontend`.

### PHP REST API (`backend-php/`, all JSON)
| Method & path | Auth | Purpose |
|---|---|---|
| `GET /api/health` | – | PHP, SQLite and ML-service status |
| `POST /api/auth/register` · `POST /api/auth/login` | – | Returns `{user, token}`: bcrypt password, 256-bit bearer token (only its SHA-256 is stored) |
| `GET /api/auth/me` · `POST /api/auth/logout` | Bearer | Current user / revoke token |
| `GET /api/schema` · `GET /api/model-info` | – | Model input schema and evaluation metrics |
| `POST /api/predict` | optional | Inference through the ML service. When signed in, the result is saved (`prediction_id`) |
| `GET /api/predictions` · `GET /api/predictions/{id}` | Bearer | Prediction history list and details |
| `GET /api/scouting/meta` · `/clubs?q=` · `/clubs/{id}` · `/market?…` · `/players/{id}/replacements` | – | Catalog: club search, squad details + gap analysis, market listing, similar replacements |
| `GET /api/shortlist` · `POST /api/shortlist` · `DELETE /api/shortlist/{id}` | Bearer | Transfer shortlist (result submission) |

Code: `src/App.php` (routes, CORS, error mapping), `src/Controller/*`, `src/Service/*` (AuthService, repositories, `HttpMlClient`), `src/Database.php` (SQLite schema). Tooling: Composer, `php -l`, PHPStan (level 6), PHPUnit (20 tests / 91 assertions).

### Repository layout
```
backend-php/        PHP API: composer.json/lock, src/, public/index.php, tests/ (PHPUnit), phpstan.neon, Dockerfile, .dockerignore
ml-service/         Python research model: Flask app.py, ml/ (features, train, inference, quality gate), scouting/, models/, tests/, Dockerfile
frontend/           Angular 21 UI: Squad Finder, Predictor, Account (login, history, shortlist), Vitest specs, ESLint, nginx.conf, Dockerfile
dataset/            player_profiles.csv, sample_inputs.csv, README.md (data dictionary + preprocessing)
ansible/            inventory.ini, install_monitoring.yml, ansible.cfg, Dockerfile (control node), run-ansible.sh, logs/
e2e/                api-e2e.sh: 49-assertion end-to-end suite (used by CI and against EC2)
deploy/             ec2-setup.sh: EC2 bootstrap
paper/              IEEE LaTeX manuscript (main.tex, references.bib, figures/) + Journal_Manuscript.pdf
.github/workflows/  backend-ci.yml, frontend-ci.yml, integration-e2e.yml, ml-service-ci.yml
compose.yaml        3 services, bridge network, named volume, health-ordered startup
.env.example        documented runtime configuration (copy to .env)
docs/               model card, figures, AWS guide, evidence/, demo guide
```

---

## 3. Local & Docker Compose guide
### Docker Compose (recommended, one command)
```powershell
Copy-Item .env.example .env        # bash: cp .env.example .env ; edit values if needed
docker compose up -d --build       # builds and starts ml-service, backend-php, frontend
docker compose ps                  # all three (healthy)
```
Open http://localhost/ (UI). The API is at http://localhost:8080/api/health. Stop with `docker compose down` (add `-v` to delete the SQLite volume).

Run the E2E suite against the running stack: `bash e2e/api-e2e.sh` (Git Bash or WSL on Windows).

**Images & tags.** The images are `smahadhassan/football-{ml-service,backend-php,frontend}:1.0.0` (`IMAGE_TAG` in `.env`). `bash scripts/tag-latest.sh` adds `:latest`. CI publishes both tags to Docker Hub when `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN` secrets exist.

### Environment variables (`.env`)
| Variable | Default | Used by |
|---|---|---|
| `IMAGE_PREFIX`, `IMAGE_TAG` | `smahadhassan`, `1.0.0` | image names / semantic tag |
| `FRONTEND_PORT`, `BACKEND_PORT` | `80`, `8080` | host port mappings |
| `ML_SERVICE_URL` | `http://ml-service:5000` | PHP → Python |
| `DB_PATH` | `/var/www/html/var/app.sqlite` | PHP SQLite file (named volume) |
| `SESSION_TTL_HOURS` | `168` | bearer-token lifetime |
| `CORS_ORIGINS` | `http://localhost,http://localhost:4200` | PHP + Flask CORS allow-list |

### Without Docker (development)
```powershell
# ML service (Python 3.14)
py -3.14 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r ml-service\requirements-dev.txt
python ml-service\app.py                                  # http://127.0.0.1:5000/health
# PHP backend (PHP 8.2+ with pdo_sqlite, curl; Composer 2), second terminal
cd backend-php; composer install
$env:ML_SERVICE_URL="http://127.0.0.1:5000"; composer serve   # http://localhost:8080/api/health
# Angular, third terminal
cd frontend; npm ci; npm start                            # http://localhost:4200 (proxies /api to :8080)
```
Tests: `cd backend-php; composer lint; composer stan; composer test` · `cd frontend; npm run lint; npm run typecheck; npx ng test --watch=false` · `python -m pytest ml-service/tests`.
No local PHP? Run `docker run --rm -v "${PWD}/backend-php:/app" -w /app composer:2 sh -c "composer install && composer test"`.

---

## 4. Decoupled & combined CI/CD
| # | Workflow | Trigger | Steps | Gate |
|---|---|---|---|---|
| 1 | [backend-ci.yml](.github/workflows/backend-ci.yml) | only `backend-php/**` | setup PHP 8.4 → `composer validate` → `composer install` → `php -l` → PHPStan → PHPUnit (JUnit) → no-dev production tarball → upload artifacts → Docker image build | PHP only |
| 2 | [frontend-ci.yml](.github/workflows/frontend-ci.yml) | only `frontend/**` | setup Node 24 → `npm ci` → ESLint (angular-eslint) → `tsc` type check → Vitest unit tests → production build → upload bundle → Docker image build | Angular only |
| 3 | [integration-e2e.yml](.github/workflows/integration-e2e.yml) | push/PR to `main`, `develop` | `docker compose up -d --build --wait` → `e2e/api-e2e.sh` (49 assertions) → logs/evidence → `publish-images` and `deploy-ec2` (**`needs: e2e`**) | Blocks deployment on any failure |
| + | [ml-service-ci.yml](.github/workflows/ml-service-ci.yml) | only `ml-service/**`, `dataset/**` | pytest (35) → direct inference → retrain from CSV → 9-check quality gate → model report | Research model |

**Failure isolation.** Path filters mean a PHP-only change never starts the frontend pipeline, and the reverse. Each workflow reports its own status check.

**E2E coverage.** UI served · health · register (201/409/422) · login (200/401) · `me` · schema/model-info · club search · squad details + gaps · 404 · market listing · replacements · anonymous and signed-in inference with explanation · invalid input 400 · stored history list and details · shortlist add/duplicate/list/delete · logout revokes token · CORS allow-list and deny.

**Branching.** `main` (deployable) ← `develop` (integration) ← `feature/*` via pull requests.

**Evidence.** Local run: [docs/evidence/e2e-local-run.txt](docs/evidence/e2e-local-run.txt), [docs/evidence/docker-compose-ps.txt](docs/evidence/docker-compose-ps.txt).
Green-check screenshots: add `docs/evidence/ci-backend.png`, `ci-frontend.png`, `ci-integration-e2e.png` from the Actions tab.

---

## 5. AWS EC2 & Ansible proof-of-work
Step-by-step guide, Security Group rules and evidence checklist: **[docs/AWS_EC2_DEPLOYMENT.md](docs/AWS_EC2_DEPLOYMENT.md)**.

| Item | Value |
|---|---|
| Instance | Ubuntu 24.04 LTS, `t3.small` (2 vCPU / 2 GiB / 20 GiB gp3), region `<region>` |
| Inbound rules | 22 (My IP only), 80, 443, 8080. ML port 5000 is not exposed |
| Public URL | `http://<EC2_PUBLIC_IP>/` |
| Bootstrap | [deploy/ec2-setup.sh](deploy/ec2-setup.sh): Docker Engine + Compose plugin, Ansible, clone, `docker compose up -d --build` |

**Ansible** ([ansible/](ansible/)). `inventory.ini` targets the three running containers through the `community.docker.docker` connection plugin. [install_monitoring.yml](ansible/install_monitoring.yml) detects apk/apt, installs `curl htop net-tools procps` only where missing, verifies every tool and prints each container's listening ports.
```bash
bash ansible/run-ansible.sh          # containerised control node; runs the playbook twice
# or on EC2: cd ansible && ansible-playbook -i inventory.ini install_monitoring.yml
```
Recorded output: [run 1](ansible/logs/ansible-run-1.log) (`changed=1` per container) and [run 2](ansible/logs/ansible-run-2.log) (`changed=0`, idempotent).
```
fsi-backend-php : ok=7  changed=0  unreachable=0  failed=0  skipped=2
fsi-frontend    : ok=7  changed=0  unreachable=0  failed=0  skipped=2
fsi-ml-service  : ok=7  changed=0  unreachable=0  failed=0  skipped=2
```

---

## 6. Research manuscript & citation
- **PDF:** [paper/Journal_Manuscript.pdf](paper/Journal_Manuscript.pdf) · **LaTeX:** [paper/main.tex](paper/main.tex), [paper/references.bib](paper/references.bib)
- **Template / target journal:** IEEE journal template (IEEEtran), formatted for *IEEE Access*.
- Section VII, *System Architecture, DevOps Pipeline & Reproducibility*, covers the PHP and Angular architecture, Docker Compose, the decoupled and combined pipelines, the AWS EC2 deployment metrics and the Ansible automation.

```bibtex
@misc{hassan2026football,
  author = {Hassan, Mahad},
  title  = {Explainable, Quality-Gated MLOps for Football Squad Planning:
            A Reproducible PHP, Angular and Python Platform on AWS},
  year   = {2026},
  note   = {DevOps Lab capstone manuscript, IEEE journal format},
  url    = {https://github.com/s-mahadhassan/football-ml-devops}
}
```

---

## Data, ethics and disclaimer
Only public, non-sensitive profile attributes are used. Profile data carries limited positional signal (macro-F1 0.38), so treat outputs as a research and teaching aid, never as a basis for decisions about real people. Data is a 2025-09-15 snapshot: check a player's current status before contacting them.
