import logging
from typing import Dict, Any, List
from app.services.firestore_service import FirestoreService

logger = logging.getLogger(__name__)

def get_monthly_summary(month: int, year: int) -> dict:
    """Calculates the total spending and spending by category for a specific month.

    Args:
        month: The month number (1-12).
        year: The year number (e.g., 2026).

    Returns:
        A dictionary with the total amount spent in VND and category breakdown.
    """
    try:
        all_expenses = FirestoreService.get_collection("expenses")
        by_category = {}
        total = 0.0
        
        target_month_str = f"{month:02d}"
        
        for exp in all_expenses:
            exp_date = exp.get("date", "")
            if not exp_date or len(exp_date) < 7:
                continue
            
            exp_year = exp_date[:4]
            exp_month = exp_date[5:7]
            
            if exp_year == str(year) and exp_month == target_month_str:
                amount = float(exp.get("amount_vnd", 0.0))
                category = exp.get("category", "Khác")
                total += amount
                by_category[category] = by_category.get(category, 0.0) + amount
                
        # Save or update summary in Firestore monthly_summaries collection
        summary_id = f"{year}-{month:02d}-default"
        summary_data = {
            "id": summary_id,
            "month": month,
            "year": year,
            "total_spent_vnd": total,
            "by_category": by_category,
            "user_id": "default-user"
        }
        FirestoreService.create_document("monthly_summaries", summary_data, summary_id)
        
        return {
            "status": "success",
            "month": month,
            "year": year,
            "total_spent_vnd": total,
            "by_category": by_category
        }
    except Exception as e:
        logger.error(f"get_monthly_summary tool failed: {e}")
        return {"status": "error", "message": str(e)}

def set_budget(category: str, monthly_limit_vnd: float, month: int, year: int) -> dict:
    """Sets a monthly spending limit for a specific category.

    Args:
        category: The category name (e.g., Ăn uống, Mua sắm).
        monthly_limit_vnd: The spending limit amount in VND.
        month: The month number (1-12).
        year: The year number.

    Returns:
        A dictionary containing the saved budget details.
    """
    try:
        budget_id = f"{year}-{month:02d}-{category}-default"
        budget_data = {
            "id": budget_id,
            "category": category,
            "monthly_limit_vnd": float(monthly_limit_vnd),
            "user_id": "default-user",
            "month": month,
            "year": year
        }
        
        saved_id = FirestoreService.create_document("budgets", budget_data, budget_id)
        return {
            "status": "success",
            "budget_id": saved_id,
            "data": budget_data
        }
    except Exception as e:
        logger.error(f"set_budget tool failed: {e}")
        return {"status": "error", "message": str(e)}

def compare_budget(month: int, year: int) -> dict:
    """Compares actual spending against category budgets for a month.

    Args:
        month: The month number (1-12).
        year: The year number.

    Returns:
        A dictionary comparing the limits, actual spent amounts, and status.
    """
    try:
        # 1. Get spending summary
        summary_resp = get_monthly_summary(month, year)
        if summary_resp.get("status") == "error":
            return summary_resp
            
        actuals = summary_resp.get("by_category", {})
        total_spent = summary_resp.get("total_spent_vnd", 0.0)
        
        # 2. Get budgets
        all_budgets = FirestoreService.get_collection("budgets")
        category_budgets = {}
        total_budget = 0.0
        
        for b in all_budgets:
            if b.get("month") == month and b.get("year") == year:
                cat = b.get("category")
                limit = float(b.get("monthly_limit_vnd", 0.0))
                category_budgets[cat] = limit
                total_budget += limit
                
        # 3. Build comparisons list
        comparisons = []
        over_budget = False
        
        # Merge all active categories from either budgets or actuals
        all_categories = set(actuals.keys()).union(set(category_budgets.keys()))
        
        for cat in all_categories:
            limit = category_budgets.get(cat, 0.0)
            spent = actuals.get(cat, 0.0)
            remaining = limit - spent
            status = "OK"
            if limit > 0 and spent > limit:
                status = "OVER_BUDGET"
                over_budget = True
                
            comparisons.append({
                "category": cat,
                "limit_vnd": limit,
                "spent_vnd": spent,
                "remaining_vnd": remaining,
                "status": status
            })
            
        return {
            "status": "success",
            "month": month,
            "year": year,
            "total_budget_vnd": total_budget,
            "total_spent_vnd": total_spent,
            "over_budget": over_budget,
            "comparisons": comparisons
        }
    except Exception as e:
        logger.error(f"compare_budget tool failed: {e}")
        return {"status": "error", "message": str(e)}

def get_spending_trend(category: str, months: int) -> dict:
    """Fetches spending trends for a category over the last N months.

    Args:
        category: The category name to analyze, or "ALL".
        months: The number of past months to retrieve.

    Returns:
        A dictionary containing historical monthly spending data.
    """
    try:
        # Determine month list (simple calculation going backwards)
        import datetime
        now = datetime.date.today()
        month_list = []
        
        curr_year = now.year
        curr_month = now.month
        
        for _ in range(months):
            month_list.append((curr_month, curr_year))
            curr_month -= 1
            if curr_month == 0:
                curr_month = 12
                curr_year -= 1
                
        # Reverse to get chronological order
        month_list.reverse()
        
        trends = []
        all_expenses = FirestoreService.get_collection("expenses")
        
        for m, y in month_list:
            spent = 0.0
            month_str = f"{m:02d}"
            
            for exp in all_expenses:
                exp_date = exp.get("date", "")
                if not exp_date or len(exp_date) < 7:
                    continue
                exp_year = exp_date[:4]
                exp_month = exp_date[5:7]
                
                if exp_year == str(y) and exp_month == month_str:
                    if category == "ALL" or exp.get("category") == category:
                        spent += float(exp.get("amount_vnd", 0.0))
            
            trends.append({
                "label": f"{m}/{y}",
                "month": m,
                "year": y,
                "spent_vnd": spent
            })
            
        return {
            "status": "success",
            "category": category,
            "trends": trends
        }
    except Exception as e:
        logger.error(f"get_spending_trend tool failed: {e}")
        return {"status": "error", "message": str(e)}
