from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pydantic import BaseModel
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders, suppliers, restocking_orders
from datetime import date, timedelta

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    warehouse: Optional[str] = None
    category: Optional[str] = None
    has_purchase_order: Optional[bool] = False

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    notes: Optional[str] = None

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get backlog items with purchase order status, optionally filtered.

    Backlog SKUs do not exist in the inventory data, so the client cannot
    derive warehouse/category by joining on SKU; each backlog item carries them.
    """
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in apply_filters(backlog_items, warehouse, category):
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        has_po = any(po["backlog_item_id"] == item["id"] for po in purchase_orders)
        item_dict["has_purchase_order"] = has_po
        result.append(item_dict)
    return result

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

def quarter_of(order_date: str) -> Optional[str]:
    """Map an ISO order_date (YYYY-MM-DD...) to a quarter key such as 'Q1-2025'.

    Derived from QUARTER_MAP so quarter boundaries are defined in one place
    (the previous substring checks duplicated them and could match any
    'YYYY-MM' fragment anywhere in the string).
    """
    month = (order_date or '')[:7]
    for quarter, months in QUARTER_MAP.items():
        if month in months:
            return quarter
    return None

@app.get("/api/reports/quarterly")
def get_quarterly_reports(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get quarterly performance reports, honoring the global filter bar"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    quarters = {}
    for order in filtered_orders:
        quarter = quarter_of(order.get('order_date', ''))
        if quarter is None:
            continue

        data = quarters.setdefault(quarter, {
            'quarter': quarter,
            'total_orders': 0,
            'total_revenue': 0,
            'delivered_orders': 0,
            'avg_order_value': 0,
            'fulfillment_rate': 0
        })
        data['total_orders'] += 1
        data['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            data['delivered_orders'] += 1

    result = []
    for data in quarters.values():
        # total_orders >= 1 here: a quarter only exists once an order was counted
        data['total_revenue'] = round(data['total_revenue'], 2)
        data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
        data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get month-over-month trends, honoring the global filter bar"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    months = {}
    for order in filtered_orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        key = order_date[:7]  # YYYY-MM
        data = months.setdefault(key, {
            'month': key,
            'order_count': 0,
            'revenue': 0,
            'delivered_count': 0
        })
        data['order_count'] += 1
        data['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            data['delivered_count'] += 1

    result = list(months.values())
    for data in result:
        data['revenue'] = round(data['revenue'], 2)
    result.sort(key=lambda x: x['month'])
    return result



# ---------------------------------------------------------------------------
# Tasks (profile menu)
# ---------------------------------------------------------------------------

class Task(BaseModel):
    id: str
    title: str
    priority: str
    dueDate: str  # camelCase on purpose: matches the shape the client already uses for its mock tasks
    status: str

class CreateTaskRequest(BaseModel):
    title: str
    priority: str = "medium"
    dueDate: str

# In-memory store; newest first, like the client's unshift on create
tasks: List[dict] = []
_task_counter = 0

@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    """Get tasks created through the API"""
    return tasks

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    """Create a task"""
    global _task_counter
    title = request.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Task title must not be empty")
    if request.priority.lower() not in ("high", "medium", "low"):
        raise HTTPException(status_code=400, detail="Priority must be high, medium or low")
    _task_counter += 1
    task = {
        # Prefixed string id so it can never collide with the client's numeric mock-task ids
        "id": f"api-{_task_counter}",
        "title": title,
        "priority": request.priority.lower(),
        "dueDate": request.dueDate,
        "status": "pending",
    }
    tasks.insert(0, task)
    return task

@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: str):
    """Toggle a task between pending and completed"""
    for task in tasks:
        if task["id"] == task_id:
            task["status"] = "completed" if task["status"] == "pending" else "pending"
            return task
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: str):
    """Delete a task"""
    for i, task in enumerate(tasks):
        if task["id"] == task_id:
            tasks.pop(i)
            return {"message": f"Task {task_id} deleted"}
    raise HTTPException(status_code=404, detail=f"Task {task_id} not found")


# ---------------------------------------------------------------------------
# Restocking
# ---------------------------------------------------------------------------

class RestockingItem(BaseModel):
    sku: str
    name: str
    category: str
    supplier_name: str
    quantity_on_hand: int
    forecasted_demand: int
    shortfall: int
    unit_cost: float
    lead_time_days: int
    trend: str
    recommended_quantity: int
    line_cost: float

class RestockingRecommendation(BaseModel):
    budget: float
    items: List[RestockingItem]
    total_cost: float
    budget_remaining: float

class RestockingOrderLine(BaseModel):
    sku: str
    quantity: int

class CreateRestockingOrderRequest(BaseModel):
    budget: float
    items: List[RestockingOrderLine]

class RestockingOrder(BaseModel):
    id: str
    order_number: str
    items: List[dict]
    total_cost: float
    budget: float
    lead_time_days: int
    order_date: str
    expected_delivery: str
    status: str

TREND_RANK = {"increasing": 0, "stable": 1, "decreasing": 2}

@app.get("/api/restocking", response_model=RestockingRecommendation)
def get_restocking_recommendations(
    budget: float = 0,
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Recommend items to restock within a budget, based on the demand forecast"""
    # Stock on hand per SKU, optionally restricted to one warehouse.
    # SKUs absent from inventory.json are treated as having no stock.
    stock = {}
    for inv in apply_filters(inventory_items, warehouse):
        stock[inv["sku"]] = stock.get(inv["sku"], 0) + inv["quantity_on_hand"]

    supplier_by_sku = {s["sku"]: s for s in suppliers}
    candidates = []
    for f in demand_forecasts:
        sup = supplier_by_sku.get(f["item_sku"])
        if not sup:
            continue
        if category and category != 'all' and sup["category"].lower() != category.lower():
            continue
        on_hand = stock.get(f["item_sku"], 0)
        shortfall = max(0, f["forecasted_demand"] - on_hand)
        if shortfall == 0:
            continue
        candidates.append((f, sup, on_hand, shortfall))

    # Priority: growing demand first, then biggest shortfall
    candidates.sort(key=lambda c: (TREND_RANK.get(c[0]["trend"], 3), -c[3]))

    remaining = max(budget, 0)
    items = []
    for f, sup, on_hand, shortfall in candidates:
        # Greedy fill: when the remaining budget cannot cover the full shortfall,
        # recommend the partial quantity it can afford (skip if less than 1 unit)
        qty = min(shortfall, int(remaining // sup["unit_cost"]))
        if qty < 1:
            continue
        line_cost = round(qty * sup["unit_cost"], 2)
        remaining -= line_cost
        items.append({
            "sku": f["item_sku"], "name": f["item_name"], "category": sup["category"],
            "supplier_name": sup["supplier_name"], "quantity_on_hand": on_hand,
            "forecasted_demand": f["forecasted_demand"], "shortfall": shortfall,
            "unit_cost": sup["unit_cost"], "lead_time_days": sup["lead_time_days"],
            "trend": f["trend"], "recommended_quantity": qty, "line_cost": line_cost,
        })

    total = round(sum(i["line_cost"] for i in items), 2)
    return {"budget": budget, "items": items, "total_cost": total,
            "budget_remaining": round(max(budget, 0) - total, 2)}

@app.post("/api/restocking-orders", response_model=RestockingOrder, status_code=201)
def create_restocking_order(request: CreateRestockingOrderRequest):
    """Submit a restocking order; delivery lead time is that of the slowest supplier item"""
    if not request.items:
        raise HTTPException(status_code=400, detail="Order must contain at least one item")

    supplier_by_sku = {s["sku"]: s for s in suppliers}
    names = {f["item_sku"]: f["item_name"] for f in demand_forecasts}
    lines = []
    for line in request.items:
        sup = supplier_by_sku.get(line.sku)
        if not sup:
            raise HTTPException(status_code=400, detail=f"Unknown SKU: {line.sku}")
        if line.quantity < 1:
            raise HTTPException(status_code=400, detail=f"Invalid quantity for {line.sku}")
        lines.append({
            "sku": line.sku, "name": names.get(line.sku, line.sku), "quantity": line.quantity,
            "unit_cost": sup["unit_cost"], "supplier_name": sup["supplier_name"],
            "lead_time_days": sup["lead_time_days"],
        })

    total = round(sum(l["quantity"] * l["unit_cost"] for l in lines), 2)
    if total > request.budget:
        raise HTTPException(status_code=400, detail="Order total exceeds budget")

    # Items may come from different suppliers: the order is complete when the slowest one arrives
    lead_time = max(l["lead_time_days"] for l in lines)
    today = date.today()
    number = len(restocking_orders) + 1
    order = {
        "id": f"RST-{number:04d}", "order_number": f"RST-{today.year}-{number:04d}",
        "items": lines, "total_cost": total, "budget": request.budget,
        "lead_time_days": lead_time, "order_date": today.isoformat(),
        "expected_delivery": (today + timedelta(days=lead_time)).isoformat(),
        "status": "Submitted",
    }
    restocking_orders.append(order)
    return order

@app.get("/api/restocking-orders", response_model=List[RestockingOrder])
def get_restocking_orders():
    """Get submitted restocking orders, most recent first"""
    return list(reversed(restocking_orders))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
