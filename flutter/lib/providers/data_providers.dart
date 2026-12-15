// lib/providers/data_providers.dart

import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/restaurant_table.dart';
import '../models/order.dart';
import '../models/menu_item.dart';
import '../models/ingredient.dart';
import 'auth_provider.dart';

/// All tables for the current branch. Auto-disposed so it
/// refetches fresh data whenever a screen using it remounts;
/// real-time updates are pushed via wsMessagesProvider listeners
/// in the consuming widgets, which call ref.invalidate(...).
final tablesProvider =
    FutureProvider.autoDispose<List<RestaurantTable>>((ref) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getTables();
  return data
      .map((j) => RestaurantTable.fromJson(j as Map<String, dynamic>))
      .toList();
});

/// Orders filtered by status. Pass null for all orders.
final ordersProvider = FutureProvider.autoDispose
    .family<List<Order>, String?>((ref, status) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getOrders(status: status);
  return data.map((j) => Order.fromJson(j as Map<String, dynamic>)).toList();
});

/// Single order by id, used on order detail screens.
final orderDetailProvider =
    FutureProvider.autoDispose.family<Order, String>((ref, orderId) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getOrder(orderId);
  return Order.fromJson(data);
});

/// Active kitchen queue: pending/confirmed/preparing/ready orders.
final kitchenOrdersProvider =
    FutureProvider.autoDispose<List<Order>>((ref) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getKitchenOrders();
  return data.map((j) => Order.fromJson(j as Map<String, dynamic>)).toList();
});

/// Orders ready for the cashier to bill (status == served).
final cashierQueueProvider =
    FutureProvider.autoDispose<List<Order>>((ref) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getOrders(status: 'served');
  return data.map((j) => Order.fromJson(j as Map<String, dynamic>)).toList();
});

final menuItemsProvider =
    FutureProvider.autoDispose<List<MenuItem>>((ref) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getMenuItems();
  return data.map((j) => MenuItem.fromJson(j as Map<String, dynamic>)).toList();
});

final menuCategoriesProvider =
    FutureProvider.autoDispose<List<MenuCategory>>((ref) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getMenuCategories();
  return data
      .map((j) => MenuCategory.fromJson(j as Map<String, dynamic>))
      .toList();
});

final inventoryProvider =
    FutureProvider.autoDispose<List<Ingredient>>((ref) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getIngredients();
  return data
      .map((j) => Ingredient.fromJson(j as Map<String, dynamic>))
      .toList();
});

final lowStockProvider =
    FutureProvider.autoDispose<List<Ingredient>>((ref) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getLowStockAlerts();
  return data
      .map((j) => Ingredient.fromJson(j as Map<String, dynamic>))
      .toList();
});
