from pathlib import Path
import logging
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from medistock import (
    load_inventory, build_forecasts, build_expiry_alerts,
    build_redistribution, build_procurement, build_decisions
)

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "inventory.csv"

logger = logging.getLogger(__name__)

app = FastAPI(
    title="MediStock AI API",
    description="Inventory intelligence API using simulated healthcare inventory data.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://medistock-ai-frontend-psi.vercel.app"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

def get_dashboard_data():
    inventory = load_inventory(DATA_PATH)
    forecasts = build_forecasts(inventory)
    expiry = build_expiry_alerts(inventory)
    transfers = build_redistribution(inventory, forecasts)
    procurement = build_procurement(inventory, forecasts)
    decisions = build_decisions(forecasts, expiry, transfers, procurement)
    return {
        "summary": {
            "facilities": int(inventory["facility"].nunique()),
            "medicine_records": int(len(inventory)),
            "high_risk_records": int((forecasts["risk_level"] == "High").sum()),
            "expiry_alerts": int((expiry["expiry_status"] != "OK").sum()),
            "proposed_transfers": int(len(transfers)),
            "recommended_order_units": int(procurement["recommended_order"].sum()),
        },
        "forecasts": forecasts,
        "expiry": expiry,
        "redistribution": transfers,
        "procurement": procurement,
        "decisions": decisions,
    }

@app.get("/")
def root():
    return {"message": "MediStock AI API is running", "docs": "/docs", "health": "/health"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/api/dashboard")
def dashboard():
    try:
        data = get_dashboard_data()
        return {
            "summary": data["summary"],
            "forecasts": data["forecasts"].to_dict(orient="records"),
            "expiry": data["expiry"].assign(
                expiry_date=lambda df: df["expiry_date"].dt.strftime("%Y-%m-%d")
            ).to_dict(orient="records"),
            "redistribution": data["redistribution"].to_dict(orient="records"),
            "procurement": data["procurement"].to_dict(orient="records"),
            "decisions": data["decisions"].to_dict(orient="records"),
        }
    except Exception:
        logger.exception("Dashboard generation failed")
        raise HTTPException(status_code=500, detail="Unable to build dashboard data. Check server logs.")
