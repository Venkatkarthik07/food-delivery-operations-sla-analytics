"""Interactive Flask web dashboard and API for Food Delivery Operations & SLA Analytics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from flask import Flask, jsonify, render_template, request

from src.sla_pipeline import compute_sla_kpis, main as run_sla_pipeline


PROJECT_ROOT = Path(__file__).resolve().parent
CLEANED_DATA_PATH = PROJECT_ROOT / "data" / "processed" / "delivery_sla_cleaned.csv"


def load_sla_data() -> pd.DataFrame:
    """Load cleaned & joined delivery SLA dataset, generating it if absent."""
    if not CLEANED_DATA_PATH.exists():
        run_sla_pipeline()
    return pd.read_csv(CLEANED_DATA_PATH)


def filter_orders(df: pd.DataFrame, params: dict[str, str]) -> pd.DataFrame:
    """Apply city, zone, demand window, cuisine, and vehicle slicers."""
    filtered = df
    filter_cols = {
        "city": "city",
        "delivery_zone": "delivery_zone",
        "demand_window": "demand_window",
        "cuisine_type": "cuisine_type",
        "vehicle_type": "vehicle_type",
    }
    for param_key, col in filter_cols.items():
        val = params.get(param_key, "All")
        if val and val != "All":
            filtered = filtered[filtered[col] == val]
    return filtered


def create_app() -> Flask:
    """Application factory for the Food Delivery SLA Analytics web app."""
    app = Flask(__name__)
    base_df = load_sla_data()

    city_zones = {
        city: sorted(group["delivery_zone"].dropna().unique().tolist())
        for city, group in base_df.groupby("city")
    }
    slicer_options = {
        "cities": ["All"] + sorted(base_df["city"].dropna().unique().tolist()),
        "zones": ["All"] + sorted(base_df["delivery_zone"].dropna().unique().tolist()),
        "demand_windows": ["All", "Lunch Peak", "Dinner Peak", "Off-Peak"],
        "cuisines": ["All"] + sorted(base_df["cuisine_type"].dropna().unique().tolist()),
        "vehicles": ["All"] + sorted(base_df["vehicle_type"].dropna().unique().tolist()),
        "city_zones": city_zones,
    }

    @app.get("/")
    def index() -> str:
        return render_template("index.html", slicers=slicer_options)

    @app.get("/api/sla")
    def api_sla() -> Any:
        filtered = filter_orders(base_df, request.args)
        kpis = compute_sla_kpis(filtered)

        if filtered.empty:
            return jsonify({"kpis": kpis, "zones": [], "bottlenecks": [], "hourly": []})

        delivered = filtered[filtered["order_status"] == "Delivered"]
        zones = (
            filtered.groupby(["city", "delivery_zone"], as_index=False)
            .agg(
                total_orders=("order_id", "count"),
                fulfillment_rate_pct=("order_status", lambda s: round(float((s == "Delivered").mean() * 100), 2)),
                cancellation_rate_pct=("order_status", lambda s: round(float((s == "Cancelled").mean() * 100), 2)),
            )
            .merge(
                delivered.groupby(["city", "delivery_zone"], as_index=False).agg(
                    avg_prep_mins=("kitchen_prep_mins", lambda s: round(float(s.mean()), 2)),
                    avg_dispatch_mins=("rider_dispatch_mins", lambda s: round(float(s.mean()), 2)),
                    avg_delivery_mins=("total_delivery_mins", lambda s: round(float(s.mean()), 2)),
                    sla_compliance_pct=("is_sla_compliant", lambda s: round(float(s.mean() * 100), 2)),
                ),
                on=["city", "delivery_zone"],
                how="left",
            )
            .fillna(0)
            .sort_values("sla_compliance_pct")
        )

        bottlenecks = (
            filtered.groupby("bottleneck_stage", as_index=False)
            .agg(orders=("order_id", "count"))
            .sort_values("orders", ascending=False)
        )
        total = max(len(filtered), 1)
        bottlenecks["share_pct"] = (bottlenecks["orders"] / total * 100).round(2)

        hourly = (
            filtered.groupby("order_hour", as_index=False)
            .agg(
                orders=("order_id", "count"),
                avg_dispatch_mins=("rider_dispatch_mins", lambda s: round(float(s.mean()), 2) if s.notna().any() else 0.0),
            )
            .sort_values("order_hour")
        )

        return jsonify(
            {
                "kpis": kpis,
                "zones": zones.to_dict(orient="records"),
                "bottlenecks": bottlenecks.to_dict(orient="records"),
                "hourly": hourly.to_dict(orient="records"),
            }
        )

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5002, debug=False)
