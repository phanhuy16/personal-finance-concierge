from pydantic import BaseModel, Field
from typing import Optional, Dict, List

class Expense(BaseModel):
    """Schema for individual expense logs in VND."""
    id: Optional[str] = Field(None, description="The Firestore document ID.")
    description: str = Field(description="Description of the expense.")
    amount_vnd: float = Field(description="The numeric amount of the expense in VND.")
    category: str = Field(description="Category of the expense (e.g., Eating, Housing).")
    date: str = Field(description="Date of the expense in YYYY-MM-DD format.")
    user_id: str = Field("default-user", description="The ID of the user.")
    created_at: Optional[str] = Field(None, description="The ISO creation timestamp.")

class Budget(BaseModel):
    """Schema for monthly budget category limits in VND."""
    id: Optional[str] = Field(None, description="The Firestore document ID.")
    category: str = Field(description="The category name (e.g., Food & Dining, Shopping).")
    monthly_limit_vnd: float = Field(description="The monthly limit for this category in VND.")
    user_id: str = Field("default-user", description="The ID of the user.")
    month: int = Field(description="The month number (1-12).")
    year: int = Field(description="The year number.")

class MonthSummary(BaseModel):
    """Schema for monthly spending summary."""
    month: int
    year: int
    total_spent_vnd: float
    by_category: Dict[str, float]
    user_id: str

class BudgetComparisonItem(BaseModel):
    category: str
    limit_vnd: float
    spent_vnd: float
    remaining_vnd: float
    status: str  # "OK" or "OVER_BUDGET"

class BudgetComparison(BaseModel):
    """Comparison result of budget vs actual spending."""
    month: int
    year: int
    comparisons: List[BudgetComparisonItem]
    total_budget_vnd: float
    total_spent_vnd: float
    over_budget: bool

class FinancialTip(BaseModel):
    category: str
    message: str
    potential_savings_vnd: float

class FinancialAlert(BaseModel):
    category: str
    severity: str  # "INFO", "WARNING", "CRITICAL"
    message: str

class HealthReport(BaseModel):
    """Overall financial health assessment."""
    summary: str
    saving_rate: float
    recommendations: List[str]
