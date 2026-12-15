# backend/app/api/v1/inventory.py
# Phase 6: Inventory Management, Recipe System, Low-Stock Alerts

from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Optional, List
from datetime import datetime
from uuid import UUID
import uuid
import logging

from app.security.permissions import (
    get_current_active_user, CurrentUser,
    require_permission
)
from app.schemas import (
    IngredientCreate, IngredientUpdate, IngredientResponse,
    InventoryTransactionCreate, InventoryTransactionResponse,
    RecipeCreate, RecipeResponse,
    SuccessResponse
)

logger = logging.getLogger(__name__)

inventory_router = APIRouter(prefix="/inventory", tags=["Inventory"])

# In-memory stores (replace with DB in production)
INGREDIENTS_DB: dict = {}
INVENTORY_DB: dict = {}   # key = ingredient_id
INVENTORY_TRANSACTIONS_DB: dict = {}
RECIPES_DB: dict = {}     # key = menu_item_id → list of recipe items

# =====================================================
# INGREDIENTS
# =====================================================

@inventory_router.get(
    "/ingredients",
    response_model=List[IngredientResponse],
    summary="List Ingredients"
)
async def list_ingredients(
    branch_id: Optional[UUID] = Query(None),
    low_stock_only: bool = Query(False, description="Show only low stock items"),
    current_user: CurrentUser = Depends(require_permission("inventory.view")),
):
    """
    List all ingredients with current stock levels.
    Optionally filter for low-stock items only to generate alerts.
    """
    ingredients = list(INGREDIENTS_DB.values())
    
    if branch_id:
        ingredients = [i for i in ingredients if str(i["branch_id"]) == str(branch_id)]
    
    result = []
    for ing in ingredients:
        inv = INVENTORY_DB.get(str(ing["id"]), {})
        current_qty = float(inv.get("current_quantity", 0))
        min_qty = float(ing.get("minimum_quantity") or 0)
        is_low = current_qty <= min_qty
        
        if low_stock_only and not is_low:
            continue
        
        result.append(IngredientResponse(
            id=ing["id"],
            branch_id=ing["branch_id"],
            name=ing["name"],
            description=ing.get("description"),
            unit=ing["unit"],
            minimum_quantity=ing.get("minimum_quantity"),
            reorder_quantity=ing.get("reorder_quantity"),
            current_quantity=current_qty,
            is_low_stock=is_low,
        ))
    
    return result

@inventory_router.post(
    "/ingredients",
    response_model=IngredientResponse,
    status_code=201,
    summary="Create Ingredient"
)
async def create_ingredient(
    body: IngredientCreate,
    current_user: CurrentUser = Depends(require_permission("inventory.edit")),
):
    """Create a new ingredient and initialize its inventory record"""
    # Check for duplicates
    existing = [i for i in INGREDIENTS_DB.values()
                if i["name"].lower() == body.name.lower()
                and str(i["branch_id"]) == str(body.branch_id)]
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ingredient '{body.name}' already exists in this branch"
        )
    
    ingredient_id = uuid.uuid4()
    now = datetime.utcnow()
    
    ingredient = {
        "id": ingredient_id,
        "branch_id": body.branch_id,
        "name": body.name,
        "description": body.description,
        "unit": body.unit.value,
        "minimum_quantity": body.minimum_quantity,
        "reorder_quantity": body.reorder_quantity,
        "created_at": now,
        "updated_at": now,
    }
    INGREDIENTS_DB[str(ingredient_id)] = ingredient
    
    # Initialize inventory record at zero
    INVENTORY_DB[str(ingredient_id)] = {
        "ingredient_id": ingredient_id,
        "branch_id": body.branch_id,
        "current_quantity": 0.0,
        "last_updated": now,
        "last_updated_by": current_user.id,
    }
    
    logger.info(f"Ingredient '{body.name}' created by {current_user.username}")
    
    return IngredientResponse(
        id=ingredient_id,
        branch_id=body.branch_id,
        name=body.name,
        description=body.description,
        unit=body.unit.value,
        minimum_quantity=body.minimum_quantity,
        reorder_quantity=body.reorder_quantity,
        current_quantity=0.0,
        is_low_stock=True,  # starts at zero = low stock
    )

@inventory_router.patch(
    "/ingredients/{ingredient_id}",
    response_model=IngredientResponse,
    summary="Update Ingredient"
)
async def update_ingredient(
    ingredient_id: UUID,
    body: IngredientUpdate,
    current_user: CurrentUser = Depends(require_permission("inventory.edit")),
):
    """Update ingredient details"""
    ingredient = INGREDIENTS_DB.get(str(ingredient_id))
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    
    updates = body.model_dump(exclude_unset=True)
    if "unit" in updates:
        updates["unit"] = updates["unit"].value
    updates["updated_at"] = datetime.utcnow()
    ingredient.update(updates)
    INGREDIENTS_DB[str(ingredient_id)] = ingredient
    
    inv = INVENTORY_DB.get(str(ingredient_id), {})
    current_qty = float(inv.get("current_quantity", 0))
    min_qty = float(ingredient.get("minimum_quantity") or 0)
    
    return IngredientResponse(
        id=ingredient["id"],
        branch_id=ingredient["branch_id"],
        name=ingredient["name"],
        description=ingredient.get("description"),
        unit=ingredient["unit"],
        minimum_quantity=ingredient.get("minimum_quantity"),
        reorder_quantity=ingredient.get("reorder_quantity"),
        current_quantity=current_qty,
        is_low_stock=current_qty <= min_qty,
    )

# =====================================================
# INVENTORY TRANSACTIONS (Stock In / Stock Out)
# =====================================================

@inventory_router.post(
    "/transactions",
    response_model=InventoryTransactionResponse,
    status_code=201,
    summary="Add Inventory Transaction"
)
async def add_inventory_transaction(
    body: InventoryTransactionCreate,
    current_user: CurrentUser = Depends(require_permission("inventory.create_transaction")),
):
    """
    Record a stock-in, stock-out, or adjustment transaction.
    
    - **add**: Increase stock (e.g. restocking Chicken by 20kg)
    - **remove**: Decrease stock (e.g. wastage)
    - **adjustment**: Manual correction
    
    Automatically checks if stock falls below minimum and generates alert.
    """
    ingredient = INGREDIENTS_DB.get(str(body.ingredient_id))
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    
    inv = INVENTORY_DB.get(str(body.ingredient_id))
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory record not found for this ingredient")
    
    current_qty = float(inv["current_quantity"])
    qty = float(body.quantity)
    
    if body.transaction_type in ("remove", "consume"):
        if qty > current_qty:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock. Available: {current_qty} {ingredient['unit']}, Requested: {qty} {ingredient['unit']}"
            )
        new_qty = current_qty - qty
    elif body.transaction_type == "add":
        new_qty = current_qty + qty
    elif body.transaction_type == "adjustment":
        new_qty = qty  # Set to exact value
    else:
        raise HTTPException(status_code=400, detail="Invalid transaction type")
    
    new_qty = round(new_qty, 3)
    
    # Update inventory
    now = datetime.utcnow()
    inv["current_quantity"] = new_qty
    inv["last_updated"] = now
    inv["last_updated_by"] = current_user.id
    INVENTORY_DB[str(body.ingredient_id)] = inv
    
    # Create transaction record
    tx_id = uuid.uuid4()
    transaction = {
        "id": tx_id,
        "branch_id": body.branch_id,
        "ingredient_id": body.ingredient_id,
        "transaction_type": body.transaction_type,
        "quantity": qty,
        "notes": body.notes,
        "created_by": current_user.id,
        "created_at": now,
    }
    INVENTORY_TRANSACTIONS_DB[str(tx_id)] = transaction
    
    logger.info(
        f"Inventory: {body.transaction_type} {qty} {ingredient['unit']} of "
        f"'{ingredient['name']}' by {current_user.username}. "
        f"New balance: {new_qty}"
    )
    
    # Low stock alert
    min_qty = float(ingredient.get("minimum_quantity") or 0)
    if new_qty <= min_qty:
        alert_msg = (
            f"⚠️ LOW STOCK ALERT: '{ingredient['name']}' is at "
            f"{new_qty} {ingredient['unit']} (minimum: {min_qty} {ingredient['unit']})"
        )
        logger.warning(alert_msg)
        # In production: send WebSocket notification to admin and manager
        # await websocket_manager.broadcast_to_roles(
        #     event="low_stock_alert",
        #     data={"ingredient": ingredient["name"], "current": new_qty, "minimum": min_qty},
        #     roles=["super_admin", "manager", "kitchen"]
        # )
    
    return InventoryTransactionResponse(
        id=tx_id,
        ingredient_id=body.ingredient_id,
        ingredient_name=ingredient["name"],
        transaction_type=body.transaction_type,
        quantity=qty,
        notes=body.notes,
        created_by=current_user.username,
        created_at=now,
    )

@inventory_router.get(
    "/transactions",
    response_model=List[InventoryTransactionResponse],
    summary="Inventory Transaction History"
)
async def list_transactions(
    ingredient_id: Optional[UUID] = Query(None),
    branch_id: Optional[UUID] = Query(None),
    current_user: CurrentUser = Depends(require_permission("inventory.view")),
):
    """Get transaction history for inventory tracking"""
    transactions = list(INVENTORY_TRANSACTIONS_DB.values())
    
    if ingredient_id:
        transactions = [t for t in transactions
                        if str(t["ingredient_id"]) == str(ingredient_id)]
    if branch_id:
        transactions = [t for t in transactions
                        if str(t["branch_id"]) == str(branch_id)]
    
    transactions.sort(key=lambda t: t["created_at"], reverse=True)
    
    result = []
    for tx in transactions:
        ing = INGREDIENTS_DB.get(str(tx["ingredient_id"]), {})
        result.append(InventoryTransactionResponse(
            id=tx["id"],
            ingredient_id=tx["ingredient_id"],
            ingredient_name=ing.get("name"),
            transaction_type=tx["transaction_type"],
            quantity=float(tx["quantity"]),
            notes=tx.get("notes"),
            created_by=str(tx.get("created_by", "")),
            created_at=tx["created_at"],
        ))
    
    return result

# =====================================================
# LOW STOCK ALERTS
# =====================================================

@inventory_router.get(
    "/alerts/low-stock",
    response_model=List[IngredientResponse],
    summary="Low Stock Alerts"
)
async def get_low_stock_alerts(
    branch_id: Optional[UUID] = Query(None),
    current_user: CurrentUser = Depends(require_permission("inventory.view")),
):
    """
    Get all ingredients currently below their minimum stock levels.
    Used to trigger alerts and generate purchase orders.
    
    Example alert: "Chicken stock: 2.5kg (minimum: 5kg)"
    """
    low_stock = []
    
    for ing_id, ing in INGREDIENTS_DB.items():
        if branch_id and str(ing["branch_id"]) != str(branch_id):
            continue
        
        inv = INVENTORY_DB.get(ing_id, {})
        current_qty = float(inv.get("current_quantity", 0))
        min_qty = float(ing.get("minimum_quantity") or 0)
        
        if current_qty <= min_qty:
            low_stock.append(IngredientResponse(
                id=ing["id"],
                branch_id=ing["branch_id"],
                name=ing["name"],
                description=ing.get("description"),
                unit=ing["unit"],
                minimum_quantity=min_qty,
                reorder_quantity=ing.get("reorder_quantity"),
                current_quantity=current_qty,
                is_low_stock=True,
            ))
    
    return low_stock

# =====================================================
# RECIPE MANAGEMENT
# =====================================================

@inventory_router.post(
    "/recipes",
    response_model=List[RecipeResponse],
    status_code=201,
    summary="Set Recipe for Menu Item"
)
async def set_recipe(
    body: RecipeCreate,
    current_user: CurrentUser = Depends(require_permission("recipe.create")),
):
    """
    Set the ingredient recipe for a menu item.
    Example:
    - Chicken Momo: Chicken=200g, Flour=150g, Oil=20ml
    
    When an order for this item is paid, ingredients are auto-deducted from inventory.
    """
    recipes = []
    now = datetime.utcnow()
    
    # Clear existing recipe for this menu item
    RECIPES_DB[str(body.menu_item_id)] = []
    
    for item in body.ingredients:
        ingredient = INGREDIENTS_DB.get(str(item.ingredient_id))
        if not ingredient:
            raise HTTPException(
                status_code=404,
                detail=f"Ingredient {item.ingredient_id} not found"
            )
        
        recipe_id = uuid.uuid4()
        recipe = {
            "id": recipe_id,
            "menu_item_id": body.menu_item_id,
            "ingredient_id": item.ingredient_id,
            "quantity": float(item.quantity),
            "notes": item.notes,
            "created_at": now,
        }
        RECIPES_DB.setdefault(str(body.menu_item_id), []).append(recipe)
        
        recipes.append(RecipeResponse(
            id=recipe_id,
            menu_item_id=body.menu_item_id,
            ingredient_id=item.ingredient_id,
            ingredient=IngredientResponse(
                id=ingredient["id"],
                branch_id=ingredient["branch_id"],
                name=ingredient["name"],
                description=ingredient.get("description"),
                unit=ingredient["unit"],
                minimum_quantity=ingredient.get("minimum_quantity"),
                reorder_quantity=ingredient.get("reorder_quantity"),
            ),
            quantity=float(item.quantity),
            notes=item.notes,
        ))
    
    logger.info(f"Recipe set for menu_item {body.menu_item_id} by {current_user.username}")
    return recipes

@inventory_router.get(
    "/recipes/{menu_item_id}",
    response_model=List[RecipeResponse],
    summary="Get Recipe for Menu Item"
)
async def get_recipe(
    menu_item_id: UUID,
    current_user: CurrentUser = Depends(require_permission("recipe.view")),
):
    """Get the ingredient recipe for a specific menu item"""
    recipe_items = RECIPES_DB.get(str(menu_item_id), [])
    
    result = []
    for recipe in recipe_items:
        ing = INGREDIENTS_DB.get(str(recipe["ingredient_id"]), {})
        result.append(RecipeResponse(
            id=recipe["id"],
            menu_item_id=recipe["menu_item_id"],
            ingredient_id=recipe["ingredient_id"],
            ingredient=IngredientResponse(
                id=ing.get("id", uuid.uuid4()),
                branch_id=ing.get("branch_id", uuid.uuid4()),
                name=ing.get("name", "Unknown"),
                description=ing.get("description"),
                unit=ing.get("unit", "pcs"),
                minimum_quantity=ing.get("minimum_quantity"),
                reorder_quantity=ing.get("reorder_quantity"),
            ) if ing else None,
            quantity=recipe["quantity"],
            notes=recipe.get("notes"),
        ))
    
    return result

# =====================================================
# AUTO-DEDUCT INVENTORY AFTER PAYMENT
# =====================================================

async def deduct_inventory_for_order(order: dict, performed_by: str):
    """
    Called automatically after payment is processed.
    Deducts ingredients from inventory based on menu item recipes.
    """
    now = datetime.utcnow()
    deductions = []
    
    for item in order.get("items", []):
        menu_item_id = str(item["menu_item_id"])
        qty_ordered = int(item["quantity"])
        recipe_items = RECIPES_DB.get(menu_item_id, [])
        
        for recipe in recipe_items:
            ingredient_id = str(recipe["ingredient_id"])
            deduct_qty = recipe["quantity"] * qty_ordered
            
            inv = INVENTORY_DB.get(ingredient_id)
            if not inv:
                continue
            
            current = float(inv["current_quantity"])
            new_qty = max(0.0, current - deduct_qty)
            inv["current_quantity"] = round(new_qty, 3)
            inv["last_updated"] = now
            INVENTORY_DB[ingredient_id] = inv
            
            # Log transaction
            tx_id = uuid.uuid4()
            INVENTORY_TRANSACTIONS_DB[str(tx_id)] = {
                "id": tx_id,
                "branch_id": order["branch_id"],
                "ingredient_id": uuid.UUID(ingredient_id),
                "transaction_type": "consume",
                "quantity": deduct_qty,
                "reference_type": "order",
                "reference_id": order["id"],
                "notes": f"Auto-deducted for order {order['order_number']}",
                "created_by": performed_by,
                "created_at": now,
            }
            
            deductions.append({
                "ingredient_id": ingredient_id,
                "deducted": deduct_qty,
                "remaining": new_qty,
            })
            
            # Check low stock
            ingredient = INGREDIENTS_DB.get(ingredient_id, {})
            min_qty = float(ingredient.get("minimum_quantity") or 0)
            if new_qty <= min_qty:
                logger.warning(
                    f"⚠️ LOW STOCK: '{ingredient.get('name', ingredient_id)}' "
                    f"at {new_qty} {ingredient.get('unit', '')} "
                    f"(min: {min_qty})"
                )
    
    logger.info(f"Inventory deducted for order {order.get('order_number')}: {len(deductions)} items")
    return deductions
