# SQLAlchemy Models for Restaurant Management System
# backend/app/models/__init__.py and related model files

from datetime import datetime
from typing import List, Optional
from enum import Enum as PyEnum
from sqlalchemy import (
    Column, String, Integer, Boolean, DateTime, ForeignKey, Numeric, Text,
    Enum, JSONB, UniqueConstraint, Index, INET, func, LargeBinary
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import uuid

Base = declarative_base()

# =====================================================
# ENUMS
# =====================================================

class UserRole(str, PyEnum):
    SUPER_ADMIN = "super_admin"
    MANAGER = "manager"
    WAITER = "waiter"
    KITCHEN = "kitchen"
    CASHIER = "cashier"

class TableStatus(str, PyEnum):
    AVAILABLE = "available"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    CLEANING = "cleaning"

class OrderStatus(str, PyEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PREPARING = "preparing"
    READY = "ready"
    SERVED = "served"
    PAID = "paid"
    CANCELLED = "cancelled"

class PaymentMethod(str, PyEnum):
    CASH = "cash"
    CARD = "card"
    QR_PAYMENT = "qr_payment"
    MOBILE_BANKING = "mobile_banking"

class PaymentStatus(str, PyEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"

class InventoryUnit(str, PyEnum):
    KG = "kg"
    G = "g"
    L = "l"
    ML = "ml"
    PCS = "pcs"
    DOZEN = "dozen"

class AuditAction(str, PyEnum):
    LOGIN = "login"
    LOGOUT = "logout"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    VIEW = "view"
    PAYMENT = "payment"

# =====================================================
# ROLE AND PERMISSION MODELS
# =====================================================

class Role(Base):
    __tablename__ = "roles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Enum(UserRole), unique=True, nullable=False)
    display_name = Column(String(100), nullable=False)
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    users = relationship("User", back_populates="role")
    permissions = relationship("Permission", secondary="role_permissions", back_populates="roles")

    def __repr__(self):
        return f"<Role {self.name}>"

class Permission(Base):
    __tablename__ = "permissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(100), unique=True, nullable=False)
    name = Column(String(150), nullable=False)
    description = Column(Text)
    category = Column(String(50))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    roles = relationship("Role", secondary="role_permissions", back_populates="permissions")

    def __repr__(self):
        return f"<Permission {self.code}>"

class RolePermission(Base):
    __tablename__ = "role_permissions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    permission_id = Column(UUID(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint('role_id', 'permission_id', name='uq_role_permission'),
    )

# =====================================================
# USER AND AUTHENTICATION MODELS
# =====================================================

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    phone_number = Column(String(20))
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100))
    last_name = Column(String(100))
    role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    last_login = Column(DateTime(timezone=True))
    last_login_ip = Column(INET)
    login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime(timezone=True))
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    role = relationship("Role", back_populates="users", foreign_keys=[role_id])
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    created_users = relationship("User", remote_side=[created_by], backref="created_by_user")
    orders = relationship("Order", back_populates="waiter")
    audit_logs = relationship("AuditLog", back_populates="user", foreign_keys="AuditLog.user_id")
    inventory_transactions = relationship("InventoryTransaction", back_populates="created_by_user")
    notifications = relationship("Notification", back_populates="user")
    payments = relationship("Payment", back_populates="processed_by_user")

    __table_args__ = (
        Index('idx_users_role_id', 'role_id'),
        Index('idx_users_is_active', 'is_active'),
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def __repr__(self):
        return f"<User {self.username}>"

class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    refresh_token = Column(String(500), unique=True, nullable=False)
    device_info = Column(String(255))
    ip_address = Column(INET)
    user_agent = Column(Text)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    user = relationship("User", back_populates="sessions")

    __table_args__ = (
        Index('idx_user_sessions_user_id', 'user_id'),
        Index('idx_user_sessions_token', 'refresh_token'),
    )

# =====================================================
# BRANCH MODEL
# =====================================================

class Branch(Base):
    __tablename__ = "branches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(150), nullable=False)
    location = Column(String(255))
    phone_number = Column(String(20))
    manager_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    tables = relationship("Table", back_populates="branch", cascade="all, delete-orphan")
    menu_items = relationship("MenuItem", back_populates="branch", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="branch", cascade="all, delete-orphan")
    ingredients = relationship("Ingredient", back_populates="branch", cascade="all, delete-orphan")
    inventory = relationship("Inventory", back_populates="branch", cascade="all, delete-orphan")
    inventory_transactions = relationship("InventoryTransaction", back_populates="branch", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Branch {self.name}>"

# =====================================================
# MENU MODELS
# =====================================================

class MenuCategory(Base):
    __tablename__ = "menu_categories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text)
    display_order = Column(Integer)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    menu_items = relationship("MenuItem", back_populates="category")

    def __repr__(self):
        return f"<MenuCategory {self.name}>"

class MenuItem(Base):
    __tablename__ = "menu_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    category_id = Column(UUID(as_uuid=True), ForeignKey("menu_categories.id"), nullable=False)
    name = Column(String(150), nullable=False)
    description = Column(Text)
    price = Column(Numeric(10, 2), nullable=False)
    cost_price = Column(Numeric(10, 2))
    image_url = Column(String(500))
    is_available = Column(Boolean, default=True)
    preparation_time_minutes = Column(Integer)
    display_order = Column(Integer)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    branch = relationship("Branch", back_populates="menu_items")
    category = relationship("MenuCategory", back_populates="menu_items")
    order_items = relationship("OrderItem", back_populates="menu_item")
    recipes = relationship("Recipe", back_populates="menu_item", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_menu_items_branch_id', 'branch_id'),
        Index('idx_menu_items_category_id', 'category_id'),
        Index('idx_menu_items_is_available', 'is_available'),
    )

    def __repr__(self):
        return f"<MenuItem {self.name}>"

# =====================================================
# INVENTORY MODELS
# =====================================================

class Ingredient(Base):
    __tablename__ = "ingredients"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(150), nullable=False)
    description = Column(Text)
    unit = Column(Enum(InventoryUnit), nullable=False)
    minimum_quantity = Column(Numeric(10, 2))
    reorder_quantity = Column(Numeric(10, 2))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    branch = relationship("Branch", back_populates="ingredients")
    inventory = relationship("Inventory", back_populates="ingredient", uselist=False, cascade="all, delete-orphan")
    recipes = relationship("Recipe", back_populates="ingredient")
    transactions = relationship("InventoryTransaction", back_populates="ingredient")

    __table_args__ = (
        UniqueConstraint('branch_id', 'name', name='uq_branch_ingredient'),
        Index('idx_ingredients_branch_id', 'branch_id'),
    )

    def __repr__(self):
        return f"<Ingredient {self.name}>"

class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ingredient_id = Column(UUID(as_uuid=True), ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    current_quantity = Column(Numeric(10, 2), default=0)
    last_updated = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    last_updated_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    ingredient = relationship("Ingredient", back_populates="inventory")
    branch = relationship("Branch", back_populates="inventory")

    __table_args__ = (
        UniqueConstraint('ingredient_id', 'branch_id', name='uq_inventory'),
        Index('idx_inventory_ingredient_id', 'ingredient_id'),
        Index('idx_inventory_branch_id', 'branch_id'),
    )

    def __repr__(self):
        return f"<Inventory {self.ingredient.name}>"

class InventoryTransaction(Base):
    __tablename__ = "inventory_transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    ingredient_id = Column(UUID(as_uuid=True), ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False)
    transaction_type = Column(String(50), nullable=False)  # 'add', 'remove', 'consume'
    quantity = Column(Numeric(10, 2), nullable=False)
    reference_type = Column(String(50))  # 'order', 'manual', 'adjustment'
    reference_id = Column(UUID(as_uuid=True))
    notes = Column(Text)
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    branch = relationship("Branch", back_populates="inventory_transactions")
    ingredient = relationship("Ingredient", back_populates="transactions")
    created_by_user = relationship("User", back_populates="inventory_transactions", foreign_keys=[created_by])

    __table_args__ = (
        Index('idx_inventory_trans_branch', 'branch_id'),
        Index('idx_inventory_trans_ingredient', 'ingredient_id'),
        Index('idx_inventory_trans_created', 'created_at'),
    )

    def __repr__(self):
        return f"<InventoryTransaction {self.transaction_type}>"

class Recipe(Base):
    __tablename__ = "recipes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    menu_item_id = Column(UUID(as_uuid=True), ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False)
    ingredient_id = Column(UUID(as_uuid=True), ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    menu_item = relationship("MenuItem", back_populates="recipes")
    ingredient = relationship("Ingredient", back_populates="recipes")

    __table_args__ = (
        UniqueConstraint('menu_item_id', 'ingredient_id', name='uq_recipe'),
    )

    def __repr__(self):
        return f"<Recipe {self.menu_item.name}>"

# =====================================================
# TABLE MODELS
# =====================================================

class Table(Base):
    __tablename__ = "tables"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    table_number = Column(Integer, nullable=False)
    capacity = Column(Integer, nullable=False)
    status = Column(Enum(TableStatus), default=TableStatus.AVAILABLE)
    assigned_waiter_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    current_order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="SET NULL"))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    branch = relationship("Branch", back_populates="tables")
    orders = relationship("Order", back_populates="table", foreign_keys="Order.table_id")
    assigned_waiter = relationship("User", foreign_keys=[assigned_waiter_id])

    __table_args__ = (
        UniqueConstraint('branch_id', 'table_number', name='uq_branch_table'),
        Index('idx_tables_branch_id', 'branch_id'),
        Index('idx_tables_status', 'status'),
        Index('idx_tables_assigned_waiter', 'assigned_waiter_id'),
    )

    def __repr__(self):
        return f"<Table {self.table_number}>"

# =====================================================
# ORDER MODELS
# =====================================================

class Order(Base):
    __tablename__ = "orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    table_id = Column(UUID(as_uuid=True), ForeignKey("tables.id", ondelete="RESTRICT"), nullable=False)
    waiter_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    order_number = Column(String(50), unique=True, nullable=False)
    status = Column(Enum(OrderStatus), default=OrderStatus.PENDING)
    guest_count = Column(Integer)
    subtotal = Column(Numeric(10, 2), default=0)
    tax_amount = Column(Numeric(10, 2), default=0)
    discount_amount = Column(Numeric(10, 2), default=0)
    total_amount = Column(Numeric(10, 2), default=0)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime(timezone=True))

    branch = relationship("Branch", back_populates="orders")
    table = relationship("Table", back_populates="orders", foreign_keys=[table_id])
    waiter = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    payment = relationship("Payment", back_populates="order", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_orders_branch_id', 'branch_id'),
        Index('idx_orders_table_id', 'table_id'),
        Index('idx_orders_status', 'status'),
        Index('idx_orders_created', 'created_at'),
        Index('idx_orders_waiter_id', 'waiter_id'),
    )

    def __repr__(self):
        return f"<Order {self.order_number}>"

class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    menu_item_id = Column(UUID(as_uuid=True), ForeignKey("menu_items.id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    total_price = Column(Numeric(10, 2), nullable=False)
    remarks = Column(Text)
    special_instructions = Column(Text)
    status = Column(String(50), default="pending")  # 'pending', 'preparing', 'ready', 'served'
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime(timezone=True))

    order = relationship("Order", back_populates="items")
    menu_item = relationship("MenuItem", back_populates="order_items")

    __table_args__ = (
        Index('idx_order_items_order_id', 'order_id'),
        Index('idx_order_items_menu_item_id', 'menu_item_id'),
        Index('idx_order_items_status', 'status'),
    )

    def __repr__(self):
        return f"<OrderItem {self.menu_item.name}>"

# =====================================================
# PAYMENT MODEL
# =====================================================

class Payment(Base):
    __tablename__ = "payments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id = Column(UUID(as_uuid=True), ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    payment_method = Column(Enum(PaymentMethod), nullable=False)
    status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING)
    transaction_id = Column(String(255))
    reference_number = Column(String(100))
    notes = Column(Text)
    processed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    processed_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    order = relationship("Order", back_populates="payment")
    processed_by_user = relationship("User", back_populates="payments", foreign_keys=[processed_by])

    __table_args__ = (
        Index('idx_payments_order_id', 'order_id'),
        Index('idx_payments_status', 'status'),
    )

    def __repr__(self):
        return f"<Payment {self.id}>"

# =====================================================
# NOTIFICATION MODEL
# =====================================================

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(50))  # 'order', 'inventory', 'system', 'alert'
    reference_type = Column(String(50))
    reference_id = Column(UUID(as_uuid=True))
    is_read = Column(Boolean, default=False)
    read_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    user = relationship("User", back_populates="notifications")

    __table_args__ = (
        Index('idx_notifications_user_id', 'user_id'),
        Index('idx_notifications_is_read', 'is_read'),
        Index('idx_notifications_created', 'created_at'),
    )

    def __repr__(self):
        return f"<Notification {self.title}>"

# =====================================================
# AUDIT LOG MODEL
# =====================================================

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    action = Column(Enum(AuditAction), nullable=False)
    entity_type = Column(String(100))
    entity_id = Column(UUID(as_uuid=True))
    old_values = Column(JSONB)
    new_values = Column(JSONB)
    ip_address = Column(INET)
    user_agent = Column(Text)
    status = Column(String(50))  # 'success', 'failure'
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    user = relationship("User", back_populates="audit_logs", foreign_keys=[user_id])

    __table_args__ = (
        Index('idx_audit_logs_user_id', 'user_id'),
        Index('idx_audit_logs_action', 'action'),
        Index('idx_audit_logs_entity', 'entity_type', 'entity_id'),
        Index('idx_audit_logs_created', 'created_at'),
    )

    def __repr__(self):
        return f"<AuditLog {self.action.value}>"
