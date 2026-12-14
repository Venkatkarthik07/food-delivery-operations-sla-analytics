"""Generate multi-city order, restaurant, and delivery partner datasets with realistic SLA bottlenecks."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


CITIES_AND_ZONES = {
    "Mumbai": ["Andheri", "Bandra", "Lower Parel", "Powai"],
    "Bengaluru": ["Koramangala", "Indiranagar", "Whitefield", "HSR Layout"],
    "Hyderabad": ["Madhapur", "Banjara Hills", "Gachibowli", "Jubilee Hills"],
    "Delhi": ["Connaught Place", "Saket", "Hauz Khas", "Dwarka"],
}

CITY_TYPOS = {
    "Mumbai": ["Mumbai", "mumbai ", "MUMBAI"],
    "Bengaluru": ["Bengaluru", "bengaluru", "Bangalore"],
    "Hyderabad": ["Hyderabad", "hyderabad "],
    "Delhi": ["Delhi", "New Delhi", "delhi"],
}


def generate_multi_city_datasets(n_orders: int = 3500, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create raw restaurants, delivery_partners, and orders DataFrames."""
    rng = np.random.default_rng(seed)

    # 1. Restaurants
    restaurants_rows = []
    idx = 1
    cuisines = ["North Indian", "Biryani", "Chinese", "Fast Food", "South Indian", "Pizza"]
    for city, zones in CITIES_AND_ZONES.items():
        for zone in zones:
            for _ in range(5):
                restaurants_rows.append(
                    {
                        "restaurant_id": f"REST-{idx:03d}",
                        "restaurant_name": f"{zone} Kitchen #{idx}",
                        "city": city,
                        "zone": zone,
                        "cuisine_type": rng.choice(cuisines),
                        "target_prep_mins": int(rng.choice([14, 16, 18, 22])),
                    }
                )
                idx += 1
    restaurants_df = pd.DataFrame(restaurants_rows)

    # 2. Delivery Partners
    partners_rows = []
    for p_idx in range(1, 161):
        city = list(CITIES_AND_ZONES.keys())[p_idx % 4]
        partners_rows.append(
            {
                "partner_id": f"RDR-{p_idx:03d}",
                "city": city,
                "vehicle_type": rng.choice(["Bike", "Scooter", "EV Scooter"], p=[0.45, 0.35, 0.20]),
                "partner_rating": round(float(rng.uniform(3.9, 4.95)), 2),
                "shift_type": rng.choice(["Full-Time", "Peak-Part-Time"], p=[0.65, 0.35]),
            }
        )
    partners_df = pd.DataFrame(partners_rows)

    # 3. Orders across 30 days with lunch & dinner peaks
    base_start = pd.Timestamp("2026-10-01")
    hour_probs = np.array(
        [
            0.01, 0.005, 0.005, 0.005, 0.005, 0.01,
            0.015, 0.02, 0.03, 0.03, 0.04, 0.06,
            0.11, 0.12, 0.07, 0.03, 0.03, 0.04,
            0.07, 0.11, 0.11, 0.05, 0.02, 0.01,
        ]
    )
    hour_probs /= hour_probs.sum()

    rest_sample = restaurants_df.sample(n=n_orders, replace=True, random_state=seed).reset_index(drop=True)
    hours = rng.choice(np.arange(24), size=n_orders, p=hour_probs)
    days = rng.integers(0, 30, size=n_orders)
    mins = rng.integers(0, 60, size=n_orders)
    timestamps = [base_start + pd.Timedelta(days=int(d), hours=int(h), minutes=int(m)) for d, h, m in zip(days, hours, mins)]

    is_peak = np.isin(hours, [12, 13, 14, 19, 20, 21, 22])
    cancel_prob = np.where(is_peak, 0.095, 0.045)
    is_cancelled = rng.binomial(1, cancel_prob)

    partner_ids = []
    for city, cancelled in zip(rest_sample["city"], is_cancelled):
        if cancelled and rng.random() < 0.45:
            partner_ids.append(None)
        else:
            city_partners = partners_df.loc[partners_df["city"] == city, "partner_id"].values
            partner_ids.append(rng.choice(city_partners))

    prep_mins = rest_sample["target_prep_mins"].values + rng.normal(2.0, 4.5, size=n_orders) + np.where(is_peak, 4.5, 0.0)
    dispatch_mins = rng.gamma(shape=2.4, scale=2.6, size=n_orders) + np.where(is_peak, 3.8, 0.0)
    transit_mins = rng.normal(13.0, 4.0, size=n_orders) + np.where(rest_sample["city"].isin(["Mumbai", "Bengaluru"]), 3.0, 0.0)

    prep_mins = np.round(np.clip(prep_mins, 6.0, 45.0), 1)
    dispatch_mins = np.round(np.clip(dispatch_mins, 2.0, 32.0), 1)
    transit_mins = np.round(np.clip(transit_mins, 5.0, 35.0), 1)

    orders_df = pd.DataFrame(
        {
            "order_id": [f"ORD-{100000 + i}" for i in range(n_orders)],
            "order_timestamp": [ts.strftime("%Y-%m-%d %H:%M:%S") for ts in timestamps],
            "restaurant_id": rest_sample["restaurant_id"],
            "partner_id": partner_ids,
            "city_raw": [rng.choice(CITY_TYPOS[c]) for c in rest_sample["city"]],
            "delivery_zone": rest_sample["zone"],
            "order_status": np.where(is_cancelled == 1, "Cancelled", "Delivered"),
            "cancellation_reason": [
                rng.choice(["Rider Unavailable", "Restaurant Delay", "Customer Cancelled"]) if c == 1 else None
                for c in is_cancelled
            ],
            "kitchen_prep_mins": np.where(is_cancelled == 1, np.nan, prep_mins),
            "rider_dispatch_mins": np.where(is_cancelled == 1, np.nan, dispatch_mins),
            "transit_mins": np.where(is_cancelled == 1, np.nan, transit_mins),
            "sla_target_mins": 40,
            "order_value": np.round(rng.uniform(140.0, 1250.0, size=n_orders), 2),
        }
    )

    # Inject minor missing prep/dispatch values & duplicate orders for cleaning pipeline
    delivered_idx = orders_df.index[orders_df["order_status"] == "Delivered"].to_numpy()
    missing_prep = rng.choice(delivered_idx, size=30, replace=False)
    orders_df.loc[missing_prep, "kitchen_prep_mins"] = np.nan
    orders_df = pd.concat([orders_df, orders_df.sample(n=20, random_state=seed)], ignore_index=True)

    return orders_df, restaurants_df, partners_df


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    raw_dir = project_root / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    orders_df, restaurants_df, partners_df = generate_multi_city_datasets()
    orders_df.to_csv(raw_dir / "orders_raw.csv", index=False)
    restaurants_df.to_csv(raw_dir / "restaurants.csv", index=False)
    partners_df.to_csv(raw_dir / "delivery_partners.csv", index=False)
    print(f"Generated datasets in {raw_dir}: orders={len(orders_df)}, restaurants={len(restaurants_df)}, partners={len(partners_df)}")


if __name__ == "__main__":
    main()
