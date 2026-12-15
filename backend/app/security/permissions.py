# backend/app/security/permissions.py
# Role-Based Access Control (RBAC) System

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List, Set
from functools import wraps
import logging

from app.security.jwt import verify_token, decode_token

logger = logging.getLogger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# =====================================================
# ROLE PERMISSION REGISTRY
# =====================================================

ROLE_PERMISSIONS: dict[str, Set[str]] = {
    "super_admin": {
        "user.create", "user.edit", "user.delete", "user.view", "user.list",
        "branch.create", "branch.edit", "branch.delete", "branch.view",
        "menu.create", "menu.edit", "menu.delete", "menu.view",
        "order.create", "order.edit", "order.view", "order.delete", "order.cancel",
        "kitchen.view", "kitchen.update_status",
        "cashier.process_payment", "cashier.view_bills",
        "inventory.view", "inventory.edit", "inventory.create_transaction",
        "recipe.create", "recipe.edit", "recipe.delete", "recipe.view",
        "reports.view", "reports.export",
        "audit.view",
        "table.create", "table.edit", "table.delete", "table.view", "table.assign",
        "notification.view", "notification.send",
        "settings.view", "settings.edit",
    },
    "manager": {
        "user.view", "user.list",
        "branch.view",
        "menu.view", "menu.create", "menu.edit",
        "order.view", "order.edit", "order.cancel",
        "kitchen.view",
        "cashier.view_bills",
        "inventory.view", "inventory.edit", "inventory.create_transaction",
        "recipe.view",
        "reports.view", "reports.export",
        "table.view", "table.edit", "table.assign",
        "notification.view",
    },
    "waiter": {
        "menu.view",
        "order.create", "order.edit", "order.view",
        "table.view",
        "notification.view",
    },
    "kitchen": {
        "menu.view",
        "order.view",
        "kitchen.view", "kitchen.update_status",
        "inventory.view",
        "notification.view",
    },
    "cashier": {
        "menu.view",
        "order.view",
        "cashier.process_payment", "cashier.view_bills",
        "table.view",
        "notification.view",
        "reports.view",
    },
}

# =====================================================
# CURRENT USER DEPENDENCY (Mocked for Phase 1)
# =====================================================

class CurrentUser:
    """Represents the authenticated current user"""
    def __init__(
        self,
        id: str,
        username: str,
        email: str,
        role: str,
        is_active: bool = True,
        branch_id: Optional[str] = None,
    ):
        self.id = id
        self.username = username
        self.email = email
        self.role = role
        self.is_active = is_active
        self.branch_id = branch_id

    @property
    def permissions(self) -> Set[str]:
        return ROLE_PERMISSIONS.get(self.role, set())

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def has_any_permission(self, permissions: List[str]) -> bool:
        return any(p in self.permissions for p in permissions)

    def has_all_permissions(self, permissions: List[str]) -> bool:
        return all(p in self.permissions for p in permissions)

    def is_super_admin(self) -> bool:
        return self.role == "super_admin"

    def is_manager(self) -> bool:
        return self.role == "manager"

    def is_waiter(self) -> bool:
        return self.role == "waiter"

    def is_kitchen(self) -> bool:
        return self.role == "kitchen"

    def is_cashier(self) -> bool:
        return self.role == "cashier"

# =====================================================
# AUTHENTICATION DEPENDENCIES
# =====================================================

async def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
) -> CurrentUser:
    """Extract and validate the current user from JWT token"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = verify_token(token, token_type="access")
    if payload is None:
        raise credentials_exception

    user_id = payload.get("sub")
    username = payload.get("username")
    role = payload.get("role")
    email = payload.get("email")
    branch_id = payload.get("branch_id")
    is_active = payload.get("is_active", True)

    if not user_id or not role:
        raise credentials_exception

    user = CurrentUser(
        id=user_id,
        username=username or "",
        email=email or "",
        role=role,
        is_active=is_active,
        branch_id=branch_id,
    )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact admin."
        )

    return user

async def get_current_active_user(
    current_user: CurrentUser = Depends(get_current_user)
) -> CurrentUser:
    """Get current active user"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    return current_user

# =====================================================
# PERMISSION CHECKER FACTORY
# =====================================================

def require_permission(*permissions: str):
    """
    Dependency factory to require specific permissions.
    
    Usage:
        @router.get("/users", dependencies=[Depends(require_permission("user.view"))])
        async def get_users(): ...
    """
    async def permission_checker(
        current_user: CurrentUser = Depends(get_current_active_user)
    ) -> CurrentUser:
        if current_user.is_super_admin():
            return current_user

        missing = [p for p in permissions if not current_user.has_permission(p)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {', '.join(missing)}"
            )
        return current_user

    return permission_checker

def require_role(*roles: str):
    """
    Dependency factory to require specific roles.
    
    Usage:
        @router.get("/admin", dependencies=[Depends(require_role("super_admin", "manager"))])
        async def admin_only(): ...
    """
    async def role_checker(
        current_user: CurrentUser = Depends(get_current_active_user)
    ) -> CurrentUser:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access restricted. Allowed roles: {', '.join(roles)}"
            )
        return current_user

    return role_checker

def require_any_role(*roles: str):
    """Require any of the given roles"""
    async def role_checker(
        current_user: CurrentUser = Depends(get_current_active_user)
    ) -> CurrentUser:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied."
            )
        return current_user
    return role_checker

# =====================================================
# COMMON ROLE DEPENDENCIES (Reusable shortcuts)
# =====================================================

# Super Admin only
require_super_admin = require_role("super_admin")

# Admin or Manager
require_admin_or_manager = require_any_role("super_admin", "manager")

# Kitchen staff
require_kitchen = require_any_role("super_admin", "manager", "kitchen")

# Cashier staff
require_cashier = require_any_role("super_admin", "manager", "cashier")

# Waiter staff
require_waiter = require_any_role("super_admin", "manager", "waiter")

# All authenticated staff
require_authenticated = get_current_active_user

# =====================================================
# RESOURCE OWNERSHIP CHECKS
# =====================================================

def check_branch_access(user: CurrentUser, resource_branch_id: str) -> bool:
    """
    Check if a user has access to a resource in a given branch.
    Super admins have access to all branches.
    Others only have access to their own branch.
    """
    if user.is_super_admin():
        return True
    return user.branch_id == resource_branch_id

def check_waiter_table_access(user: CurrentUser, waiter_id: Optional[str]) -> bool:
    """
    Waiters can only access tables assigned to them.
    Admins and managers have access to all tables.
    """
    if user.role in ("super_admin", "manager"):
        return True
    if user.is_waiter():
        return str(user.id) == str(waiter_id)
    return False

def check_order_access(
    user: CurrentUser,
    order_waiter_id: Optional[str],
    order_branch_id: str
) -> bool:
    """
    Check order access based on role.
    - Super Admin: all orders
    - Manager: all orders in their branch
    - Waiter: only their own orders
    - Kitchen/Cashier: all orders in their branch
    """
    if user.is_super_admin():
        return True
    if not check_branch_access(user, order_branch_id):
        return False
    if user.is_waiter():
        return str(user.id) == str(order_waiter_id)
    return True

# =====================================================
# AUDIT LOG HELPER
# =====================================================

async def log_user_action(
    user: CurrentUser,
    action: str,
    entity_type: str,
    entity_id: Optional[str],
    old_values: Optional[dict] = None,
    new_values: Optional[dict] = None,
    ip_address: Optional[str] = None,
    request: Optional[Request] = None,
    status: str = "success",
    error_message: Optional[str] = None,
):
    """Log a user action to the audit log"""
    if request and not ip_address:
        ip_address = request.client.host if request.client else None

    log_entry = {
        "user_id": user.id,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "old_values": old_values,
        "new_values": new_values,
        "ip_address": ip_address,
        "user_agent": request.headers.get("user-agent") if request else None,
        "status": status,
        "error_message": error_message,
    }

    logger.info(f"AUDIT: {user.username} performed '{action}' on {entity_type}:{entity_id} [{status}]")
    return log_entry
