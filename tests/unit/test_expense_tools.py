import pytest
from app.services.firestore_service import FirestoreService
from app.tools.expense_tools import (
    categorize_expense,
    store_expense,
    list_expenses,
    delete_expense,
)

@pytest.fixture(autouse=True)
def setup_test_db():
    # Use mock db for tests
    FirestoreService._client = "MOCK"
    FirestoreService.reset_mock_db()
    yield

def test_categorize_expense():
    res1 = categorize_expense("mua phở ăn sáng", 50000)
    assert res1["category"] == "Ăn uống"
    
    res2 = categorize_expense("mua giày mới shopee", 350000)
    assert res2["category"] == "Mua sắm"
    
    res3 = categorize_expense("đóng tiền điện wifi tháng 6", 800000)
    assert res3["category"] == "Hóa đơn"

def test_store_expense():
    res = store_expense("Ăn trưa", 120000, "Ăn uống", "2026-06-29")
    assert res["status"] == "success"
    expense_id = res["expense_id"]
    assert expense_id is not None
    
    # Retrieve
    stored = FirestoreService.get_document("expenses", expense_id)
    assert stored is not None
    assert stored["description"] == "Ăn trưa"
    assert stored["amount_vnd"] == 120000
    assert stored["category"] == "Ăn uống"
    assert stored["date"] == "2026-06-29"

def test_list_expenses():
    store_expense("Ăn sáng", 30000, "Ăn uống", "2026-06-01")
    store_expense("Ăn trưa", 70000, "Ăn uống", "2026-06-02")
    store_expense("Vé xe bus", 10000, "Di chuyển", "2026-06-03")
    store_expense("Ăn tối", 150000, "Ăn uống", "2026-07-01") # different month
    
    res = list_expenses(6, 2026, "Ăn uống")
    assert res["status"] == "success"
    assert len(res["expenses"]) == 2
    assert res["expenses"][0]["description"] == "Ăn trưa" # sorted desc

    res_all = list_expenses(6, 2026, "ALL")
    assert len(res_all["expenses"]) == 3

def test_delete_expense():
    res = store_expense("Ăn trưa", 120000, "Ăn uống", "2026-06-29")
    expense_id = res["expense_id"]
    
    del_res = delete_expense(expense_id)
    assert del_res["status"] == "success"
    
    # Check deleted
    assert FirestoreService.get_document("expenses", expense_id) is None
