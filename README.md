# Food Delivery Operations & SLA Analytics

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-ETL%20%26%20Joins-150458?logo=pandas&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-SLA%20Views-4479A1?logo=mysql&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Regional%20Drillthrough-F2C811?logo=powerbi&logoColor=black)

Multi-city food delivery operations analytics covering kitchen preparation times, rider dispatch efficiency, peak-hour zone demand, and on-time SLA compliance across Mumbai, Bengaluru, Hyderabad, and Delhi.

## Overview
Delivery delays usually split between kitchen prep bottlenecks and peak-hour rider dispatch congestion. This project cleans raw multi-city order logs (`3,520` raw rows deduplicated to `3,500` orders), joins them with `80` restaurants and `160` delivery partners, and tracks operational KPIs for Power BI and Excel reporting.

## Sample Run Summary

| Operational KPI | Value |
| :--- | ---: |
| Total Orders | 3,500 |
| Fulfilled Orders | 3,220 |
| Cancelled Orders | 280 |
| Order Fulfillment Rate | 92.0% |
| Cancellation Rate | 8.0% |
| Average Delivery Time | 45.55 mins |
| Average Kitchen Prep Time | 22.23 mins |
| Average Rider Dispatch Time | 8.57 mins |
| On-Time SLA Compliance (<= 40 mins) | 26.77% |
| Peak-Hour Demand Share (Lunch & Dinner) | 59.17% |

## Files & Components
- `app.py` — interactive Flask dashboard (`http://127.0.0.1:5002`) with live city, zone, demand window, cuisine, and vehicle slicers
- `data/generate_delivery_data.py` — generates multi-city `orders_raw.csv`, `restaurants.csv`, and `delivery_partners.csv`
- `src/sla_pipeline.py` — normalizes city names (`Bangalore` → `Bengaluru`, `New Delhi` → `Delhi`), deduplicates orders, joins restaurant & rider tables, flags bottleneck stages (`Kitchen Prep Delay`, `Rider Dispatch Delay`, `On-Track`), and outputs cleaned CSV, Excel workbook, and HTML summary
- `sql/delivery_sla_queries.sql` — MySQL DDL and views (`v_delivery_executive_kpis`, `v_city_zone_sla_summary`, `v_peak_hour_zone_demand`)
- `powerbi/DAX_Measures.md` — Power BI DAX measures and city/zone drill-through setup
- `tests/test_sla_pipeline.py` — unit tests for city normalization, joins, missing prep imputation, and SLA KPI formulas

## Quick Start
```bash
pip install -r requirements.txt
python -m data.generate_delivery_data
python -m src.sla_pipeline
python -m unittest discover -s tests -v
python app.py
```

Open `http://127.0.0.1:5002` in your browser for the interactive SLA web dashboard, open `reports/sla_dashboard.html` for the static snapshot, or import `data/processed/delivery_sla_cleaned.csv` into Power BI Desktop.

## Author
**Kasamsetty Venkata Karthik** — [GitHub](https://github.com/Venkatkarthik07) · venkatakarthik.6304@gmail.com
