// lib/config/constants.dart

class AppConstants {
  static const String appName = 'RestaurantMS';
  static const String baseUrl = 'http://localhost:8000/api/v1';
  static const String wsUrl = 'ws://localhost:8000/ws/connect';
  static const double taxRate = 0.13;
  static const String currencySymbol = 'Rs';

  static const Duration accessTokenExpiry = Duration(minutes: 30);
  static const Duration refreshTokenExpiry = Duration(days: 7);
  static const Duration wsReconnectDelay = Duration(seconds: 3);
  static const int wsMaxRetries = 5;
}

class AppRoutes {
  static const String splash = '/';
  static const String login = '/login';
  static const String dashboard = '/dashboard';
  static const String tables = '/tables';
  static const String orders = '/orders';
  static const String orderNew = '/orders/new';
  static const String orderDetail = '/orders/:id';
  static const String kitchen = '/kitchen';
  static const String cashier = '/cashier';
  static const String inventory = '/inventory';
  static const String menu = '/menu';
  static const String reports = '/reports';
  static const String profile = '/profile';
  static const String settings = '/settings';
}

class UserRoles {
  static const String superAdmin = 'super_admin';
  static const String manager = 'manager';
  static const String waiter = 'waiter';
  static const String kitchen = 'kitchen';
  static const String cashier = 'cashier';
}

class OrderStatus {
  static const String pending = 'pending';
  static const String confirmed = 'confirmed';
  static const String preparing = 'preparing';
  static const String ready = 'ready';
  static const String served = 'served';
  static const String paid = 'paid';
  static const String cancelled = 'cancelled';
}

class TableStatus {
  static const String available = 'available';
  static const String occupied = 'occupied';
  static const String reserved = 'reserved';
  static const String cleaning = 'cleaning';
}

class WSEvents {
  static const String newOrder = 'new_order';
  static const String orderStatusChanged = 'order_status_changed';
  static const String orderItemStatus = 'order_item_status';
  static const String tableStatusChanged = 'table_status_changed';
  static const String lowStockAlert = 'low_stock_alert';
  static const String paymentProcessed = 'payment_processed';
  static const String notification = 'notification';
  static const String ping = 'ping';
  static const String pong = 'pong';
  static const String connected = 'connected';
}

/// Role → allowed permission codes (mirrors backend ROLE_PERMISSIONS)
class RolePermissions {
  static const Map<String, List<String>> map = {
    UserRoles.superAdmin: ['*'],
    UserRoles.manager: [
      'order.view', 'order.edit', 'order.cancel',
      'inventory.view', 'inventory.edit',
      'reports.view', 'reports.export',
      'menu.view', 'menu.create', 'menu.edit',
      'table.view', 'table.edit', 'table.assign',
    ],
    UserRoles.waiter: [
      'order.create', 'order.edit', 'order.view',
      'menu.view', 'table.view',
    ],
    UserRoles.kitchen: [
      'kitchen.view', 'kitchen.update_status',
      'order.view', 'menu.view', 'inventory.view',
    ],
    UserRoles.cashier: [
      'cashier.process_payment', 'cashier.view_bills',
      'order.view', 'menu.view', 'reports.view',
    ],
  };

  static bool has(String role, String permission) {
    final perms = map[role] ?? const [];
    return perms.contains('*') || perms.contains(permission);
  }
}
