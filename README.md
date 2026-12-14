# Food Delivery Operations & SLA Analytics

Multi-city food delivery operations analytics project built with **Python (Pandas)**, **MySQL**, **Excel**, and **Power BI** to evaluate kitchen preparation times, rider dispatch efficiency, and on-time SLA compliance.

## Overview
- **Multi-Table Data Pipeline**: Cleans, deduplicates, normalizes city names, and joins order logs, restaurant metadata, and delivery partner records.
- **Operational KPIs**: Computes **Order Fulfillment Rate**, **Average Delivery Time**, **Cancellation Rate**, **On-Time SLA Compliance %**, **Average Kitchen Prep Time**, **Average Rider Dispatch Time**, and **Peak-Hour Zone Demand**.
- **Bottleneck & Drill-Through Insights**: Separates Kitchen Prep Delays from Rider Dispatch Delays across cities (`Mumbai`, `Bengaluru`, `Hyderabad`, `Delhi`) and delivery zones during Lunch and Dinner peaks.

## Tech Stack
- **Languages & Libraries**: Python, Pandas, NumPy, SQL
- **Database**: MySQL (`sql/delivery_sla_queries.sql`)
- **BI & Reporting**: Power BI (DAX measures & regional drill-through guide), Excel (`openpyxl`), HTML Dashboard

## Project Structure
```text
food-delivery-operations-sla-analytics/
├── data/
│   ├── generate_delivery_data.py   # Multi-city orders, restaurants, and riders generator
│   ├── raw/                        # Raw CSV exports
│   └── processed/                  # Cleaned & joined SLA dataset
├── powerbi/
│   └── DAX_Measures.md             # Power BI DAX formulas, slicers, and drill-through setup
├── reports/
│   └── sla_dashboard.html          # Interactive SLA & peak-hour demand HTML dashboard
├── sql/
│   └── delivery_sla_queries.sql    # MySQL schema, joins, SLA views, and bottleneck queries
├── src/
│   └── sla_pipeline.py             # Python/Pandas cleaning, joining, KPI & report generator
├── tests/
│   └── test_sla_pipeline.py        # Unit tests for joins, cleaning, and SLA calculations
└── requirements.txt
```

## Quick Start

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Generate multi-city data, run SLA pipeline, and build dashboard**
   ```bash
   python -m data.generate_delivery_data
   python -m src.sla_pipeline
   ```

3. **Run unit tests**
   ```bash
   python -m unittest discover -s tests -v
   ```

4. **MySQL & Power BI Setup**
   - Run `sql/delivery_sla_queries.sql` in MySQL to create normalized tables and views (`v_delivery_executive_kpis`, `v_city_zone_sla_summary`, `v_peak_hour_zone_demand`).
   - Connect Power BI Desktop to `data/processed/delivery_sla_cleaned.csv` or the MySQL views using the DAX measures in `powerbi/DAX_Measures.md`.
