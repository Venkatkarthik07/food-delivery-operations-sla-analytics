"""Unit tests for food delivery data cleaning, multi-table joins, and SLA KPIs."""

from __future__ import annotations

import unittest
import pandas as pd

from data.generate_delivery_data import generate_multi_city_datasets
from src.sla_pipeline import clean_and_join_delivery_data, compute_sla_kpis, normalize_city


class TestFoodDeliverySLAPipeline(unittest.TestCase):
    def test_city_normalization(self) -> None:
        self.assertEqual(normalize_city("Bangalore"), "Bengaluru")
        self.assertEqual(normalize_city(" mumbai "), "Mumbai")
        self.assertEqual(normalize_city("New Delhi"), "Delhi")

    def test_clean_and_join_deduplicates_and_computes_sla(self) -> None:
        orders_df, restaurants_df, partners_df = generate_multi_city_datasets(n_orders=200, seed=11)
        clean_df = clean_and_join_delivery_data(orders_df, restaurants_df, partners_df)

        self.assertEqual(len(clean_df), 200)
        self.assertEqual(clean_df["order_id"].nunique(), 200)
        delivered = clean_df[clean_df["order_status"] == "Delivered"]
        self.assertFalse(delivered["kitchen_prep_mins"].isna().any())
        self.assertFalse(delivered["total_delivery_mins"].isna().any())
        self.assertFalse(clean_df["restaurant_name"].isna().any())

    def test_compute_sla_kpis(self) -> None:
        sample = pd.DataFrame(
            {
                "order_id": ["O1", "O2", "O3"],
                "order_status": ["Delivered", "Delivered", "Cancelled"],
                "total_delivery_mins": [35.0, 45.0, None],
                "kitchen_prep_mins": [15.0, 20.0, None],
                "rider_dispatch_mins": [8.0, 12.0, None],
                "is_sla_compliant": [1, 0, 0],
                "demand_window": ["Lunch Peak", "Dinner Peak", "Off-Peak"],
            }
        )
        kpis = compute_sla_kpis(sample)
        self.assertEqual(kpis["total_orders"], 3)
        self.assertEqual(kpis["fulfilled_orders"], 2)
        self.assertEqual(kpis["cancelled_orders"], 1)
        self.assertEqual(kpis["order_fulfillment_rate_pct"], 66.67)
        self.assertEqual(kpis["cancellation_rate_pct"], 33.33)
        self.assertEqual(kpis["on_time_sla_compliance_pct"], 50.0)


if __name__ == "__main__":
    unittest.main()
