# Football Player Position Classifier — Full-Stack ML CI/CD

An end-to-end Machine Learning web application predicting football player field positions based on physical attributes and contract timeline.

Based on the research paper:
> *Who Will Score? A Machine Learning Approach to Supporting Football Team Building and Transfers*
> (Entropy 2021, 23(1), 90; https://doi.org/10.3390/e23010090)

## Architecture Overview
- **Model Bundle (`backend/models/model_bundle.joblib`)**: Serialized `RandomForestClassifier` trained to predict player positions (`Attack`, `Defender`, `Goalkeeper`, `Midfield`) from features `age`, `height`, and `contract_duration_days`.
- **Backend API (`backend/app.py`)**: Lightweight Python Flask REST API providing `/health` and `/predict` endpoints.
- **Frontend UI (`frontend/`)**: Modern Single-Page Angular Application with interactive input forms, probability charts, and static GitHub Pages demonstration awareness.
- **CI/CD Pipeline (`.github/workflows/pages.yml`)**: Automated GitHub Actions workflow testing the codebase, building the Angular frontend, and deploying directly to GitHub Pages.

## Local Development

### 1. Python Backend
```bash
# Install dependencies
pip install -r backend/requirements.txt

# Run inference tests
python -m pytest backend/tests

# Start Flask API server
python backend/app.py
```
Flask will serve locally on `http://127.0.0.1:5000`.

### 2. Angular Frontend
```bash
cd frontend
npm install
npm start
```
Navigate to `http://localhost:4200`. Requests to `/api` are automatically proxied to `http://127.0.0.1:5000`.
