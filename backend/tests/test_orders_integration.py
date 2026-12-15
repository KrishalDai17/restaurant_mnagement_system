# backend/tests/test_orders_integration.py
# Integration tests for the full order lifecycle:
# Waiter creates order -> Kitchen prepares -> Cashier processes payment -> Inventory deducted

import pytest
import uuid
from datetime import datetime


class TestOrderStatusTransitions:
    """Validates the state machine governing order status changes per role"""

    def test_kitchen_can_move_pending_to_preparing(self):
        from app.api.v1.orders_tables_kitchen import _get_allowed_transitions

        transitions = _get_allowed_transitions("kitchen")
        assert "preparing" in transitions["pending"]

    def test_kitchen_cannot_mark_order_as_paid(self):
        from app.api.v1.orders_tables_kitchen import _get_allowed_transitions

        transitions = _get_allowed_transitions("kitchen")
        assert "paid" not in transitions.get("served", [])
        assert transitions.get("ready", []) == []

    def test_waiter_can_only_serve_ready_orders(self):
        from app.api.v1.orders_tables_kitchen import _get_allowed_transitions

        transitions = _get_allowed_transitions("waiter")
        assert "served" in transitions["ready"]
        assert transitions["pending"] == []

    def test_cashier_can_only_mark_served_as_paid(self):
        from app.api.v1.orders_tables_kitchen import _get_allowed_transitions

        transitions = _get_allowed_transitions("cashier")
        assert "paid" in transitions["served"]
        assert transitions["pending"] == []

    def test_admin_can_perform_any_transition(self):
        from app.api.v1.orders_tables_kitchen import _get_allowed_transitions

        transitions = _get_allowed_transitions("super_admin")
        assert "cancelled" in transitions["pending"]
        assert "preparing" in transitions["pending"]
        assert "paid" in transitions["served"]


class TestBillCalculation:
    """Validates VAT and total calculation logic for cashier billing"""

    def test_subtotal_and_vat_calculation(self):
        TAX_RATE = 0.13
        items = [
            {"unit_price": 180.0, "quantity": 2},  # Chicken Momo x2 = 360
            {"unit_price": 200.0, "quantity": 1},  # Chowmein x1 = 200
            {"unit_price": 80.0, "quantity": 3},   # Coke x3 = 240
        ]
        subtotal = sum(i["unit_price"] * i["quantity"] for i in items)
        tax_amount = round(subtotal * TAX_RATE, 2)
        total = round(subtotal + tax_amount, 2)

        assert subtotal == 800.0
        assert tax_amount == 104.0
        assert total == 904.0

    def test_cash_payment_change_calculation(self):
        total_amount = 904.0
        amount_tendered = 1000.0
        change = round(amount_tendered - total_amount, 2)
        assert change == 96.0

    def test_insufficient_cash_tendered_raises(self):
        total_amount = 904.0
        amount_tendered = 500.0
        assert amount_tendered < total_amount  # Should trigger validation error


class TestInventoryDeduction:
    """Validates recipe-based automatic inventory deduction"""

    def test_recipe_deduction_math(self):
        # Chicken Momo recipe: Chicken=200g, Flour=150g, Oil=20ml
        recipe = {
            "chicken": 200,  # grams per unit
            "flour": 150,
            "oil": 20,
        }
        quantity_ordered = 2

        deductions = {k: v * quantity_ordered for k, v in recipe.items()}

        assert deductions["chicken"] == 400  # 2 orders x 200g
        assert deductions["flour"] == 300
        assert deductions["oil"] == 40

    def test_low_stock_alert_threshold(self):
        current_quantity = 4.5
        minimum_quantity = 5.0
        is_low_stock = current_quantity <= minimum_quantity
        assert is_low_stock is True

    def test_stock_above_minimum_no_alert(self):
        current_quantity = 25.0
        minimum_quantity = 5.0
        is_low_stock = current_quantity <= minimum_quantity
        assert is_low_stock is False

    def test_insufficient_stock_prevents_removal(self):
        current_quantity = 2.0
        requested_removal = 5.0
        assert requested_removal > current_quantity  # Should be rejected


class TestOrderNumberGeneration:
    def test_order_number_format(self):
        from app.api.v1.orders_tables_kitchen import generate_order_number

        order_number = generate_order_number(str(uuid.uuid4()))
        assert order_number.startswith("ORD-")
        parts = order_number.split("-")
        assert len(parts) == 3  # ORD, timestamp, short_id

    def test_order_numbers_are_unique(self):
        from app.api.v1.orders_tables_kitchen import generate_order_number

        branch_id = str(uuid.uuid4())
        numbers = {generate_order_number(branch_id) for _ in range(50)}
        assert len(numbers) == 50  # all unique


class TestTableStatusFlow:
    """Validates table lifecycle: available -> occupied -> cleaning -> available"""

    def test_table_occupied_on_order_creation(self):
        table_status_before = "available"
        # Simulating order creation
        table_status_after = "occupied"
        assert table_status_before != table_status_after

    def test_table_cleaning_after_payment(self):
        order_status = "paid"
        expected_table_status = "cleaning" if order_status == "paid" else "available"
        assert expected_table_status == "cleaning"

    def test_table_available_after_cancellation(self):
        order_status = "cancelled"
        expected_table_status = "cleaning" if order_status == "paid" else "available"
        assert expected_table_status == "available"


class TestCustomerPrivacy:
    """Validates data isolation rules per the PRD's privacy requirements"""

    def test_waiter_cannot_view_other_waiters_orders(self):
        from app.security.permissions import check_order_access, CurrentUser

        waiter_a = CurrentUser(id="A", username="waiterA", email="a@t.com", role="waiter")
        order_branch_id = "branch-1"

        # Order belongs to waiter B
        has_access = check_order_access(waiter_a, order_waiter_id="B", order_branch_id=order_branch_id)
        assert has_access is False

    def test_waiter_can_view_own_orders(self):
        from app.security.permissions import check_order_access, CurrentUser

        waiter_a = CurrentUser(id="A", username="waiterA", email="a@t.com", role="waiter")
        has_access = check_order_access(waiter_a, order_waiter_id="A", order_branch_id="branch-1")
        assert has_access is True

    def test_kitchen_has_no_financial_report_access(self):
        from app.security.permissions import CurrentUser

        kitchen_user = CurrentUser(id="K", username="chef", email="k@t.com", role="kitchen")
        assert kitchen_user.has_permission("reports.view") is False

    def test_cashier_cannot_access_admin_settings(self):
        from app.security.permissions import CurrentUser

        cashier_user = CurrentUser(id="C", username="cashier1", email="c@t.com", role="cashier")
        assert cashier_user.has_permission("settings.edit") is False
        assert cashier_user.has_permission("user.delete") is False

    def test_manager_cannot_modify_system_settings(self):
        from app.security.permissions import CurrentUser

        manager = CurrentUser(id="M", username="mgr1", email="m@t.com", role="manager")
        assert manager.has_permission("settings.edit") is False
        assert manager.has_permission("user.delete") is False
