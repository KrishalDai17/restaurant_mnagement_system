# backend/tests/conftest.py
# Shared pytest fixtures for the test suite

import pytest
import uuid
from datetime import datetime


@pytest.fixture
def sample_user_data():
    """A sample user dict matching the User model shape"""
    return {
        "id": str(uuid.uuid4()),
        "username": "test_waiter",
        "email": "waiter@restaurant.com",
        "password_hash": "$2b$12$hashedpasswordstring",
        "first_name": "Test",
        "last_name": "Waiter",
        "role": "waiter",
        "is_active": True,
        "branch_id": str(uuid.uuid4()),
    }


@pytest.fixture
def sample_table_data():
    """A sample table dict"""
    return {
        "id": uuid.uuid4(),
        "branch_id": uuid.uuid4(),
        "table_number": 5,
        "capacity": 4,
        "status": "available",
        "assigned_waiter_id": None,
        "current_order_id": None,
        "notes": None,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }


@pytest.fixture
def sample_order_items():
    """Sample order items matching the PRD example:
    Chicken Momo x2, Chowmein x1, Coke x3
    """
    return [
        {"name": "Chicken Momo", "unit_price": 180.0, "quantity": 2, "remarks": "Less spicy"},
        {"name": "Chowmein", "unit_price": 200.0, "quantity": 1, "remarks": "No onion"},
        {"name": "Coke", "unit_price": 80.0, "quantity": 3, "remarks": None},
    ]


@pytest.fixture
def sample_recipe_data():
    """Sample recipe for Chicken Momo from the PRD"""
    return {
        "menu_item": "Chicken Momo",
        "ingredients": [
            {"name": "Chicken", "quantity": 200, "unit": "g"},
            {"name": "Flour", "quantity": 150, "unit": "g"},
            {"name": "Oil", "quantity": 20, "unit": "ml"},
        ]
    }


@pytest.fixture(autouse=True)
def reset_inmemory_stores():
    """
    Reset all in-memory data stores before each test to ensure isolation.
    In production with real DB, this would instead use a test DB transaction
    that rolls back after each test.
    """
    yield
    try:
        from app.api.v1.orders_tables_kitchen import ORDERS_DB, TABLES_DB, ORDER_ITEMS_DB
        ORDERS_DB.clear()
        TABLES_DB.clear()
        ORDER_ITEMS_DB.clear()
    except ImportError:
        pass

    try:
        from app.api.v1.cashier import PAYMENTS_DB
        PAYMENTS_DB.clear()
    except ImportError:
        pass

    try:
        from app.api.v1.inventory import (
            INGREDIENTS_DB, INVENTORY_DB,
            INVENTORY_TRANSACTIONS_DB, RECIPES_DB
        )
        INGREDIENTS_DB.clear()
        INVENTORY_DB.clear()
        INVENTORY_TRANSACTIONS_DB.clear()
        RECIPES_DB.clear()
    except ImportError:
        pass
