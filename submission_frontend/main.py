import json
import logging
import os
import re
from typing import Dict, Any, Optional
import datetime

import vertexai
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

# Try importing ADK runner for local queries
try:
    from app.agent import root_agent
    from google.adk.runners import InMemoryRunner
    from google.adk.sessions import InMemorySessionService
    from google.adk.events.event import Event
    from google.adk.agents.context import Context
    local_runner_available = True
except ImportError:
    local_runner_available = False

# Import local firestore & tools
try:
    from app.services.firestore_service import FirestoreService
    from app.tools.expense_tools import store_expense, categorize_expense
    from app.tools.budget_tools import compare_budget, set_budget, get_monthly_summary
    from app.tools.advisor_tools import get_saving_tips, generate_budget_alerts, analyze_financial_health
    services_available = True
except ImportError:
    services_available = False

# Load environment variables
load_dotenv()

app = FastAPI(title="Personal Finance Concierge Dashboard")
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Config
PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("PROJECT_ID")
AGENT_RUNTIME_ID = os.environ.get("AGENT_RUNTIME_ID")

# Dynamically parse location from AGENT_RUNTIME_ID path if present
LOCATION = "us-east1"
if AGENT_RUNTIME_ID:
    match = re.search(r"locations/([^/]+)/", AGENT_RUNTIME_ID)
    if match:
        LOCATION = match.group(1)

# Override env var to make sure SDK uses the regional endpoint
os.environ["GOOGLE_CLOUD_LOCATION"] = LOCATION

if PROJECT_ID and LOCATION:
    try:
        api_endpoint = f"{LOCATION}-aiplatform.googleapis.com"
        vertexai.init(project=PROJECT_ID, location=LOCATION, api_endpoint=api_endpoint)
        logger.info(f"Initialized Vertex AI with project={PROJECT_ID}, location={LOCATION}, api_endpoint={api_endpoint}")
    except Exception as e:
        logger.warning(f"Failed to initialize Vertex AI client: {e}")

# Setup local runner if needed
local_runner = None
if local_runner_available:
    try:
        local_runner = InMemoryRunner(agent=root_agent, app_name="app")
        logger.info("Local ADK Runner initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize Local ADK Runner: {e}")

# Pydantic models for request bodies
class ExpenseRequest(BaseModel):
    description: str
    amount_vnd: float
    category: str
    date: str

class BudgetRequest(BaseModel):
    category: str
    monthly_limit_vnd: float
    month: int
    year: int

class ChatRequest(BaseModel):
    message: str
    session_id: str = "default-session"
    user_id: str = "default-user"

class RecurringExpenseRequest(BaseModel):
    description: str
    amount: float
    category: str
    day_of_month: int
    active: Optional[bool] = True

class ToggleRecurringRequest(BaseModel):
    active: bool

AUTO_ADDED_COUNT = 0

async def check_recurring_expenses():
    global AUTO_ADDED_COUNT
    if not services_available:
        logger.warning("Services unavailable, skipping recurring expense check.")
        return
    try:
        import uuid
        today = datetime.date.today()
        day_of_month = today.day
        month_str = f"{today.year}-{today.month:02d}"
        
        recurring = FirestoreService.get_collection("recurring_expenses")
        expenses = FirestoreService.get_collection("expenses")
        
        # Filter expenses for current month
        month_expenses = [e for e in expenses if e.get("date", "").startswith(month_str)]
        
        added_count = 0
        for rec in recurring:
            if not rec.get("active", True):
                continue
            
            try:
                rec_day = int(rec.get("day_of_month", 0))
            except (ValueError, TypeError):
                continue
                
            if rec_day == day_of_month:
                # Check if already added this month
                already_exists = False
                rec_id = rec.get("id")
                rec_desc = rec.get("description")
                rec_amount = float(rec.get("amount", 0.0))
                rec_cat = rec.get("category")
                
                for exp in month_expenses:
                    if exp.get("recurring_id") == rec_id:
                        already_exists = True
                        break
                    if (exp.get("description") == rec_desc and 
                        float(exp.get("amount_vnd", 0.0)) == rec_amount and 
                        exp.get("category") == rec_cat):
                        already_exists = True
                        break
                
                if not already_exists:
                    doc_id = str(uuid.uuid4())
                    expense_data = {
                        "id": doc_id,
                        "description": rec_desc,
                        "amount_vnd": rec_amount,
                        "category": rec_cat,
                        "date": today.strftime("%Y-%m-%d"),
                        "user_id": "default-user",
                        "created_at": datetime.datetime.utcnow().isoformat(),
                        "recurring_id": rec_id
                    }
                    FirestoreService.create_document("expenses", expense_data, doc_id)
                    added_count += 1
        
        AUTO_ADDED_COUNT = added_count
        logger.info(f"Startup check: auto-added {added_count} recurring expenses.")
    except Exception as e:
        logger.exception("Failed to check recurring expenses on startup")

@app.on_event("startup")
async def startup_event():
    import asyncio
    asyncio.create_task(check_recurring_expenses())

@app.get("/", response_class=HTMLResponse)
async def get_dashboard():
    for filename in ["submission_frontend/index.html", "index.html"]:
        try:
            with open(filename) as f:
                return f.read()
        except FileNotFoundError:
            continue
    raise HTTPException(status_code=404, detail="index.html not found")

@app.get("/api/expenses")
async def get_expenses(month: Optional[int] = None, year: Optional[int] = None):
    """Retrieve expenses from Firestore."""
    if not services_available:
        return []
    try:
        expenses = FirestoreService.get_collection("expenses")
        if month and year:
            target_prefix = f"{year}-{month:02d}"
            expenses = [e for e in expenses if e.get("date", "").startswith(target_prefix)]
        # Sort descending
        expenses.sort(key=lambda x: x.get("date", ""), reverse=True)
        return expenses
    except Exception as e:
        logger.exception("Failed to get expenses")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/expenses")
async def add_expense(req: ExpenseRequest):
    """Add a new expense log."""
    if not services_available:
        raise HTTPException(status_code=503, detail="Services unavailable")
    try:
        result = store_expense(
            description=req.description,
            amount_vnd=req.amount_vnd,
            category=req.category,
            date=req.date
        )
        return result
    except Exception as e:
        logger.exception("Failed to store expense")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/expenses/{expense_id}")
async def remove_expense(expense_id: str):
    """Delete an expense log."""
    if not services_available:
        raise HTTPException(status_code=503, detail="Services unavailable")
    try:
        success = FirestoreService.delete_document("expenses", expense_id)
        return {"status": "success" if success else "failed"}
    except Exception as e:
        logger.exception("Failed to delete expense")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/budgets")
async def get_budgets(month: Optional[int] = None, year: Optional[int] = None):
    """Retrieve budget limits."""
    if not services_available:
        return []
    try:
        if not month or not year:
            today = datetime.date.today()
            month = month or today.month
            year = year or today.year

        budgets = FirestoreService.get_collection("budgets")
        matched_budgets = [b for b in budgets if b.get("month") == month and b.get("year") == year]
        
        summary_resp = get_monthly_summary(month, year)
        actuals = summary_resp.get("by_category", {}) if summary_resp.get("status") != "error" else {}
        
        results = []
        for b in matched_budgets:
            category = b.get("category")
            limit_vnd = float(b.get("monthly_limit_vnd", 0.0))
            spent_vnd = float(actuals.get(category, 0.0))
            percent = (spent_vnd / limit_vnd * 100) if limit_vnd > 0 else 0.0
            results.append({
                "id": b.get("id"),
                "category": category,
                "limit_vnd": limit_vnd,
                "spent_vnd": spent_vnd,
                "percent": percent,
                "month": month,
                "year": year
            })
        return results
    except Exception as e:
        logger.exception("Failed to get budgets")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/budgets")
async def create_budget(req: BudgetRequest):
    """Set budget limit."""
    if not services_available:
        raise HTTPException(status_code=503, detail="Services unavailable")
    try:
        result = set_budget(
            category=req.category,
            monthly_limit_vnd=req.monthly_limit_vnd,
            month=req.month,
            year=req.year
        )
        return result
    except Exception as e:
        logger.exception("Failed to set budget")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/summary")
async def get_summary(month: int, year: int):
    """Retrieve spending summary and budget comparison."""
    if not services_available:
        raise HTTPException(status_code=503, detail="Services unavailable")
    try:
        # Perform comparison
        comparison = compare_budget(month, year)
        # Check alerts
        alerts_data = generate_budget_alerts(month, year)
        alerts_list = alerts_data.get("alerts", [])
        
        # Check if any category exceeds 80% of limit and include in alerts if not present
        for comp in comparison.get("comparisons", []):
            cat = comp.get("category")
            spent = comp.get("spent_vnd", 0.0)
            limit = comp.get("limit_vnd", 0.0)
            if limit > 0:
                percent = (spent / limit) * 100
                if percent > 80:
                    exists = any(a.get("category") == cat and a.get("severity") in ("WARNING", "CRITICAL") for a in alerts_list)
                    if not exists:
                        alerts_list.append({
                            "category": cat,
                            "severity": "WARNING",
                            "message": f"Critical warning: '{cat}' is at {percent:.1f}% of its budget limit."
                        })

        # Check saving tips
        tips_data = get_saving_tips(month, year)
        # Check financial health
        health_data = analyze_financial_health(month, year)
        
        return {
            "comparison": comparison,
            "alerts": alerts_list,
            "tips": tips_data.get("tips", []),
            "health": health_data
        }
    except Exception as e:
        logger.exception("Failed to compute summary")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/recurring")
async def get_recurring_expenses():
    """Retrieve recurring expenses."""
    if not services_available:
        return []
    try:
        recurring = FirestoreService.get_collection("recurring_expenses")
        recurring.sort(key=lambda x: x.get("description", ""))
        return recurring
    except Exception as e:
        logger.exception("Failed to get recurring expenses")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/recurring")
async def create_recurring_expense(req: RecurringExpenseRequest):
    """Create recurring expense."""
    if not services_available:
        raise HTTPException(status_code=503, detail="Services unavailable")
    try:
        import uuid
        doc_id = str(uuid.uuid4())
        data = {
            "id": doc_id,
            "description": req.description,
            "amount": float(req.amount),
            "category": req.category,
            "day_of_month": int(req.day_of_month),
            "active": req.active if req.active is not None else True,
            "user_id": "default-user",
            "created_at": datetime.datetime.utcnow().isoformat()
        }
        saved_id = FirestoreService.create_document("recurring_expenses", data, doc_id)
        return {"status": "success", "id": saved_id, "data": data}
    except Exception as e:
        logger.exception("Failed to create recurring expense")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/recurring/{id}")
async def delete_recurring_expense(id: str):
    """Delete a recurring expense."""
    if not services_available:
        raise HTTPException(status_code=503, detail="Services unavailable")
    try:
        success = FirestoreService.delete_document("recurring_expenses", id)
        return {"status": "success" if success else "failed"}
    except Exception as e:
        logger.exception("Failed to delete recurring expense")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/recurring/{id}/toggle")
async def toggle_recurring_expense(id: str, req: ToggleRecurringRequest):
    """Toggle active state of a recurring expense."""
    if not services_available:
        raise HTTPException(status_code=503, detail="Services unavailable")
    try:
        doc = FirestoreService.get_document("recurring_expenses", id)
        if not doc:
            raise HTTPException(status_code=404, detail="Recurring expense not found")
        doc["active"] = req.active
        FirestoreService.create_document("recurring_expenses", doc, id)
        return {"status": "success", "data": doc}
    except Exception as e:
        logger.exception("Failed to toggle recurring expense")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/recurring/triggered-today")
async def get_recurring_triggered_today():
    return {"count": AUTO_ADDED_COUNT}

@app.post("/api/chat")
async def chat_with_agent(req: ChatRequest):
    """Send queries to the Concierge Agent (streams response)."""

    # 1. If AGENT_RUNTIME_ID is configured, query Vertex Agent Engine
    if AGENT_RUNTIME_ID:
        async def generate_remote():
            try:
                from vertexai import agent_engines as ae

                engine = ae.get(AGENT_RUNTIME_ID)
                logger.info(f"Querying Agent Engine: {AGENT_RUNTIME_ID} | msg={req.message[:50]!r}")

                # Use the native async_stream_query method.
                # If a session has expired or doesn't exist, handle 'Session not found' gracefully.
                try_session_id = req.session_id
                stream = engine.async_stream_query(
                    message=req.message,
                    user_id=req.user_id,
                    session_id=try_session_id,
                )
                iterator = stream.__aiter__()
                try:
                    first_event = await iterator.__anext__()
                except StopAsyncIteration:
                    first_event = None

                # Check if session is missing / invalid
                if first_event and isinstance(first_event, dict) and (first_event.get("code") == 498 or "Session not found" in first_event.get("message", "")):
                    logger.warning(f"Session {try_session_id} not found. Retrying query without session_id.")
                    stream = engine.async_stream_query(
                        message=req.message,
                        user_id=req.user_id,
                    )
                    iterator = stream.__aiter__()
                    try:
                        first_event = await iterator.__anext__()
                    except StopAsyncIteration:
                        first_event = None

                def process_event(ev):
                    if isinstance(ev, dict):
                        content = ev.get("content", {})
                        if isinstance(content, dict):
                            parts_text = []
                            for part in content.get("parts", []):
                                if isinstance(part, dict) and "text" in part:
                                    parts_text.append(part["text"])
                            if parts_text:
                                return "".join(parts_text)
                        elif isinstance(content, str) and content:
                            return content
                    elif hasattr(ev, "text") and ev.text:
                        return ev.text
                    elif isinstance(ev, str) and ev:
                        return ev
                    return ""

                if first_event is not None:
                    chunk = process_event(first_event)
                    if chunk:
                        yield chunk

                try:
                    while True:
                        event = await iterator.__anext__()
                        chunk = process_event(event)
                        if chunk:
                            yield chunk
                except StopAsyncIteration:
                    pass

            except Exception as stream_err:
                logger.exception(f"Error streaming from Agent Engine: {stream_err}")
                yield f"\n[Error: {stream_err}]"

        return StreamingResponse(generate_remote(), media_type="text/event-stream")

    # 2. Local Fallback runner
    if local_runner:
        async def generate_local():
            try:
                async for event in local_runner.run_async(
                    user_id=req.user_id,
                    session_id=req.session_id,
                    input=req.message
                ):
                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            if part.text:
                                yield part.text
            except Exception as e:
                yield f"\n[Local execution error: {e}]"

        return StreamingResponse(generate_local(), media_type="text/event-stream")

    raise HTTPException(status_code=500, detail="No agent runtime configured and local runner unavailable")

@app.post("/api/pubsub/expense")
async def receive_pubsub_expense(request: Request):
    """Webhook for Pub/Sub Push Ingestion.

    Decodes push payload and automatically logs expense.
    Accepts field names: amount_vnd, amount, price, cost.
    """
    try:
        body = await request.json()
        message = body.get("message", {})
        message_id = message.get("messageId", "unknown")

        # Decode base64 data
        import base64
        data_base64 = message.get("data")
        if not data_base64:
            logger.error(f"[msg={message_id}] Missing data field in Pub/Sub message")
            raise HTTPException(status_code=400, detail="Missing data field")

        data_str = base64.b64decode(data_base64).decode("utf-8")
        expense_info = json.loads(data_str)

        # Log full decoded payload for debugging
        logger.info(f"[msg={message_id}] Decoded Pub/Sub payload: {expense_info}")

        description = expense_info.get("description", "Unknown Ingested Expense")

        # Support multiple field name variants for amount
        amount_vnd = (
            expense_info.get("amount_vnd")
            or expense_info.get("amount")
            or expense_info.get("price")
            or expense_info.get("cost")
        )
        if amount_vnd is None:
            logger.error(f"[msg={message_id}] No amount field found in payload keys: {list(expense_info.keys())}")
            raise HTTPException(status_code=400, detail=f"Missing amount field. Received keys: {list(expense_info.keys())}")
        amount_vnd = float(amount_vnd)
        if amount_vnd <= 0:
            logger.warning(f"[msg={message_id}] Received zero or negative amount ({amount_vnd}) for '{description}'. Rejecting.")
            raise HTTPException(status_code=400, detail=f"Invalid amount: {amount_vnd}. Amount must be positive.")

        date = expense_info.get("date", datetime.date.today().strftime("%Y-%m-%d"))

        # 1. Categorize expense automatically
        cat_result = categorize_expense(description, amount_vnd)
        category = cat_result.get("category", "Khác")

        # 2. Store expense in Firestore
        store_result = store_expense(
            description=description,
            amount_vnd=amount_vnd,
            category=category,
            date=date
        )

        logger.info(f"[msg={message_id}] Pub/Sub push successfully processed expense: {description} ({amount_vnd:,.0f} ₫) -> {category}")
        return {"status": "success", "result": store_result}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to process Pub/Sub push message")
        raise HTTPException(status_code=500, detail=str(e))
