# backend/app/api/v1/orders.py + tables.py + kitchen.py
# Phase 3 & 4: Orders, Tables, Kitchen Endpoints

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from typing import Optional, List
from datetime import datetime
from uuid import UUID
import uuid
import logging
import re

from app.security.permissions import (
    get_current_active_user, CurrentUser,
    require_permission, require_waiter, require_kitchen,
    check_order_access, check_waiter_table_access
)
from app.schemas import (
    TableCreate, TableUpdate, TableResponse,
    OrderCreate, OrderResponse, OrderStatusUpdate, AddOrderItemsRequest,
    KitchenOrderView, KitchenItemStatusUpdate,
    OrderItemResponse, SuccessResponse, PaginationParams
)

logger = logging.getLogger(__name__)

# =====================================================
# TABLE ROUTER
# =====================================================

table_router = APIRouter(prefix="/tables", tags=["Tables"])

# In-memory store (replace with real DB in production)
TABLES_DB: dict = {}

def generate_order_number(branch_id: str) -> str:
    """Generate a unique order number"""
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    short_id = str(uuid.uuid4())[:6].upper()
    return f"ORD-{timestamp}-{short_id}"

@table_router.get("/", response_model=List[TableResponse], summary="List Tables")
async def list_tables(
    branch_id: Optional[UUID] = Query(None),
    status: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """
    Get all tables. Waiters see only their assigned tables.
    Admins and managers see all.
    """
    tables = list(TABLES_DB.values())
    
    if branch_id:
        tables = [t for t in tables if str(t["branch_id"]) == str(branch_id)]
    
    if status:
        tables = [t for t in tables if t["status"] == status]
    
    # Waiters only see their assigned tables
    if current_user.is_waiter():
        tables = [t for t in tables
                  if str(t.get("assigned_waiter_id")) == str(current_user.id)]
    
    return [TableResponse(**t) for t in tables]

@table_router.post("/", response_model=TableResponse, status_code=201, summary="Create Table")
async def create_table(
    body: TableCreate,
    current_user: CurrentUser = Depends(require_permission("table.create")),
):
    """Create a new table (Admin/Manager only)"""
    # Check for duplicate table number in branch
    existing = [t for t in TABLES_DB.values()
                if t["table_number"] == body.table_number
                and str(t["branch_id"]) == str(body.branch_id)]
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Table {body.table_number} already exists in this branch"
        )
    
    table_id = uuid.uuid4()
    now = datetime.utcnow()
    
    table = {
        "id": table_id,
        "branch_id": body.branch_id,
        "table_number": body.table_number,
        "capacity": body.capacity,
        "status": "available",
        "assigned_waiter_id": None,
        "current_order_id": None,
        "notes": body.notes,
        "created_at": now,
        "updated_at": now,
    }
    
    TABLES_DB[str(table_id)] = table
    logger.info(f"Table {body.table_number} created by {current_user.username}")
    return TableResponse(**table)

@table_router.get("/{table_id}", response_model=TableResponse, summary="Get Table")
async def get_table(
    table_id: UUID,
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """Get a single table by ID"""
    table = TABLES_DB.get(str(table_id))
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    if not check_waiter_table_access(current_user, table.get("assigned_waiter_id")):
        raise HTTPException(status_code=403, detail="Access denied to this table")
    
    return TableResponse(**table)

@table_router.patch("/{table_id}", response_model=TableResponse, summary="Update Table")
async def update_table(
    table_id: UUID,
    body: TableUpdate,
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """Update table status, capacity, or waiter assignment"""
    table = TABLES_DB.get(str(table_id))
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    update_data = body.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.utcnow()
    table.update(update_data)
    TABLES_DB[str(table_id)] = table
    
    logger.info(f"Table {table['table_number']} updated by {current_user.username}")
    return TableResponse(**table)

@table_router.delete("/{table_id}", response_model=SuccessResponse, summary="Delete Table")
async def delete_table(
    table_id: UUID,
    current_user: CurrentUser = Depends(require_permission("table.delete")),
):
    """Delete a table (Admin only, only if no active orders)"""
    table = TABLES_DB.get(str(table_id))
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    if table["status"] == "occupied":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an occupied table"
        )
    
    del TABLES_DB[str(table_id)]
    return SuccessResponse(message="Table deleted successfully")

# =====================================================
# ORDER ROUTER
# =====================================================

order_router = APIRouter(prefix="/orders", tags=["Orders"])

ORDERS_DB: dict = {}
ORDER_ITEMS_DB: dict = {}

@order_router.post("/", response_model=OrderResponse, status_code=201, summary="Create Order")
async def create_order(
    body: OrderCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("order.create")),
):
    """
    Create a new order for a table.
    Waiter submits items; order instantly goes to Kitchen, Cashier, and Admin via WebSocket.
    """
    # Validate table exists and is available or already occupied by this order
    table = TABLES_DB.get(str(body.table_id))
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    if table["status"] not in ("available", "occupied"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Table is currently '{table['status']}' and cannot accept orders"
        )
    
    # Check waiter owns the table (or admin/manager)
    if not check_waiter_table_access(current_user, table.get("assigned_waiter_id")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this table"
        )
    
    order_id = uuid.uuid4()
    now = datetime.utcnow()
    order_number = generate_order_number(str(body.branch_id))
    
    # Build order items
    order_items = []
    subtotal = 0.0
    
    for item_data in body.items:
        # In production: fetch real menu_item price from DB
        # menu_item = await get_menu_item(db, item_data.menu_item_id)
        unit_price = 180.0  # placeholder
        total_price = unit_price * item_data.quantity
        subtotal += total_price
        
        item_id = uuid.uuid4()
        order_item = {
            "id": item_id,
            "order_id": order_id,
            "menu_item_id": item_data.menu_item_id,
            "quantity": item_data.quantity,
            "unit_price": unit_price,
            "total_price": total_price,
            "remarks": item_data.remarks,
            "special_instructions": item_data.special_instructions,
            "status": "pending",
            "created_at": now,
            "updated_at": now,
            "completed_at": None,
        }
        order_items.append(order_item)
        ORDER_ITEMS_DB[str(item_id)] = order_item
    
    TAX_RATE = 0.13  # 13% VAT
    tax_amount = round(subtotal * TAX_RATE, 2)
    total_amount = round(subtotal + tax_amount, 2)
    
    order = {
        "id": order_id,
        "branch_id": body.branch_id,
        "table_id": body.table_id,
        "waiter_id": uuid.UUID(current_user.id),
        "order_number": order_number,
        "status": "pending",
        "guest_count": body.guest_count,
        "subtotal": subtotal,
        "tax_amount": tax_amount,
        "discount_amount": 0.0,
        "total_amount": total_amount,
        "notes": body.notes,
        "items": order_items,
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
    }
    
    ORDERS_DB[str(order_id)] = order
    
    # Update table status
    TABLES_DB[str(body.table_id)]["status"] = "occupied"
    TABLES_DB[str(body.table_id)]["current_order_id"] = order_id
    
    logger.info(f"Order {order_number} created by {current_user.username} for table {table['table_number']}")
    
    # In production: broadcast via WebSocket to kitchen, cashier, admin
    # await websocket_manager.broadcast_to_roles(
    #     event="new_order",
    #     data=order,
    #     roles=["kitchen", "cashier", "super_admin", "manager"]
    # )
    
    return _build_order_response(order)

@order_router.get("/", response_model=List[OrderResponse], summary="List Orders")
async def list_orders(
    branch_id: Optional[UUID] = Query(None),
    status: Optional[str] = Query(None),
    table_id: Optional[UUID] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """
    List orders with filtering. Waiters see only their own orders.
    """
    orders = list(ORDERS_DB.values())
    
    if branch_id:
        orders = [o for o in orders if str(o["branch_id"]) == str(branch_id)]
    if status:
        orders = [o for o in orders if o["status"] == status]
    if table_id:
        orders = [o for o in orders if str(o["table_id"]) == str(table_id)]
    
    # Waiters only see their own orders
    if current_user.is_waiter():
        orders = [o for o in orders if str(o.get("waiter_id")) == str(current_user.id)]
    
    # Pagination
    start = (page - 1) * size
    orders = orders[start:start + size]
    
    return [_build_order_response(o) for o in orders]

@order_router.get("/{order_id}", response_model=OrderResponse, summary="Get Order")
async def get_order(
    order_id: UUID,
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """Get a single order by ID"""
    order = ORDERS_DB.get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    if not check_order_access(
        current_user,
        order.get("waiter_id"),
        str(order.get("branch_id"))
    ):
        raise HTTPException(status_code=403, detail="Access denied to this order")
    
    return _build_order_response(order)

@order_router.patch("/{order_id}/status", response_model=OrderResponse, summary="Update Order Status")
async def update_order_status(
    order_id: UUID,
    body: OrderStatusUpdate,
    current_user: CurrentUser = Depends(get_current_active_user),
):
    """
    Update order status. Different roles have different permissions:
    - Kitchen: pending → preparing → ready
    - Waiter: ready → served
    - Cashier: served → paid
    - Admin/Manager: any transition
    """
    order = ORDERS_DB.get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    current_status = order["status"]
    new_status = body.status.value
    
    # Validate status transitions per role
    allowed_transitions = _get_allowed_transitions(current_user.role)
    if new_status not in allowed_transitions.get(current_status, []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition from '{current_status}' to '{new_status}' as {current_user.role}"
        )
    
    now = datetime.utcnow()
    order["status"] = new_status
    order["updated_at"] = now
    
    if new_status in ("paid", "cancelled", "served"):
        order["completed_at"] = now
    
    ORDERS_DB[str(order_id)] = order
    
    # Free up table when order is paid or cancelled
    if new_status in ("paid", "cancelled"):
        table = TABLES_DB.get(str(order["table_id"]))
        if table:
            table["status"] = "cleaning" if new_status == "paid" else "available"
            table["current_order_id"] = None
            TABLES_DB[str(order["table_id"])] = table
    
    logger.info(f"Order {order['order_number']} status → {new_status} by {current_user.username}")
    
    # In production: broadcast via WebSocket
    # await websocket_manager.broadcast_order_update(order)
    
    return _build_order_response(order)

@order_router.post("/{order_id}/items", response_model=OrderResponse, summary="Add Items to Order")
async def add_items_to_order(
    order_id: UUID,
    body: AddOrderItemsRequest,
    current_user: CurrentUser = Depends(require_permission("order.edit")),
):
    """Add more items to an existing order (Waiter)"""
    order = ORDERS_DB.get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    if order["status"] in ("paid", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add items to a completed order"
        )
    
    now = datetime.utcnow()
    for item_data in body.items:
        unit_price = 180.0  # placeholder
        total_price = unit_price * item_data.quantity
        
        item_id = uuid.uuid4()
        order_item = {
            "id": item_id,
            "order_id": order_id,
            "menu_item_id": item_data.menu_item_id,
            "quantity": item_data.quantity,
            "unit_price": unit_price,
            "total_price": total_price,
            "remarks": item_data.remarks,
            "special_instructions": item_data.special_instructions,
            "status": "pending",
            "created_at": now,
            "updated_at": now,
            "completed_at": None,
        }
        order["items"].append(order_item)
        ORDER_ITEMS_DB[str(item_id)] = order_item
    
    # Recalculate totals
    subtotal = sum(i["total_price"] for i in order["items"])
    tax_amount = round(subtotal * 0.13, 2)
    order["subtotal"] = subtotal
    order["tax_amount"] = tax_amount
    order["total_amount"] = round(subtotal + tax_amount, 2)
    order["updated_at"] = now
    
    ORDERS_DB[str(order_id)] = order
    return _build_order_response(order)

# =====================================================
# KITCHEN ROUTER
# =====================================================

kitchen_router = APIRouter(prefix="/kitchen", tags=["Kitchen"])

@kitchen_router.get("/orders", response_model=List[KitchenOrderView], summary="Kitchen Order Dashboard")
async def get_kitchen_orders(
    branch_id: Optional[UUID] = Query(None),
    current_user: CurrentUser = Depends(require_permission("kitchen.view")),
):
    """
    Kitchen dashboard: pending, confirmed, and preparing orders.
    Shows table number, items, quantities, remarks, and status.
    """
    active_statuses = ("pending", "confirmed", "preparing", "ready")
    orders = [
        o for o in ORDERS_DB.values()
        if o["status"] in active_statuses
    ]
    
    if branch_id:
        orders = [o for o in orders if str(o["branch_id"]) == str(branch_id)]
    
    # Sort: oldest first (FIFO kitchen queue)
    orders.sort(key=lambda o: o["created_at"])
    
    result = []
    for order in orders:
        # Get table number
        table = TABLES_DB.get(str(order["table_id"]))
        table_number = table["table_number"] if table else 0
        
        result.append(KitchenOrderView(
            order_id=order["id"],
            order_number=order["order_number"],
            table_number=table_number,
            status=order["status"],
            guest_count=order.get("guest_count"),
            notes=order.get("notes"),
            items=[OrderItemResponse(**i) for i in order.get("items", [])],
            created_at=order["created_at"],
            updated_at=order["updated_at"],
        ))
    
    return result

@kitchen_router.patch(
    "/orders/{order_id}/status",
    response_model=SuccessResponse,
    summary="Update Order Status (Kitchen)"
)
async def kitchen_update_order_status(
    order_id: UUID,
    body: KitchenItemStatusUpdate,
    current_user: CurrentUser = Depends(require_permission("kitchen.update_status")),
):
    """
    Kitchen updates overall order status.
    Allowed: pending → preparing → ready
    Notifies waiter, cashier, and admin instantly via WebSocket.
    """
    order = ORDERS_DB.get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    valid_kitchen_statuses = ("pending", "confirmed", "preparing", "ready")
    if body.status.value not in valid_kitchen_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Kitchen can only set status to: {valid_kitchen_statuses}"
        )
    
    order["status"] = body.status.value
    order["updated_at"] = datetime.utcnow()
    ORDERS_DB[str(order_id)] = order
    
    logger.info(f"Kitchen updated order {order['order_number']} to '{body.status.value}'")
    
    # In production: broadcast to waiter, cashier, admin
    # await websocket_manager.broadcast_order_update(order)
    
    return SuccessResponse(
        message=f"Order status updated to '{body.status.value}'",
        data={"order_id": str(order_id), "status": body.status.value}
    )

@kitchen_router.patch(
    "/orders/{order_id}/items/{item_id}/status",
    response_model=SuccessResponse,
    summary="Update Individual Item Status"
)
async def kitchen_update_item_status(
    order_id: UUID,
    item_id: UUID,
    body: KitchenItemStatusUpdate,
    current_user: CurrentUser = Depends(require_permission("kitchen.update_status")),
):
    """
    Kitchen updates the status of a single order item.
    Useful when different items are ready at different times.
    """
    order = ORDERS_DB.get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    item_found = False
    for item in order["items"]:
        if str(item["id"]) == str(item_id):
            item["status"] = body.status.value
            item["updated_at"] = datetime.utcnow()
            if body.status.value in ("ready", "served"):
                item["completed_at"] = datetime.utcnow()
            item_found = True
            break
    
    if not item_found:
        raise HTTPException(status_code=404, detail="Order item not found")
    
    # Auto-update order status if all items are ready
    all_ready = all(i["status"] in ("ready", "served") for i in order["items"])
    if all_ready:
        order["status"] = "ready"
    
    order["updated_at"] = datetime.utcnow()
    ORDERS_DB[str(order_id)] = order
    
    return SuccessResponse(
        message=f"Item status updated to '{body.status.value}'",
        data={"order_id": str(order_id), "item_id": str(item_id), "status": body.status.value}
    )

# =====================================================
# HELPER FUNCTIONS
# =====================================================

def _build_order_response(order: dict) -> OrderResponse:
    """Build OrderResponse from internal order dict"""
    items = [OrderItemResponse(**i) for i in order.get("items", [])]
    return OrderResponse(
        id=order["id"],
        branch_id=order["branch_id"],
        table_id=order["table_id"],
        table=None,
        waiter_id=order.get("waiter_id"),
        waiter=None,
        order_number=order["order_number"],
        status=order["status"],
        guest_count=order.get("guest_count"),
        subtotal=float(order["subtotal"]),
        tax_amount=float(order["tax_amount"]),
        discount_amount=float(order.get("discount_amount", 0)),
        total_amount=float(order["total_amount"]),
        notes=order.get("notes"),
        items=items,
        created_at=order["created_at"],
        updated_at=order["updated_at"],
    )

def _get_allowed_transitions(role: str) -> dict:
    """Get allowed order status transitions per role"""
    all_transitions = {
        "pending": ["confirmed", "preparing", "cancelled"],
        "confirmed": ["preparing", "cancelled"],
        "preparing": ["ready", "cancelled"],
        "ready": ["served", "cancelled"],
        "served": ["paid"],
        "paid": [],
        "cancelled": [],
    }
    
    kitchen_transitions = {
        "pending": ["confirmed", "preparing"],
        "confirmed": ["preparing"],
        "preparing": ["ready"],
        "ready": [],
        "served": [],
        "paid": [],
        "cancelled": [],
    }
    
    waiter_transitions = {
        "pending": [],
        "confirmed": [],
        "preparing": [],
        "ready": ["served"],
        "served": [],
        "paid": [],
        "cancelled": [],
    }
    
    cashier_transitions = {
        "pending": [],
        "confirmed": [],
        "preparing": [],
        "ready": [],
        "served": ["paid"],
        "paid": [],
        "cancelled": [],
    }
    
    transitions_map = {
        "super_admin": all_transitions,
        "manager": all_transitions,
        "kitchen": kitchen_transitions,
        "waiter": waiter_transitions,
        "cashier": cashier_transitions,
    }
    
    return transitions_map.get(role, {})
