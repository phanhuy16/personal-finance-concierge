import pytest
from app.services.firestore_service import FirestoreService
from app.tools.expense_tools import store_expense
from app.tools.budget_tools import (
    set_budget,
    get_monthly_summary,
    compare_budget,
    get_spending_trend,
)

@pytest.fixture(autouse=True)
def setup_test_db():
    FirestoreService._client = "MOCK"
    FirestoreService.reset_mock_db()
    yield

def test_set_budget():
    res = set_budget("Ăn uống", 5000000, 6, 2026)
    assert res["status"] == "success"
    budget_id = res["budget_id"]
    assert budget_id is not None
    
    stored = FirestoreService.get_document("budgets", budget_id)
    assert stored is not None
    assert stored["category"] == "Ăn uống"
    assert stored["monthly_limit_vnd"] == 5000000.0

def test_get_monthly_summary():
    store_expense("Ăn sáng", 50000, "Ăn uống", "2026-06-15")
    store_expense("Mua sắm shopee", 150000, "Mua sắm", "2026-06-16")
    store_expense("Ăn tối", 100000, "Ăn uống", "2026-06-17")
    
    summary = get_monthly_summary(6, 2026)
    assert summary["status"] == "success"
    assert summary["total_spent_vnd"] == 300000.0
    assert summary["by_category"]["Ăn uống"] == 150000.0
    assert summary["by_category"]["Mua sắm"] == 150000.0

def test_compare_budget():
    # Set budgets
    set_budget("Ăn uống", 200000, 6, 2026)
    set_budget("Mua sắm", 500000, 6, 2026)
    
    # Store expenses
    store_expense("Ăn trưa thịnh soạn", 250000, "Ăn uống", "2026-06-15") # Over budget
    store_expense("Áo thun", 150000, "Mua sắm", "2026-06-16") # Under budget
    
    comp = compare_budget(6, 2026)
    assert comp["status"] == "success"
    assert comp["total_budget_vnd"] == 700000.0
    assert comp["total_spent_vnd"] == 400000.0
    assert comp["over_budget"] is True
    
    # Check category results
    comparisons = comp["comparisons"]
    food_comp = next(c for c in comparisons if c["category"] == "Ăn uống")
    assert food_comp["status"] == "OVER_BUDGET"
    assert food_comp["spent_vnd"] == 250000.0
    assert food_comp["limit_vnd"] == 200000.0
    assert food_comp["remaining_vnd"] == -50000.0
    
    shop_comp = next(c for c in comparisons if c["category"] == "Mua sắm")
    assert shop_comp["status"] == "OK"
    assert shop_comp["spent_vnd"] == 150000.0
    assert shop_comp["limit_vnd"] == 500000.0
    assert shop_comp["remaining_vnd"] == 350000.0
