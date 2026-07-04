import datetime
import uuid
import logging
from typing import Dict, Any, List
from app.services.firestore_service import FirestoreService

logger = logging.getLogger(__name__)

# Categories mapped to English and Vietnamese
CATEGORIES = {
    "Ăn uống": "Food & Dining",
    "Nhà ở": "Housing",
    "Di chuyển": "Transportation",
    "Mua sắm": "Shopping",
    "Sức khỏe": "Healthcare",
    "Giáo dục": "Education",
    "Giải trí": "Entertainment",
    "Tiết kiệm": "Savings",
    "Hóa đơn": "Bills & Utilities",
    "Khác": "Other"
}

def categorize_expense(description: str, amount_vnd: float) -> dict:
    """Categorizes a Vietnamese expense based on its description and amount.

    Args:
        description: The description or name of the expense.
        amount_vnd: The expense amount in VND.

    Returns:
        A dictionary containing the assigned Vietnamese category.
    """
    desc = description.lower()
    
    # Basic keyword mapping for fallback categorization
    category = "Khác"
    if any(k in desc for k in ["ăn", "uống", "phở", "bún", "cơm", "nhà hàng", "coffee", "cà phê", "food", "dining", "grabfood", "shopeefood"]):
        category = "Ăn uống"
    elif any(k in desc for k in ["nhà", "phòng", "thuê", "rent", "apartment", "house", "homestay"]):
        category = "Nhà ở"
    elif any(k in desc for k in ["xe", "xăng", "bus", "taxi", "grab", "be", "di chuyển", "transportation", "metro", "vé"]):
        category = "Di chuyển"
    elif any(k in desc for k in ["mua sắm", "shopping", "quần áo", "giày", "tiki", "shopee", "lazada", "siêu thị"]):
        category = "Mua sắm"
    elif any(k in desc for k in ["thuốc", "bệnh viện", "bác sĩ", "khám", "sức khỏe", "med", "hospital", "phòng khám"]):
        category = "Sức khỏe"
    elif any(k in desc for k in ["học", "sách", "tuition", "course", "education", "giáo dục", "trường"]):
        category = "Giáo dục"
    elif any(k in desc for k in ["game", "phim", "cgv", "netflix", "youtube", "giải trí", "entertainment", "nhạc", "concert"]):
        category = "Giải trí"
    elif any(k in desc for k in ["tiết kiệm", "tích lũy", "đầu tư", "saving", "invest", "vàng", "cổ phiếu"]):
        category = "Tiết kiệm"
    elif any(k in desc for k in ["điện", "nước", "internet", "cáp", "wifi", "bill", "hóa đơn", "utilities"]):
        category = "Hóa đơn"

    return {
        "status": "success",
        "category": category,
        "category_en": CATEGORIES[category],
        "description": description,
        "amount_vnd": amount_vnd
    }

def store_expense(description: str, amount_vnd: float, category: str, date: str) -> dict:
    """Stores the categorized personal expense into the database.

    Args:
        description: The description of the expense.
        amount_vnd: The numeric amount of the expense in VND.
        category: The category of the expense.
        date: The date of the expense in YYYY-MM-DD format.

    Returns:
        A dictionary containing the stored expense ID and details.
    """
    try:
        # Validate date format, if invalid use today
        try:
            datetime.datetime.strptime(date, "%Y-%m-%d")
            validated_date = date
        except ValueError:
            validated_date = datetime.date.today().strftime("%Y-%m-%d")

        doc_id = str(uuid.uuid4())
        expense_data = {
            "id": doc_id,
            "description": description,
            "amount_vnd": float(amount_vnd),
            "category": category,
            "date": validated_date,
            "user_id": "default-user",
            "created_at": datetime.datetime.utcnow().isoformat()
        }
        
        saved_id = FirestoreService.create_document("expenses", expense_data, doc_id)
        
        return {
            "status": "success",
            "expense_id": saved_id,
            "data": expense_data
        }
    except Exception as e:
        logger.error(f"store_expense tool failed: {e}")
        return {"status": "error", "message": str(e)}

def list_expenses(month: int, year: int, category: str) -> dict:
    """Lists expenses filtered by month, year, and optionally category.

    Args:
        month: The month number (1-12).
        year: The year number (e.g., 2026).
        category: The category name to filter by, or "ALL" for all categories.

    Returns:
        A dictionary containing the list of matching expenses.
    """
    try:
        all_expenses = FirestoreService.get_collection("expenses")
        filtered = []
        
        target_month_str = f"{month:02d}"
        
        for exp in all_expenses:
            # Date format: YYYY-MM-DD
            exp_date = exp.get("date", "")
            if not exp_date or len(exp_date) < 7:
                continue
                
            exp_year = exp_date[:4]
            exp_month = exp_date[5:7]
            
            if exp_year == str(year) and exp_month == target_month_str:
                if category == "ALL" or exp.get("category") == category:
                    filtered.append(exp)
                    
        # Sort by date descending
        filtered.sort(key=lambda x: x.get("date", ""), reverse=True)
        
        return {
            "status": "success",
            "month": month,
            "year": year,
            "category": category,
            "expenses": filtered,
            "count": len(filtered)
        }
    except Exception as e:
        logger.error(f"list_expenses tool failed: {e}")
        return {"status": "error", "message": str(e)}

def delete_expense(expense_id: str) -> dict:
    """Deletes an expense record from the database.

    Args:
        expense_id: The ID of the expense document to delete.

    Returns:
        A dictionary containing the status of the operation.
    """
    try:
        success = FirestoreService.delete_document("expenses", expense_id)
        return {
            "status": "success" if success else "failed",
            "expense_id": expense_id
        }
    except Exception as e:
        logger.error(f"delete_expense tool failed: {e}")
        return {"status": "error", "message": str(e)}
