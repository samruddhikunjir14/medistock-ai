from pathlib import Path
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = {
    "facility", "medicine", "current_stock", "daily_usage",
    "usage_7d_avg", "usage_30d_avg", "lead_time_days",
    "safety_stock", "expiry_date", "batch_units",
    "transit_days", "unit_cost"
}

def load_inventory(path):
    df = pd.read_csv(path, parse_dates=["expiry_date"])
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Inventory CSV is missing columns: {sorted(missing)}")
    numeric = REQUIRED_COLUMNS - {"facility", "medicine", "expiry_date"}
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="raise")
    if (df[["current_stock", "daily_usage", "lead_time_days", "safety_stock"]] < 0).any().any():
        raise ValueError("Stock, usage, lead time and safety stock must be non-negative.")
    return df

def build_forecasts(inventory, today=None):
    """Transparent baseline forecast using weighted recent consumption."""
    today = pd.Timestamp(today or pd.Timestamp.today().normalize())
    rows = []
    for r in inventory.itertuples():
        weighted_daily = max(0.0, 0.6 * r.usage_7d_avg + 0.4 * r.usage_30d_avg)
        if weighted_daily <= 0:
            days_left = 999.0
        else:
            days_left = r.current_stock / weighted_daily
        lead_demand = weighted_daily * r.lead_time_days
        reorder_point = lead_demand + r.safety_stock
        if days_left <= r.lead_time_days:
            risk = "High"
        elif r.current_stock <= reorder_point:
            risk = "Medium"
        else:
            risk = "Low"
        rows.append({
            "facility": r.facility, "medicine": r.medicine,
            "current_stock": int(r.current_stock),
            "forecast_daily_usage": round(weighted_daily, 2),
            "days_until_stockout": round(days_left, 1) if days_left < 999 else "No usage",
            "lead_time_days": int(r.lead_time_days),
            "reorder_point": int(np.ceil(reorder_point)),
            "risk_level": risk
        })
    return pd.DataFrame(rows)

def build_expiry_alerts(inventory, today=None):
    today = pd.Timestamp(today or pd.Timestamp.today().normalize())
    df = inventory.copy()
    df["days_to_expiry"] = (df["expiry_date"] - today).dt.days
    df["expiry_status"] = np.select(
        [df["days_to_expiry"] < 0, df["days_to_expiry"] <= 30, df["days_to_expiry"] <= 90],
        ["Expired - isolate & verify", "Critical: <=30 days", "Warning: <=90 days"],
        default="OK"
    )
    return df[["facility", "medicine", "current_stock", "batch_units",
               "expiry_date", "days_to_expiry", "expiry_status"]]

def build_redistribution(inventory, forecasts, today=None):
    """Greedy matching: donors retain safety stock; recipients are below reorder point."""
    today = pd.Timestamp(today or pd.Timestamp.today().normalize())
    f = forecasts.copy()
    f["days_until_stockout_num"] = pd.to_numeric(f["days_until_stockout"], errors="coerce").fillna(999)
    proposals = []
    for medicine in sorted(inventory["medicine"].unique()):
        med = inventory[inventory["medicine"] == medicine].copy()
        medf = f[f["medicine"] == medicine]
        donors, recipients = [], []
        for r in med.itertuples():
            forecast = medf[medf["facility"] == r.facility].iloc[0]
            surplus = max(0, int(r.current_stock - max(r.safety_stock, forecast["reorder_point"])))
            deficit = max(0, int(forecast["reorder_point"] - r.current_stock))
            expiry_days = int((r.expiry_date - today).days)
            if surplus > 0 and expiry_days > int(r.transit_days) + 7:
                donors.append({"facility": r.facility, "surplus": surplus, "transit": int(r.transit_days)})
            if deficit > 0:
                recipients.append({"facility": r.facility, "deficit": deficit,
                                   "days": float(forecast["days_until_stockout_num"])})
        donors.sort(key=lambda x: x["surplus"], reverse=True)
        recipients.sort(key=lambda x: x["days"])
        for recipient in recipients:
            need = recipient["deficit"]
            for donor in donors:
                if need <= 0:
                    break
                if donor["surplus"] <= 0 or donor["facility"] == recipient["facility"]:
                    continue
                qty = min(need, donor["surplus"])
                proposals.append({
                    "medicine": medicine, "from_facility": donor["facility"],
                    "to_facility": recipient["facility"], "proposed_units": int(qty),
                    "estimated_transit_days": donor["transit"],
                    "reason": f"Recipient below reorder point; donor retains its protected stock. "
                              f"Recipient estimated stockout in {recipient['days']:.1f} days."
                })
                donor["surplus"] -= qty
                need -= qty
    return pd.DataFrame(proposals, columns=[
        "medicine", "from_facility", "to_facility", "proposed_units",
        "estimated_transit_days", "reason"
    ])

def build_procurement(inventory, forecasts):
    f = forecasts.copy()
    f["forecast_daily_usage"] = pd.to_numeric(f["forecast_daily_usage"])
    rows = []
    for r in inventory.itertuples():
        fr = f[(f["facility"] == r.facility) & (f["medicine"] == r.medicine)].iloc[0]
        target_cover_days = max(30, int(r.lead_time_days) + 14)
        target_stock = fr["forecast_daily_usage"] * target_cover_days + r.safety_stock
        order = max(0, int(np.ceil(target_stock - r.current_stock)))
        rows.append({
            "facility": r.facility, "medicine": r.medicine,
            "current_stock": int(r.current_stock),
            "forecast_daily_usage": round(fr["forecast_daily_usage"], 2),
            "lead_time_days": int(r.lead_time_days),
            "target_cover_days": target_cover_days,
            "recommended_order": order,
            "estimated_order_value": round(order * r.unit_cost, 2)
        })
    return pd.DataFrame(rows)

def build_decisions(forecasts, expiry, transfers, procurement):
    rows = []
    for r in forecasts.itertuples():
        if r.risk_level == "High":
            rows.append({
                "priority": "URGENT", "facility": r.facility, "medicine": r.medicine,
                "explanation": f"Current stock is estimated to last {r.days_until_stockout} days, "
                               f"while replenishment lead time is {r.lead_time_days} days.",
                "recommendation": "Review eligible redistribution proposals and confirm an expedited replenishment plan."
            })
        elif r.risk_level == "Medium":
            rows.append({
                "priority": "MONITOR", "facility": r.facility, "medicine": r.medicine,
                "explanation": "Stock is at or below the calculated reorder point.",
                "recommendation": "Review the procurement recommendation and monitor consumption."
            })
    for r in expiry[expiry["expiry_status"] != "OK"].itertuples():
        rows.append({
            "priority": "EXPIRY", "facility": r.facility, "medicine": r.medicine,
            "explanation": f"Recorded batch expiry is in {r.days_to_expiry} days "
                           f"({r.expiry_status}).",
            "recommendation": "Verify batch details and local policy; consider FEFO rotation or authorised redistribution."
        })
    return pd.DataFrame(rows, columns=["priority", "facility", "medicine", "explanation", "recommendation"])
