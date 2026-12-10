"""
Tests for restocking API endpoints.
"""
import pytest


class TestRestockingEndpoints:
    """Test suite for restocking recommendation and order endpoints."""

    def test_zero_budget_recommends_nothing(self, client):
        """Test that a zero budget yields no recommendations."""
        response = client.get("/api/restocking?budget=0")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total_cost"] == 0

    def test_recommendation_respects_budget(self, client):
        """Test that the recommended total never exceeds the budget."""
        for budget in (500, 5000, 50000):
            data = client.get(f"/api/restocking?budget={budget}").json()
            assert data["total_cost"] <= budget
            assert data["budget_remaining"] >= 0
            for item in data["items"]:
                assert 1 <= item["recommended_quantity"] <= item["shortfall"]

    def test_increasing_trend_first(self, client):
        """Test that items with growing demand are prioritized."""
        items = client.get("/api/restocking?budget=1000000").json()["items"]
        ranks = {"increasing": 0, "stable": 1, "decreasing": 2}
        trends = [ranks[i["trend"]] for i in items]
        assert trends == sorted(trends)

    def test_category_filter(self, client):
        """Test filtering recommendations by category."""
        items = client.get("/api/restocking?budget=1000000&category=Sensors").json()["items"]
        assert all(i["category"] == "Sensors" for i in items)

    def test_create_order_and_list(self, client):
        """Test placing an order and finding it in the list."""
        payload = {"budget": 10000, "items": [{"sku": "FLT-405", "quantity": 10},
                                              {"sku": "MTR-304", "quantity": 2}]}
        response = client.post("/api/restocking-orders", json=payload)
        assert response.status_code == 201
        order = response.json()
        assert order["status"] == "Submitted"
        assert order["lead_time_days"] == 35  # slowest supplier (MTR-304)
        assert order["total_cost"] == pytest.approx(10 * 9.40 + 2 * 480.00)

        listed = client.get("/api/restocking-orders").json()
        assert listed[0]["id"] == order["id"]

    def test_order_over_budget_rejected(self, client):
        """Test that an order above the budget returns 400."""
        response = client.post("/api/restocking-orders",
                               json={"budget": 10, "items": [{"sku": "MTR-304", "quantity": 1}]})
        assert response.status_code == 400

    def test_order_unknown_sku_rejected(self, client):
        """Test that an unknown SKU returns 400."""
        response = client.post("/api/restocking-orders",
                               json={"budget": 1000, "items": [{"sku": "NOPE-1", "quantity": 1}]})
        assert response.status_code == 400

    def test_empty_order_rejected(self, client):
        """Test that an empty order returns 400."""
        response = client.post("/api/restocking-orders", json={"budget": 1000, "items": []})
        assert response.status_code == 400
