# backend/app/schemas/
# All Pydantic schemas for validation and serialization

from pydantic import BaseModel, EmailStr, Field, validator, root_validator
from typing import Optional, List, Any, Dict
from datetime import datetime
from uuid import UUID
from enum import Enum

# =====================================================
# COMMON SCHEMAS
# =====================================================

class PaginationParams(BaseModel):
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)

class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    size: int
    pages: int

class SuccessResponse(BaseModel):
    success: bool = True
    message: str
    data: Optional[Any] = None

class ErrorResponse(BaseModel):
    success: bool = False
    message: str
    errors: Optional[Any] = None

# =====================================================
# AUTH SCHEMAS
# =====================================================

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=255)
    device_info: Optional[str] = None

class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: "UserResponse"

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., min_length=8)
    new_password: str = Field(..., min_length=8)
    confirm_password: str = Field(..., min_length=8)

    @validator("confirm_password")
    def passwords_match(cls, v, values):
        if "new_password" in values and v != values["new_password"]:
            raise ValueError("Passwords do not match")
        return v

# =====================================================
# USER SCHEMAS
# =====================================================

class UserRoleEnum(str, Enum):
    super_admin = "super_admin"
    manager = "manager"
    waiter = "waiter"
    kitchen = "kitchen"
    cashier = "cashier"

class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    email: EmailStr
    phone_number: Optional[str] = Field(None, max_length=20)
    password: str = Field(..., min_length=8, max_length=100)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    role: UserRoleEnum
    branch_id: Optional[UUID] = None

    class Config:
        json_schema_extra = {
            "example": {
                "username": "john_waiter",
                "email": "john@restaurant.com",
                "phone_number": "+977-9800000000",
                "password": "SecurePass123!",
                "first_name": "John",
                "last_name": "Doe",
                "role": "waiter"
            }
        }

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(None, max_length=20)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    role: Optional[UserRoleEnum] = None
    is_active: Optional[bool] = None
    branch_id: Optional[UUID] = None

class UserResponse(BaseModel):
    id: UUID
    username: str
    email: str
    phone_number: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    full_name: Optional[str]
    role: str
    is_active: bool
    last_login: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# BRANCH SCHEMAS
# =====================================================

class BranchCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    location: Optional[str] = Field(None, max_length=255)
    phone_number: Optional[str] = Field(None, max_length=20)
    manager_id: Optional[UUID] = None

class BranchUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    location: Optional[str] = Field(None, max_length=255)
    phone_number: Optional[str] = Field(None, max_length=20)
    manager_id: Optional[UUID] = None
    is_active: Optional[bool] = None

class BranchResponse(BaseModel):
    id: UUID
    name: str
    location: Optional[str]
    phone_number: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# TABLE SCHEMAS
# =====================================================

class TableStatusEnum(str, Enum):
    available = "available"
    occupied = "occupied"
    reserved = "reserved"
    cleaning = "cleaning"

class TableCreate(BaseModel):
    branch_id: UUID
    table_number: int = Field(..., ge=1)
    capacity: int = Field(..., ge=1, le=50)
    notes: Optional[str] = None

class TableUpdate(BaseModel):
    capacity: Optional[int] = Field(None, ge=1, le=50)
    status: Optional[TableStatusEnum] = None
    assigned_waiter_id: Optional[UUID] = None
    notes: Optional[str] = None

class TableResponse(BaseModel):
    id: UUID
    branch_id: UUID
    table_number: int
    capacity: int
    status: str
    assigned_waiter_id: Optional[UUID]
    current_order_id: Optional[UUID]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# MENU SCHEMAS
# =====================================================

class MenuCategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = None
    display_order: Optional[int] = None

class MenuCategoryResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    display_order: Optional[int]
    is_active: bool

    class Config:
        from_attributes = True

class MenuItemCreate(BaseModel):
    branch_id: UUID
    category_id: UUID
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    price: float = Field(..., gt=0)
    cost_price: Optional[float] = Field(None, gt=0)
    image_url: Optional[str] = Field(None, max_length=500)
    is_available: bool = True
    preparation_time_minutes: Optional[int] = Field(None, ge=0)
    display_order: Optional[int] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Chicken Momo",
                "description": "Steamed dumplings with chicken filling",
                "price": 180.00,
                "cost_price": 80.00,
                "is_available": True,
                "preparation_time_minutes": 15
            }
        }

class MenuItemUpdate(BaseModel):
    category_id: Optional[UUID] = None
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    description: Optional[str] = None
    price: Optional[float] = Field(None, gt=0)
    cost_price: Optional[float] = Field(None, gt=0)
    image_url: Optional[str] = Field(None, max_length=500)
    is_available: Optional[bool] = None
    preparation_time_minutes: Optional[int] = Field(None, ge=0)

class MenuItemResponse(BaseModel):
    id: UUID
    branch_id: UUID
    category_id: UUID
    category: Optional[MenuCategoryResponse]
    name: str
    description: Optional[str]
    price: float
    cost_price: Optional[float]
    image_url: Optional[str]
    is_available: bool
    preparation_time_minutes: Optional[int]
    display_order: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# ORDER SCHEMAS
# =====================================================

class OrderStatusEnum(str, Enum):
    pending = "pending"
    confirmed = "confirmed"
    preparing = "preparing"
    ready = "ready"
    served = "served"
    paid = "paid"
    cancelled = "cancelled"

class OrderItemCreate(BaseModel):
    menu_item_id: UUID
    quantity: int = Field(..., ge=1, le=100)
    remarks: Optional[str] = Field(None, max_length=500)
    special_instructions: Optional[str] = Field(None, max_length=500)

class OrderCreate(BaseModel):
    table_id: UUID
    branch_id: UUID
    guest_count: Optional[int] = Field(None, ge=1)
    items: List[OrderItemCreate] = Field(..., min_items=1)
    notes: Optional[str] = Field(None, max_length=1000)

    class Config:
        json_schema_extra = {
            "example": {
                "table_id": "uuid-here",
                "branch_id": "uuid-here",
                "guest_count": 2,
                "items": [
                    {
                        "menu_item_id": "uuid-here",
                        "quantity": 2,
                        "remarks": "Less spicy",
                        "special_instructions": "No onion"
                    },
                    {
                        "menu_item_id": "uuid-here",
                        "quantity": 1
                    }
                ],
                "notes": "Birthday dinner"
            }
        }

class OrderItemResponse(BaseModel):
    id: UUID
    menu_item_id: UUID
    menu_item: Optional[MenuItemResponse]
    quantity: int
    unit_price: float
    total_price: float
    remarks: Optional[str]
    special_instructions: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

class OrderResponse(BaseModel):
    id: UUID
    branch_id: UUID
    table_id: UUID
    table: Optional[TableResponse]
    waiter_id: Optional[UUID]
    waiter: Optional[UserResponse]
    order_number: str
    status: str
    guest_count: Optional[int]
    subtotal: float
    tax_amount: float
    discount_amount: float
    total_amount: float
    notes: Optional[str]
    items: List[OrderItemResponse]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class OrderStatusUpdate(BaseModel):
    status: OrderStatusEnum
    notes: Optional[str] = None

class AddOrderItemsRequest(BaseModel):
    items: List[OrderItemCreate] = Field(..., min_items=1)

# =====================================================
# KITCHEN SCHEMAS
# =====================================================

class KitchenOrderItemStatus(str, Enum):
    pending = "pending"
    preparing = "preparing"
    ready = "ready"
    served = "served"

class KitchenItemStatusUpdate(BaseModel):
    status: KitchenOrderItemStatus
    notes: Optional[str] = None

class KitchenOrderView(BaseModel):
    order_id: UUID
    order_number: str
    table_number: int
    status: str
    guest_count: Optional[int]
    notes: Optional[str]
    items: List[OrderItemResponse]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# CASHIER / PAYMENT SCHEMAS
# =====================================================

class PaymentMethodEnum(str, Enum):
    cash = "cash"
    card = "card"
    qr_payment = "qr_payment"
    mobile_banking = "mobile_banking"

class ProcessPaymentRequest(BaseModel):
    order_id: UUID
    payment_method: PaymentMethodEnum
    amount_tendered: Optional[float] = None  # for cash payments
    transaction_id: Optional[str] = Field(None, max_length=255)
    reference_number: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "order_id": "uuid-here",
                "payment_method": "cash",
                "amount_tendered": 700.00,
                "notes": "Exact cash received"
            }
        }

class PaymentResponse(BaseModel):
    id: UUID
    order_id: UUID
    amount: float
    payment_method: str
    status: str
    transaction_id: Optional[str]
    reference_number: Optional[str]
    change_amount: Optional[float]
    processed_by: Optional[str]
    processed_at: datetime

    class Config:
        from_attributes = True

class BillResponse(BaseModel):
    order: OrderResponse
    subtotal: float
    tax_rate: float
    tax_amount: float
    discount_amount: float
    total_amount: float
    payment: Optional[PaymentResponse]

# =====================================================
# INVENTORY SCHEMAS
# =====================================================

class InventoryUnitEnum(str, Enum):
    kg = "kg"
    g = "g"
    l = "l"
    ml = "ml"
    pcs = "pcs"
    dozen = "dozen"

class IngredientCreate(BaseModel):
    branch_id: UUID
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    unit: InventoryUnitEnum
    minimum_quantity: Optional[float] = Field(None, ge=0)
    reorder_quantity: Optional[float] = Field(None, ge=0)

class IngredientUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    description: Optional[str] = None
    unit: Optional[InventoryUnitEnum] = None
    minimum_quantity: Optional[float] = Field(None, ge=0)
    reorder_quantity: Optional[float] = Field(None, ge=0)

class IngredientResponse(BaseModel):
    id: UUID
    branch_id: UUID
    name: str
    description: Optional[str]
    unit: str
    minimum_quantity: Optional[float]
    reorder_quantity: Optional[float]
    current_quantity: Optional[float] = None  # from inventory join
    is_low_stock: Optional[bool] = None

    class Config:
        from_attributes = True

class InventoryTransactionCreate(BaseModel):
    branch_id: UUID
    ingredient_id: UUID
    transaction_type: str = Field(..., pattern=r"^(add|remove|adjustment)$")
    quantity: float = Field(..., gt=0)
    notes: Optional[str] = None

class InventoryTransactionResponse(BaseModel):
    id: UUID
    ingredient_id: UUID
    ingredient_name: Optional[str]
    transaction_type: str
    quantity: float
    notes: Optional[str]
    created_by: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# RECIPE SCHEMAS
# =====================================================

class RecipeItemCreate(BaseModel):
    ingredient_id: UUID
    quantity: float = Field(..., gt=0)
    notes: Optional[str] = None

class RecipeCreate(BaseModel):
    menu_item_id: UUID
    ingredients: List[RecipeItemCreate] = Field(..., min_items=1)

class RecipeResponse(BaseModel):
    id: UUID
    menu_item_id: UUID
    ingredient_id: UUID
    ingredient: Optional[IngredientResponse]
    quantity: float
    notes: Optional[str]

    class Config:
        from_attributes = True

# =====================================================
# NOTIFICATION SCHEMAS
# =====================================================

class NotificationResponse(BaseModel):
    id: UUID
    title: str
    message: str
    notification_type: Optional[str]
    reference_type: Optional[str]
    reference_id: Optional[UUID]
    is_read: bool
    read_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# REPORT SCHEMAS
# =====================================================

class DateRangeParams(BaseModel):
    start_date: datetime
    end_date: datetime
    branch_id: Optional[UUID] = None

class DailySalesReport(BaseModel):
    date: str
    total_orders: int
    tables_used: int
    revenue: float
    avg_order_value: float

class TopItemReport(BaseModel):
    menu_item_id: UUID
    name: str
    category: str
    order_count: int
    total_quantity: int
    total_revenue: float

class SalesReportResponse(BaseModel):
    period: str
    branch_id: Optional[UUID]
    total_revenue: float
    total_orders: int
    avg_order_value: float
    daily_breakdown: List[DailySalesReport]
    top_items: List[TopItemReport]

# =====================================================
# AUDIT LOG SCHEMAS
# =====================================================

class AuditLogResponse(BaseModel):
    id: UUID
    user_id: UUID
    username: Optional[str]
    action: str
    entity_type: Optional[str]
    entity_id: Optional[UUID]
    old_values: Optional[Dict]
    new_values: Optional[Dict]
    ip_address: Optional[str]
    status: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

# Rebuild models for forward references
LoginResponse.model_rebuild()
OrderResponse.model_rebuild()
BillResponse.model_rebuild()
