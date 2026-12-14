"""Tests for the Food Delivery SLA Analytics Flask web interface and API."""

from __future__ import annotations

import unittest

from app import create_app


class TestFoodDeliveryWebApp(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.client = self.app.test_client()

    def test_index_renders(self) -> None:
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Food Delivery Operations", res.data)

    def test_api_sla_filtering(self) -> None:
        all_res = self.client.get("/api/sla")
        self.assertEqual(all_res.status_code, 200)
        all_data = all_res.get_json()
        self.assertEqual(all_data["kpis"]["total_orders"], 3500)

        filtered_res = self.client.get("/api/sla?city=Mumbai&demand_window=Dinner+Peak")
        self.assertEqual(filtered_res.status_code, 200)
        filtered_data = filtered_res.get_json()
        self.assertGreater(filtered_data["kpis"]["total_orders"], 0)
        self.assertLess(filtered_data["kpis"]["total_orders"], 3500)


if __name__ == "__main__":
    unittest.main()
