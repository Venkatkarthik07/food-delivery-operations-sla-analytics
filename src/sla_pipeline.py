"""Clean, join, and aggregate order, restaurant, and delivery partner logs for SLA analytics."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd


CITY_NORMALIZATION = {
    "mumbai": "Mumbai",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "hyderabad": "Hyderabad",
    "delhi": "Delhi",
    "new delhi": "Delhi",
}


def normalize_city(value: object) -> str:
    """Standardize city names across multi-city logs."""
    if pd.isna(value):
        return "Unknown"
    return CITY_NORMALIZATION.get(str(value).strip().lower(), str(value).strip().title())


def classify_demand_window(hour: int) -> str:
    """Bucket order hour into Lunch Peak, Dinner Peak, or Off-Peak."""
    if 12 <= hour <= 14:
        return "Lunch Peak"
    if 19 <= hour <= 22:
        return "Dinner Peak"
    return "Off-Peak"


def clean_and_join_delivery_data(
    orders_df: pd.DataFrame,
    restaurants_df: pd.DataFrame,
    partners_df: pd.DataFrame,
) -> pd.DataFrame:
    """Deduplicate, standardize cities, join dimension tables, and calculate SLA metrics."""
    orders = orders_df.copy()
    orders["order_id"] = orders["order_id"].astype(str).str.strip()
    orders = orders.drop_duplicates(subset=["order_id"], keep="first").reset_index(drop=True)

    orders["city"] = orders["city_raw"].apply(normalize_city)
    orders["order_timestamp"] = pd.to_datetime(orders["order_timestamp"])
    orders["order_date"] = orders["order_timestamp"].dt.strftime("%Y-%m-%d")
    orders["order_hour"] = orders["order_timestamp"].dt.hour
    orders["demand_window"] = orders["order_hour"].apply(classify_demand_window)

    # Join restaurant and delivery partner attributes
    merged = orders.merge(
        restaurants_df[["restaurant_id", "restaurant_name", "cuisine_type", "target_prep_mins"]],
        on="restaurant_id",
        how="left",
    ).merge(
        partners_df[["partner_id", "vehicle_type", "partner_rating", "shift_type"]],
        on="partner_id",
        how="left",
    )

    # Impute missing kitchen_prep_mins on delivered orders using restaurant target_prep_mins
    delivered_mask = merged["order_status"] == "Delivered"
    merged.loc[delivered_mask & merged["kitchen_prep_mins"].isna(), "kitchen_prep_mins"] = merged.loc[
        delivered_mask & merged["kitchen_prep_mins"].isna(), "target_prep_mins"
    ].fillna(18.0)

    merged["total_delivery_mins"] = np.where(
        delivered_mask,
        np.round(merged["kitchen_prep_mins"] + merged["rider_dispatch_mins"] + merged["transit_mins"], 1),
        np.nan,
    )
    merged["is_sla_compliant"] = np.where(
        delivered_mask & (merged["total_delivery_mins"] <= merged["sla_target_mins"]),
        1,
        0,
    )
    merged["bottleneck_stage"] = np.where(
        ~delivered_mask,
        "Cancelled",
        np.where(
            merged["kitchen_prep_mins"] > merged["target_prep_mins"] + 5,
            "Kitchen Prep Delay",
            np.where(merged["rider_dispatch_mins"] > 10, "Rider Dispatch Delay", "On-Track"),
        ),
    )

    cols = [
        "order_id",
        "order_timestamp",
        "order_date",
        "order_hour",
        "demand_window",
        "city",
        "delivery_zone",
        "restaurant_id",
        "restaurant_name",
        "cuisine_type",
        "partner_id",
        "vehicle_type",
        "partner_rating",
        "shift_type",
        "order_status",
        "cancellation_reason",
        "kitchen_prep_mins",
        "rider_dispatch_mins",
        "transit_mins",
        "total_delivery_mins",
        "sla_target_mins",
        "is_sla_compliant",
        "bottleneck_stage",
        "order_value",
    ]
    return merged[cols]


def compute_sla_kpis(clean_df: pd.DataFrame) -> dict[str, float | int]:
    """Compute Order Fulfillment Rate, Avg Delivery Time, Cancellation Rate, and SLA Compliance."""
    total_orders = int(len(clean_df))
    delivered = clean_df[clean_df["order_status"] == "Delivered"]
    cancelled_count = int((clean_df["order_status"] == "Cancelled").sum())
    fulfilled_count = int(len(delivered))

    fulfillment_rate = round((fulfilled_count / total_orders) * 100, 2) if total_orders else 0.0
    cancellation_rate = round((cancelled_count / total_orders) * 100, 2) if total_orders else 0.0
    avg_delivery = round(float(delivered["total_delivery_mins"].mean()), 2) if fulfilled_count else 0.0
    avg_prep = round(float(delivered["kitchen_prep_mins"].mean()), 2) if fulfilled_count else 0.0
    avg_dispatch = round(float(delivered["rider_dispatch_mins"].mean()), 2) if fulfilled_count else 0.0
    sla_compliance = round(float(delivered["is_sla_compliant"].mean() * 100), 2) if fulfilled_count else 0.0

    peak_orders = int(clean_df["demand_window"].isin(["Lunch Peak", "Dinner Peak"]).sum())
    peak_share = round((peak_orders / total_orders) * 100, 2) if total_orders else 0.0

    return {
        "total_orders": total_orders,
        "fulfilled_orders": fulfilled_count,
        "cancelled_orders": cancelled_count,
        "order_fulfillment_rate_pct": fulfillment_rate,
        "cancellation_rate_pct": cancellation_rate,
        "avg_delivery_time_mins": avg_delivery,
        "avg_kitchen_prep_mins": avg_prep,
        "avg_rider_dispatch_mins": avg_dispatch,
        "on_time_sla_compliance_pct": sla_compliance,
        "peak_hour_demand_share_pct": peak_share,
    }


def export_excel_workbook(clean_df: pd.DataFrame, output_xlsx: Path) -> bool:
    """Export KPI summary, city-zone SLA breakdown, and peak-hour demand to Excel."""
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        return False

    kpis = compute_sla_kpis(clean_df)
    kpi_df = pd.DataFrame(list(kpis.items()), columns=["KPI", "Value"])
    delivered = clean_df[clean_df["order_status"] == "Delivered"]
    zone_df = (
        clean_df.groupby(["city", "delivery_zone"], as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            fulfillment_rate_pct=("order_status", lambda s: round((s == "Delivered").mean() * 100, 2)),
            cancellation_rate_pct=("order_status", lambda s: round((s == "Cancelled").mean() * 100, 2)),
        )
        .merge(
            delivered.groupby(["city", "delivery_zone"], as_index=False).agg(
                avg_prep_mins=("kitchen_prep_mins", lambda s: round(s.mean(), 2)),
                avg_dispatch_mins=("rider_dispatch_mins", lambda s: round(s.mean(), 2)),
                avg_delivery_mins=("total_delivery_mins", lambda s: round(s.mean(), 2)),
                sla_compliance_pct=("is_sla_compliant", lambda s: round(s.mean() * 100, 2)),
            ),
            on=["city", "delivery_zone"],
            how="left",
        )
        .sort_values("sla_compliance_pct")
    )

    output_xlsx.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_xlsx, engine="openpyxl") as writer:
        kpi_df.to_excel(writer, sheet_name="Executive_KPIs", index=False)
        zone_df.to_excel(writer, sheet_name="City_Zone_SLA", index=False)
        clean_df.to_excel(writer, sheet_name="Cleaned_Orders", index=False)
    return True


def build_html_report(clean_df: pd.DataFrame, output_html: Path) -> None:
    """Generate a self-contained HTML SLA & Peak-Hour Demand dashboard preview."""
    kpis = compute_sla_kpis(clean_df)
    delivered = clean_df[clean_df["order_status"] == "Delivered"]
    zone_summary = (
        clean_df.groupby(["city", "delivery_zone"], as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            fulfillment_rate_pct=("order_status", lambda s: round((s == "Delivered").mean() * 100, 2)),
            cancellation_rate_pct=("order_status", lambda s: round((s == "Cancelled").mean() * 100, 2)),
        )
        .merge(
            delivered.groupby(["city", "delivery_zone"], as_index=False).agg(
                avg_prep_mins=("kitchen_prep_mins", lambda s: round(s.mean(), 2)),
                avg_dispatch_mins=("rider_dispatch_mins", lambda s: round(s.mean(), 2)),
                avg_delivery_mins=("total_delivery_mins", lambda s: round(s.mean(), 2)),
                sla_compliance_pct=("is_sla_compliant", lambda s: round(s.mean() * 100, 2)),
            ),
            on=["city", "delivery_zone"],
            how="left",
        )
        .sort_values("sla_compliance_pct")
    )

    peak_summary = (
        clean_df.groupby(["city", "demand_window"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            cancellation_rate_pct=("order_status", lambda s: round((s == "Cancelled").mean() * 100, 2)),
        )
        .sort_values(["city", "orders"], ascending=[True, False])
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Food Delivery Operations &amp; SLA Analytics</title>
  <style>
    body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }}
    .container {{ max-width: 1180px; margin: 0 auto; }}
    h1 {{ margin-bottom: 6px; }}
    .subtitle {{ color: #94a3b8; margin-bottom: 24px; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin-bottom: 24px; }}
    .kpi-card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }}
    .kpi-label {{ font-size: 0.8rem; color: #94a3b8; text-transform: uppercase; }}
    .kpi-value {{ font-size: 1.55rem; font-weight: 700; margin-top: 6px; color: #38bdf8; }}
    .panel {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 20px; margin-bottom: 24px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 0.9rem; }}
    th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid #334155; }}
    th {{ color: #94a3b8; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Food Delivery Operations &amp; SLA Analytics</h1>
    <p class="subtitle">Multi-city kitchen prep, rider dispatch efficiency, and on-time SLA compliance</p>

    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">Total Orders</div><div class="kpi-value">{kpis['total_orders']:,}</div></div>
      <div class="kpi-card"><div class="kpi-label">Fulfillment Rate</div><div class="kpi-value">{kpis['order_fulfillment_rate_pct']}%</div></div>
      <div class="kpi-card"><div class="kpi-label">Cancellation Rate</div><div class="kpi-value">{kpis['cancellation_rate_pct']}%</div></div>
      <div class="kpi-card"><div class="kpi-label">Avg Delivery Time</div><div class="kpi-value">{kpis['avg_delivery_time_mins']} min</div></div>
      <div class="kpi-card"><div class="kpi-label">SLA Compliance</div><div class="kpi-value">{kpis['on_time_sla_compliance_pct']}%</div></div>
      <div class="kpi-card"><div class="kpi-label">Peak-Hour Demand</div><div class="kpi-value">{kpis['peak_hour_demand_share_pct']}%</div></div>
    </div>

    <div class="panel">
      <h2>City &amp; Zone SLA Drill-Through (Sorted by Lowest SLA)</h2>
      <table id="zone-table">
        <thead>
          <tr><th>City</th><th>Zone</th><th>Orders</th><th>Fulfillment</th><th>Avg Prep</th><th>Avg Dispatch</th><th>Avg Delivery</th><th>SLA %</th></tr>
        </thead>
        <tbody></tbody>
      </table>
    </div>

    <div class="panel">
      <h2>Peak-Hour Zone Demand Windows</h2>
      <table id="peak-table">
        <thead>
          <tr><th>City</th><th>Demand Window</th><th>Orders</th><th>Cancellation Rate</th></tr>
        </thead>
        <tbody></tbody>
      </table>
    </div>
  </div>
  <script>
    const zones = {json.dumps(zone_summary.to_dict(orient="records"))};
    const peaks = {json.dumps(peak_summary.to_dict(orient="records"))};

    const zoneBody = document.querySelector("#zone-table tbody");
    zones.forEach(r => {{
      zoneBody.innerHTML += `<tr>
        <td>${{r.city}}</td><td>${{r.delivery_zone}}</td><td>${{r.total_orders}}</td>
        <td>${{r.fulfillment_rate_pct}}%</td><td>${{r.avg_prep_mins}}m</td>
        <td>${{r.avg_dispatch_mins}}m</td><td>${{r.avg_delivery_mins}}m</td><td>${{r.sla_compliance_pct}}%</td>
      </tr>`;
    }});

    const peakBody = document.querySelector("#peak-table tbody");
    peaks.forEach(r => {{
      peakBody.innerHTML += `<tr>
        <td>${{r.city}}</td><td>${{r.demand_window}}</td><td>${{r.orders}}</td><td>${{r.cancellation_rate_pct}}%</td>
      </tr>`;
    }});
  </script>
</body>
</html>"""

    output_html.parent.mkdir(parents=True, exist_ok=True)
    output_html.write_text(html, encoding="utf-8")


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    raw_dir = project_root / "data" / "raw"
    if not (raw_dir / "orders_raw.csv").exists():
        from data.generate_delivery_data import main as generate_data

        generate_data()

    orders_df = pd.read_csv(raw_dir / "orders_raw.csv")
    restaurants_df = pd.read_csv(raw_dir / "restaurants.csv")
    partners_df = pd.read_csv(raw_dir / "delivery_partners.csv")

    clean_df = clean_and_join_delivery_data(orders_df, restaurants_df, partners_df)
    processed_path = project_root / "data" / "processed" / "delivery_sla_cleaned.csv"
    processed_path.parent.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(processed_path, index=False)

    kpis = compute_sla_kpis(clean_df)
    print("Cleaned SLA dataset saved:", processed_path)
    for k, v in kpis.items():
        print(f"  {k}: {v}")

    xlsx_path = project_root / "reports" / "food_delivery_sla_report.xlsx"
    if export_excel_workbook(clean_df, xlsx_path):
        print("Excel SLA workbook saved:", xlsx_path)
    else:
        print("openpyxl not installed; skipped .xlsx export (CSV outputs generated).")

    html_path = project_root / "reports" / "sla_dashboard.html"
    build_html_report(clean_df, html_path)
    print("Interactive SLA dashboard saved:", html_path)


if __name__ == "__main__":
    main()
