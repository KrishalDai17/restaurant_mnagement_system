// lib/models/order.dart
import 'package:freezed_annotation/freezed_annotation.dart';
import 'user.dart';
import 'restaurant_table.dart';
import 'menu_item.dart';

part 'order.freezed.dart';
part 'order.g.dart';

@freezed
class OrderItem with _$OrderItem {
  const factory OrderItem({
    required String id,
    required String menuItemId,
    MenuItem? menuItem,
    required int quantity,
    required double unitPrice,
    required double totalPrice,
    String? remarks,
    String? specialInstructions,
    required String status,
    required DateTime createdAt,
    required DateTime updatedAt,
  }) = _OrderItem;

  factory OrderItem.fromJson(Map<String, dynamic> json) =>
      _$OrderItemFromJson(json);
}

@freezed
class Order with _$Order {
  const factory Order({
    required String id,
    required String branchId,
    required String tableId,
    RestaurantTable? table,
    String? waiterId,
    User? waiter,
    required String orderNumber,
    required String status,
    int? guestCount,
    required double subtotal,
    required double taxAmount,
    required double discountAmount,
    required double totalAmount,
    String? notes,
    required List<OrderItem> items,
    required DateTime createdAt,
    required DateTime updatedAt,
  }) = _Order;

  factory Order.fromJson(Map<String, dynamic> json) => _$OrderFromJson(json);
}
