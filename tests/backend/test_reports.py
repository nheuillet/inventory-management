"""
Tests for reports API endpoints.
"""
import pytest


class TestReportsEndpoints:
    """Test suite for /api/reports/* endpoints."""

    def test_get_quarterly_reports(self, client):
        """Test getting quarterly reports without filters."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        for q in data:
            for field in ["quarter", "total_orders", "total_revenue",
                          "delivered_orders", "avg_order_value", "fulfillment_rate"]:
                assert field in q
            assert 0 <= q["fulfillment_rate"] <= 100

    def test_quarterly_sorted(self, client):
        """Test quarters are sorted chronologically."""
        data = client.get("/api/reports/quarterly").json()
        quarters = [q["quarter"] for q in data]
        assert quarters == sorted(quarters)

    def test_quarterly_totals_match_orders(self, client):
        """Test quarterly order counts add up to all orders."""
        orders = client.get("/api/orders").json()
        data = client.get("/api/reports/quarterly").json()
        assert sum(q["total_orders"] for q in data) == len(orders)

    def test_quarterly_avg_order_value_calculation(self, client):
        """Test avg order value equals revenue / orders."""
        for q in client.get("/api/reports/quarterly").json():
            assert abs(q["avg_order_value"] - q["total_revenue"] / q["total_orders"]) < 0.01

    def test_quarterly_by_warehouse(self, client):
        """Test the warehouse filter is applied to quarterly reports."""
        orders = client.get("/api/orders?warehouse=Tokyo").json()
        data = client.get("/api/reports/quarterly?warehouse=Tokyo").json()
        assert sum(q["total_orders"] for q in data) == len(orders)

    def test_quarterly_by_month(self, client):
        """Test the month filter limits quarterly reports to one quarter."""
        data = client.get("/api/reports/quarterly?month=2025-03").json()
        assert len(data) == 1
        assert data[0]["quarter"] == "Q1-2025"

    def test_quarterly_by_status_delivered(self, client):
        """Test a Delivered-only filter yields a 100% fulfillment rate."""
        data = client.get("/api/reports/quarterly?status=delivered").json()
        assert len(data) > 0
        for q in data:
            assert q["fulfillment_rate"] == 100

    def test_quarterly_empty_result(self, client):
        """Test filters matching nothing return an empty list."""
        response = client.get("/api/reports/quarterly?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_monthly_trends(self, client):
        """Test getting monthly trends without filters."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert len(data) > 0
        months = [m["month"] for m in data]
        assert months == sorted(months)
        for m in data:
            assert len(m["month"]) == 7
            assert m["order_count"] > 0
            assert m["delivered_count"] <= m["order_count"]

    def test_monthly_trends_by_category(self, client):
        """Test the category filter is applied to monthly trends."""
        orders = client.get("/api/orders?category=sensors").json()
        data = client.get("/api/reports/monthly-trends?category=sensors").json()
        assert sum(m["order_count"] for m in data) == len(orders)

    def test_monthly_trends_by_month(self, client):
        """Test the month filter returns only that month."""
        data = client.get("/api/reports/monthly-trends?month=2025-02").json()
        assert [m["month"] for m in data] == ["2025-02"]

    def test_monthly_trends_by_quarter(self, client):
        """Test quarter filter returns the quarter's months."""
        data = client.get("/api/reports/monthly-trends?month=Q2-2025").json()
        assert {m["month"] for m in data} <= {"2025-04", "2025-05", "2025-06"}

    def test_monthly_revenue_matches_quarterly(self, client):
        """Test monthly and quarterly revenue totals agree."""
        monthly = client.get("/api/reports/monthly-trends").json()
        quarterly = client.get("/api/reports/quarterly").json()
        assert abs(sum(m["revenue"] for m in monthly)
                   - sum(q["total_revenue"] for q in quarterly)) < 0.01
