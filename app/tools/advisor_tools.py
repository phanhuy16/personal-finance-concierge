import logging
from typing import Dict, Any, List
from app.tools.budget_tools import compare_budget

logger = logging.getLogger(__name__)

def get_saving_tips(month: int, year: int) -> dict:
    """Generates personalized savings suggestions based on the month's spending.

    Args:
        month: The month number (1-12).
        year: The year number.

    Returns:
        A dictionary with category-specific saving tips and potential savings in VND.
    """
    try:
        comparison = compare_budget(month, year)
        if comparison.get("status") == "error":
            return comparison

        tips = []
        for comp in comparison.get("comparisons", []):
            cat = comp.get("category")
            spent = comp.get("spent_vnd", 0.0)
            limit = comp.get("limit_vnd", 0.0)
            
            if spent > 0:
                if limit > 0 and spent > limit:
                    # Overbudget tips
                    diff = spent - limit
                    tips.append({
                        "category": cat,
                        "message": f"You exceeded your '{cat}' budget by {diff:,.0f} ₫. Try tracking your daily purchases or cutting down on non-essentials in this category.",
                        "potential_savings_vnd": diff
                    })
                elif limit > 0 and spent > (limit * 0.8):
                    # Near budget limit tips
                    potential = spent * 0.1
                    tips.append({
                        "category": cat,
                        "message": f"You used over 80% of your '{cat}' budget. Saving just 10% on future items could save you around {potential:,.0f} ₫.",
                        "potential_savings_vnd": potential
                    })
                else:
                    # Regular savings tip
                    potential = spent * 0.1
                    tips.append({
                        "category": cat,
                        "message": f"Spend less on '{cat}' by searching for discounts or buying in bulk. Possible saving: {potential:,.0f} ₫.",
                        "potential_savings_vnd": potential
                    })
                    
        # Fallback if no spending recorded yet
        if not tips:
            tips.append({
                "category": "Ăn uống",
                "message": "Cook at home more often instead of ordering delivery to save around 1,000,000 ₫ monthly.",
                "potential_savings_vnd": 1000000.0
            })
            tips.append({
                "category": "Giải trí",
                "message": "Review your active digital subscriptions and cancel any you haven't used this month.",
                "potential_savings_vnd": 200000.0
            })

        return {
            "status": "success",
            "tips": tips[:5]  # Limit to top 5 tips
        }
    except Exception as e:
        logger.error(f"get_saving_tips tool failed: {e}")
        return {"status": "error", "message": str(e)}

def generate_budget_alerts(month: int, year: int) -> dict:
    """Checks for budget overruns or critical spending alerts for a month.

    Args:
        month: The month number.
        year: The year number.

    Returns:
        A list of active warnings, severity ratings, and advice messages.
    """
    try:
        comparison = compare_budget(month, year)
        if comparison.get("status") == "error":
            return comparison
            
        alerts = []
        for comp in comparison.get("comparisons", []):
            cat = comp.get("category")
            spent = comp.get("spent_vnd", 0.0)
            limit = comp.get("limit_vnd", 0.0)
            
            if limit > 0:
                percent = (spent / limit) * 100
                if percent >= 100:
                    alerts.append({
                        "category": cat,
                        "severity": "CRITICAL",
                        "message": f"Budget for '{cat}' has been exceeded by {spent - limit:,.0f} ₫! ({percent:.1f}% spent)"
                    })
                elif percent >= 85:
                    alerts.append({
                        "category": cat,
                        "severity": "WARNING",
                        "message": f"Critical warning: '{cat}' is at {percent:.1f}% of its budget limit."
                    })
                elif percent >= 70:
                    alerts.append({
                        "category": cat,
                        "severity": "INFO",
                        "message": f"Budget warning: '{cat}' has reached {percent:.1f}% of its limit."
                    })
                    
        return {
            "status": "success",
            "alerts": alerts
        }
    except Exception as e:
        logger.error(f"generate_budget_alerts tool failed: {e}")
        return {"status": "error", "message": str(e)}

def analyze_financial_health(month: int, year: int) -> dict:
    """Evaluates the overall financial health rating based on monthly savings.

    Args:
        month: The month number (1-12).
        year: The year number.

    Returns:
        A dictionary containing the financial health summary, savings rate, and advice.
    """
    try:
        comparison = compare_budget(month, year)
        if comparison.get("status") == "error":
            return comparison
            
        total_spent = comparison.get("total_spent_vnd", 0.0)
        
        # Let's assume a default baseline income of 25,000,000 VND if not specified otherwise
        income = 25000000.0
        
        savings = income - total_spent
        saving_rate = (savings / income) if income > 0 else 0.0
        
        recommendations = []
        if saving_rate >= 0.3:
            summary = "Excellent! You are maintaining a high saving rate."
            recommendations.append("Continue investing the saved portion in high-quality savings accounts or mutual funds.")
            recommendations.append("Keep maintaining your category budget limits.")
        elif saving_rate >= 0.1:
            summary = "Good. You are saving a healthy portion of your income, but there is room for improvement."
            recommendations.append("Look at your top 3 categories and reduce spending by 10% next month.")
            recommendations.append("Build up your emergency fund to cover at least 3 months of expenses.")
        elif saving_rate > 0:
            summary = "Alert: Your savings rate is low. You are close to living paycheck-to-paycheck."
            recommendations.append("Immediately establish lower budget caps on Dining out and Entertainment.")
            recommendations.append("Track every single daily transaction to understand where leaks occur.")
        else:
            summary = "Critical Alert: You are spending more than your estimated monthly income!"
            recommendations.append("Cut all discretionary expenditures immediately (shopping, entertainment, eating out).")
            recommendations.append("Review fixed costs (rent, bills) to see if you need to downsize or reduce utility consumption.")
            
        return {
            "status": "success",
            "summary": summary,
            "saving_rate": saving_rate,
            "income_vnd": income,
            "total_spent_vnd": total_spent,
            "savings_vnd": savings,
            "recommendations": recommendations
        }
    except Exception as e:
        logger.error(f"analyze_financial_health tool failed: {e}")
        return {"status": "error", "message": str(e)}
