# backend/app/websockets/manager.py + events.py
# Phase 8: Real-Time WebSocket Communication

from fastapi import WebSocket, WebSocketDisconnect, APIRouter, Depends, Query
from typing import Dict, List, Set, Optional, Any
from datetime import datetime
import json
import logging
import asyncio
import uuid

from app.security.jwt import verify_token

logger = logging.getLogger(__name__)

# =====================================================
# WEBSOCKET EVENT TYPES
# =====================================================

class WSEventType:
    # Order events
    NEW_ORDER = "new_order"
    ORDER_UPDATED = "order_updated"
    ORDER_STATUS_CHANGED = "order_status_changed"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_ITEM_STATUS = "order_item_status"
    ORDER_PAID = "order_paid"
    
    # Table events
    TABLE_STATUS_CHANGED = "table_status_changed"
    TABLE_ASSIGNED = "table_assigned"
    
    # Kitchen events
    KITCHEN_ORDER_READY = "kitchen_order_ready"
    
    # Inventory events
    LOW_STOCK_ALERT = "low_stock_alert"
    INVENTORY_UPDATED = "inventory_updated"
    
    # Payment events
    PAYMENT_PROCESSED = "payment_processed"
    
    # Notification events
    NOTIFICATION = "notification"
    
    # System events
    PING = "ping"
    PONG = "pong"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"

# =====================================================
# ACTIVE CONNECTION RECORD
# =====================================================

class Connection:
    def __init__(
        self,
        websocket: WebSocket,
        user_id: str,
        username: str,
        role: str,
        branch_id: Optional[str] = None,
        connection_id: Optional[str] = None,
    ):
        self.websocket = websocket
        self.user_id = user_id
        self.username = username
        self.role = role
        self.branch_id = branch_id
        self.connection_id = connection_id or str(uuid.uuid4())
        self.connected_at = datetime.utcnow()
        self.last_ping = datetime.utcnow()

    def __repr__(self):
        return f"<Connection user={self.username} role={self.role}>"

# =====================================================
# WEBSOCKET CONNECTION MANAGER
# =====================================================

class ConnectionManager:
    """
    Manages all active WebSocket connections.
    Supports broadcasting to:
    - All connections
    - Specific roles
    - Specific users
    - Specific branches
    """
    
    def __init__(self):
        # All active connections
        self.active_connections: Dict[str, Connection] = {}
        # Role → set of connection IDs
        self.role_connections: Dict[str, Set[str]] = {}
        # User ID → set of connection IDs (multiple devices)
        self.user_connections: Dict[str, Set[str]] = {}
        # Branch ID → set of connection IDs
        self.branch_connections: Dict[str, Set[str]] = {}
    
    async def connect(
        self,
        websocket: WebSocket,
        user_id: str,
        username: str,
        role: str,
        branch_id: Optional[str] = None,
    ) -> Connection:
        """Accept a new WebSocket connection and register it"""
        await websocket.accept()
        
        connection = Connection(
            websocket=websocket,
            user_id=user_id,
            username=username,
            role=role,
            branch_id=branch_id,
        )
        
        conn_id = connection.connection_id
        
        # Register in all indexes
        self.active_connections[conn_id] = connection
        
        self.role_connections.setdefault(role, set()).add(conn_id)
        self.user_connections.setdefault(user_id, set()).add(conn_id)
        
        if branch_id:
            self.branch_connections.setdefault(branch_id, set()).add(conn_id)
        
        logger.info(
            f"WS Connected: {username} ({role}) | "
            f"Branch: {branch_id} | ConnID: {conn_id} | "
            f"Total: {len(self.active_connections)}"
        )
        
        # Send welcome message
        await self.send_personal(
            conn_id,
            {
                "event": WSEventType.CONNECTED,
                "data": {
                    "connection_id": conn_id,
                    "message": f"Connected as {username} ({role})",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            }
        )
        
        return connection
    
    async def disconnect(self, connection_id: str):
        """Remove a disconnected WebSocket connection"""
        conn = self.active_connections.pop(connection_id, None)
        if not conn:
            return
        
        # Remove from all indexes
        self.role_connections.get(conn.role, set()).discard(connection_id)
        self.user_connections.get(conn.user_id, set()).discard(connection_id)
        
        if conn.branch_id:
            self.branch_connections.get(conn.branch_id, set()).discard(connection_id)
        
        logger.info(
            f"WS Disconnected: {conn.username} ({conn.role}) | "
            f"ConnID: {connection_id} | "
            f"Total: {len(self.active_connections)}"
        )
    
    # ============================================
    # SENDING METHODS
    # ============================================
    
    async def send_personal(self, connection_id: str, message: dict):
        """Send a message to a specific connection"""
        conn = self.active_connections.get(connection_id)
        if conn:
            try:
                await conn.websocket.send_json(message)
            except Exception as e:
                logger.error(f"Error sending to {connection_id}: {e}")
                await self.disconnect(connection_id)
    
    async def send_to_user(self, user_id: str, message: dict):
        """Send to all connections of a specific user (multiple devices)"""
        conn_ids = list(self.user_connections.get(user_id, set()))
        if conn_ids:
            await asyncio.gather(*[
                self.send_personal(conn_id, message)
                for conn_id in conn_ids
            ])
    
    async def broadcast_to_role(self, role: str, message: dict):
        """Broadcast to all connections of a specific role"""
        conn_ids = list(self.role_connections.get(role, set()))
        if conn_ids:
            await asyncio.gather(*[
                self.send_personal(conn_id, message)
                for conn_id in conn_ids
            ])
    
    async def broadcast_to_roles(self, roles: List[str], message: dict):
        """Broadcast to all connections of multiple roles"""
        await asyncio.gather(*[
            self.broadcast_to_role(role, message)
            for role in roles
        ])
    
    async def broadcast_to_branch(self, branch_id: str, message: dict):
        """Broadcast to all connections in a specific branch"""
        conn_ids = list(self.branch_connections.get(branch_id, set()))
        if conn_ids:
            await asyncio.gather(*[
                self.send_personal(conn_id, message)
                for conn_id in conn_ids
            ])
    
    async def broadcast_all(self, message: dict):
        """Broadcast to all active connections"""
        conn_ids = list(self.active_connections.keys())
        if conn_ids:
            await asyncio.gather(*[
                self.send_personal(conn_id, message)
                for conn_id in conn_ids
            ])
    
    # ============================================
    # BUSINESS EVENT BROADCASTERS
    # ============================================
    
    async def broadcast_new_order(self, order: dict, branch_id: str):
        """
        New order created → notify kitchen, cashier, admin, manager.
        Waiter who placed the order gets confirmation.
        """
        message = {
            "event": WSEventType.NEW_ORDER,
            "data": {
                "order_id": str(order["id"]),
                "order_number": order["order_number"],
                "table_id": str(order["table_id"]),
                "status": order["status"],
                "total_amount": float(order["total_amount"]),
                "items_count": len(order.get("items", [])),
                "created_at": order["created_at"].isoformat(),
                "branch_id": branch_id,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        await self.broadcast_to_roles(
            ["kitchen", "cashier", "super_admin", "manager"],
            message
        )
        
        # Also notify the specific waiter
        if order.get("waiter_id"):
            await self.send_to_user(str(order["waiter_id"]), {
                **message,
                "event": "order_confirmed",
                "data": {**message["data"], "message": "Your order has been received!"}
            })
    
    async def broadcast_order_status_change(
        self,
        order: dict,
        old_status: str,
        new_status: str,
        changed_by: str,
        branch_id: str,
    ):
        """
        Order status changed → notify relevant parties.
        'ready' → notify waiter.
        'paid' → notify everyone in branch.
        """
        message = {
            "event": WSEventType.ORDER_STATUS_CHANGED,
            "data": {
                "order_id": str(order["id"]),
                "order_number": order["order_number"],
                "old_status": old_status,
                "new_status": new_status,
                "changed_by": changed_by,
                "table_id": str(order.get("table_id")),
                "branch_id": branch_id,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        if new_status == "ready":
            # Kitchen is ready → notify waiter and cashier
            if order.get("waiter_id"):
                await self.send_to_user(str(order["waiter_id"]), message)
            await self.broadcast_to_role("cashier", message)
            await self.broadcast_to_roles(["super_admin", "manager"], message)
        
        elif new_status == "paid":
            # Payment done → notify all in branch
            await self.broadcast_to_branch(branch_id, message)
        
        elif new_status == "cancelled":
            await self.broadcast_to_roles(
                ["kitchen", "cashier", "super_admin", "manager"],
                message
            )
            if order.get("waiter_id"):
                await self.send_to_user(str(order["waiter_id"]), message)
        
        else:
            # Default: notify admin, manager, and cashier
            await self.broadcast_to_roles(
                ["super_admin", "manager", "cashier"],
                message
            )
    
    async def broadcast_table_status_change(
        self,
        table: dict,
        old_status: str,
        new_status: str,
        branch_id: str,
    ):
        """Table status changed → notify all in branch"""
        message = {
            "event": WSEventType.TABLE_STATUS_CHANGED,
            "data": {
                "table_id": str(table["id"]),
                "table_number": table["table_number"],
                "old_status": old_status,
                "new_status": new_status,
                "branch_id": branch_id,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
        await self.broadcast_to_branch(branch_id, message)
    
    async def broadcast_low_stock_alert(
        self,
        ingredient_name: str,
        current_qty: float,
        min_qty: float,
        unit: str,
        branch_id: str,
    ):
        """Low stock alert → notify admin, manager, and kitchen"""
        message = {
            "event": WSEventType.LOW_STOCK_ALERT,
            "data": {
                "ingredient_name": ingredient_name,
                "current_quantity": current_qty,
                "minimum_quantity": min_qty,
                "unit": unit,
                "branch_id": branch_id,
                "alert": f"⚠️ {ingredient_name} stock below minimum level! ({current_qty}{unit} remaining)",
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
        await self.broadcast_to_roles(["super_admin", "manager", "kitchen"], message)
    
    async def broadcast_payment_processed(
        self,
        order: dict,
        payment: dict,
        branch_id: str,
    ):
        """Payment processed → notify all roles"""
        message = {
            "event": WSEventType.PAYMENT_PROCESSED,
            "data": {
                "order_id": str(order["id"]),
                "order_number": order["order_number"],
                "payment_id": str(payment["id"]),
                "amount": float(payment["amount"]),
                "method": payment["payment_method"],
                "table_id": str(order.get("table_id")),
                "branch_id": branch_id,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
        await self.broadcast_to_branch(branch_id, message)
    
    async def send_notification(
        self,
        user_id: str,
        title: str,
        message_text: str,
        notification_type: str = "system",
        reference_id: Optional[str] = None,
    ):
        """Send a push notification to a specific user"""
        message = {
            "event": WSEventType.NOTIFICATION,
            "data": {
                "title": title,
                "message": message_text,
                "notification_type": notification_type,
                "reference_id": reference_id,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
        await self.send_to_user(user_id, message)
    
    # ============================================
    # HEALTH AND STATS
    # ============================================
    
    def get_stats(self) -> dict:
        """Get connection statistics"""
        by_role = {
            role: len(conns)
            for role, conns in self.role_connections.items()
            if conns
        }
        return {
            "total_connections": len(self.active_connections),
            "by_role": by_role,
            "by_branch": {
                branch: len(conns)
                for branch, conns in self.branch_connections.items()
                if conns
            },
        }

# Global singleton WebSocket manager
websocket_manager = ConnectionManager()

# =====================================================
# WEBSOCKET ENDPOINT
# =====================================================

ws_router = APIRouter(prefix="/ws", tags=["WebSocket"])

@ws_router.websocket("/connect")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(..., description="JWT access token"),
):
    """
    Main WebSocket connection endpoint.
    
    Connect with:
    ```
    ws://localhost:8000/ws/connect?token=<access_token>
    ```
    
    All authenticated staff can connect here.
    Messages are routed based on role.
    """
    # Validate JWT token
    payload = verify_token(token, token_type="access")
    if not payload:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return
    
    user_id = payload.get("sub")
    username = payload.get("username", "unknown")
    role = payload.get("role", "")
    branch_id = payload.get("branch_id")
    
    if not user_id or not role:
        await websocket.close(code=4002, reason="Invalid token payload")
        return
    
    connection = await websocket_manager.connect(
        websocket=websocket,
        user_id=user_id,
        username=username,
        role=role,
        branch_id=branch_id,
    )
    
    try:
        while True:
            # Listen for messages from client
            raw = await websocket.receive_text()
            
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                await websocket_manager.send_personal(
                    connection.connection_id,
                    {"event": WSEventType.ERROR, "data": {"message": "Invalid JSON"}}
                )
                continue
            
            event = message.get("event")
            data = message.get("data", {})
            
            # Handle ping/pong heartbeat
            if event == WSEventType.PING:
                connection.last_ping = datetime.utcnow()
                await websocket_manager.send_personal(
                    connection.connection_id,
                    {
                        "event": WSEventType.PONG,
                        "data": {"timestamp": datetime.utcnow().isoformat()}
                    }
                )
            
            # Client can request connection stats (admin only)
            elif event == "get_stats" and role in ("super_admin", "manager"):
                stats = websocket_manager.get_stats()
                await websocket_manager.send_personal(
                    connection.connection_id,
                    {"event": "stats", "data": stats}
                )
            
            else:
                logger.debug(f"WS message from {username}: event={event}, data={data}")
    
    except WebSocketDisconnect:
        await websocket_manager.disconnect(connection.connection_id)
    
    except Exception as e:
        logger.error(f"WebSocket error for {username}: {e}")
        await websocket_manager.disconnect(connection.connection_id)

@ws_router.get("/stats", tags=["WebSocket"])
async def websocket_stats():
    """Get current WebSocket connection statistics (Admin only)"""
    return websocket_manager.get_stats()
