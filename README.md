# MediStock AI

**Medicine Supply Intelligence Platform** — a hackathon prototype for anticipating medicine stockouts, identifying expiry risks, proposing inter-facility redistribution, and supporting procurement planning.

> **Important:** This project uses synthetic demonstration data. It is not connected to real hospitals, pharmacies, patients, suppliers, or transport systems. Outputs are heuristic decision-support estimates and must not be used to make real clinical or procurement decisions.

## Features

- **Predictive stockout intelligence:** weighted recent usage estimate (60% 7-day average + 40% 30-day average), days of stock remaining, reorder point, and Low/Medium/High risk.
- **Expiry intelligence:** flags expired, <=30-day, and <=90-day records.
- **Smart redistribution:** proposes donor-to-recipient transfers while preserving donor safety stock and excluding batches that do not outlast estimated transit time plus a 7-day buffer.
- **Procurement planning:** estimates a target stock level for at least 30 days of cover or lead time + 14 days, whichever is greater.
- **Decision intelligence:** creates plain-language explanations and suggested operational follow-ups.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit (usually http://localhost:8501).

## Deploy to Google Cloud Run

1. Create/select a Google Cloud project and enable billing.
2. Install and authenticate the Google Cloud CLI (`gcloud auth login`).
3. Set your project and region:

```bash
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com
```

4. From this project directory, deploy the source:

```bash
gcloud run deploy medistock-ai \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated
```

5. Wait for Cloud Run to finish. Copy the HTTPS Service URL from the deployment output and test the app.

You may need to enable the Cloud Build and Artifact Registry APIs if prompted. Cloud Run may incur charges; check current Google Cloud pricing and configure a budget before deploying.

## Publish to GitHub

Create a **public** repository named `medistock-ai` on GitHub. Then, from this folder:

```bash
git init
git add .
git commit -m "Build MediStock AI healthcare supply intelligence prototype"
git branch -M main
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/medistock-ai.git
git push -u origin main
```

Replace `YOUR_GITHUB_USERNAME` with your GitHub username. The repository URL will then be:
`https://github.com/YOUR_GITHUB_USERNAME/medistock-ai`

Do not submit the example URL until the repository actually exists and is public.

## Project structure

```text
medistock-ai/
├── app.py
├── medistock.py
├── data/
│   └── inventory.csv
├── tests/
│   └── test_medistock.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── .gitignore
└── README.md
```

## Data dictionary

| Field | Meaning |
|---|---|
| facility | Synthetic healthcare facility name |
| medicine | Synthetic medicine identifier |
| current_stock | Current available units |
| usage_7d_avg / usage_30d_avg | Average daily usage over the indicated period |
| lead_time_days | Simulated replenishment lead time |
| safety_stock | Minimum protected inventory |
| expiry_date | Batch expiry date |
| batch_units | Units in the represented batch |
| transit_days | Simulated transfer transit time |
| unit_cost | Synthetic unit cost, used only for demo estimates |

## Limitations and next steps

- Forecasting is a transparent baseline, not a trained or validated clinical-grade model.
- Data is synthetic and the sample includes one expiry date per facility/medicine row.
- Redistribution is a greedy matching heuristic; it does not solve a global vehicle-routing or cold-chain optimisation problem.
- Production use would require validated data pipelines, role-based access, audit logs, encryption, human approval, regulatory review, and rigorous validation.
