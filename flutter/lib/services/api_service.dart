// lib/services/api_service.dart

import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../config/constants.dart';

/// Central HTTP client for the Restaurant Management backend.
/// Handles JWT attachment, automatic refresh-on-401, and all
/// REST endpoints used across the app.
class ApiService {
  late final Dio _dio;
  final _storage = const FlutterSecureStorage();

  ApiService() {
    _dio = Dio(BaseOptions(
      baseUrl: AppConstants.baseUrl,
      connectTimeout: const Duration(seconds: 30),
      receiveTimeout: const Duration(seconds: 30),
      headers: {'Content-Type': 'application/json'},
    ));

    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        final token = await _storage.read(key: 'access_token');
        if (token != null) {
          options.headers['Authorization'] = 'Bearer $token';
        }
        return handler.next(options);
      },
      onError: (error, handler) async {
        if (error.response?.statusCode == 401) {
          final refreshed = await _refreshToken();
          if (refreshed) {
            final token = await _storage.read(key: 'access_token');
            error.requestOptions.headers['Authorization'] = 'Bearer $token';
            try {
              final retryResponse = await _dio.fetch(error.requestOptions);
              return handler.resolve(retryResponse);
            } catch (_) {
              return handler.next(error);
            }
          }
        }
        return handler.next(error);
      },
    ));
  }

  Future<bool> _refreshToken() async {
    try {
      final refreshToken = await _storage.read(key: 'refresh_token');
      if (refreshToken == null) return false;
      final response = await _dio
          .post('/auth/refresh', data: {'refresh_token': refreshToken});
      await _storage.write(
          key: 'access_token', value: response.data['access_token']);
      return true;
    } catch (_) {
      await _storage.deleteAll();
      return false;
    }
  }

  Future<String?> get accessToken => _storage.read(key: 'access_token');
  Future<String?> get refreshTokenValue => _storage.read(key: 'refresh_token');

  // ===================== AUTH =====================

  Future<Map<String, dynamic>> login(String username, String password) async {
    final res = await _dio.post('/auth/login',
        data: {'username': username, 'password': password});
    await _storage.write(key: 'access_token', value: res.data['access_token']);
    await _storage.write(
        key: 'refresh_token', value: res.data['refresh_token']);
    return res.data;
  }

  Future<void> logout(String refreshToken) async {
    try {
      await _dio.post('/auth/logout', data: {'refresh_token': refreshToken});
    } finally {
      await _storage.deleteAll();
    }
  }

  Future<Map<String, dynamic>> getMe() async {
    final res = await _dio.get('/auth/me');
    return res.data;
  }

  Future<Map<String, dynamic>> getMyPermissions() async {
    final res = await _dio.get('/auth/permissions');
    return res.data;
  }

  Future<void> changePassword(
      String oldPassword, String newPassword, String confirmPassword) async {
    await _dio.post('/auth/change-password', data: {
      'old_password': oldPassword,
      'new_password': newPassword,
      'confirm_password': confirmPassword,
    });
  }

  // ===================== TABLES =====================

  Future<List<dynamic>> getTables({String? branchId, String? status}) async {
    final res = await _dio.get('/tables', queryParameters: {
      if (branchId != null) 'branch_id': branchId,
      if (status != null) 'status': status,
    });
    return res.data as List<dynamic>;
  }

  Future<Map<String, dynamic>> getTable(String id) async {
    final res = await _dio.get('/tables/$id');
    return res.data;
  }

  Future<Map<String, dynamic>> createTable(Map<String, dynamic> data) async {
    final res = await _dio.post('/tables', data: data);
    return res.data;
  }

  Future<Map<String, dynamic>> updateTable(
      String id, Map<String, dynamic> data) async {
    final res = await _dio.patch('/tables/$id', data: data);
    return res.data;
  }

  Future<void> deleteTable(String id) async {
    await _dio.delete('/tables/$id');
  }

  // ===================== ORDERS =====================

  Future<List<dynamic>> getOrders({
    String? status,
    String? branchId,
    String? tableId,
    int page = 1,
    int size = 20,
  }) async {
    final res = await _dio.get('/orders', queryParameters: {
      if (status != null) 'status': status,
      if (branchId != null) 'branch_id': branchId,
      if (tableId != null) 'table_id': tableId,
      'page': page,
      'size': size,
    });
    return res.data as List<dynamic>;
  }

  Future<Map<String, dynamic>> createOrder(Map<String, dynamic> data) async {
    final res = await _dio.post('/orders', data: data);
    return res.data;
  }

  Future<Map<String, dynamic>> getOrder(String id) async {
    final res = await _dio.get('/orders/$id');
    return res.data;
  }

  Future<Map<String, dynamic>> updateOrderStatus(
      String id, String status) async {
    final res = await _dio.patch('/orders/$id/status', data: {'status': status});
    return res.data;
  }

  Future<Map<String, dynamic>> addOrderItems(
      String id, List<Map<String, dynamic>> items) async {
    final res = await _dio.post('/orders/$id/items', data: {'items': items});
    return res.data;
  }

  // ===================== KITCHEN =====================

  Future<List<dynamic>> getKitchenOrders({String? branchId}) async {
    final res = await _dio.get('/kitchen/orders', queryParameters: {
      if (branchId != null) 'branch_id': branchId,
    });
    return res.data as List<dynamic>;
  }

  Future<void> updateKitchenOrderStatus(String orderId, String status) async {
    await _dio.patch('/kitchen/orders/$orderId/status', data: {'status': status});
  }

  Future<void> updateItemStatus(
      String orderId, String itemId, String status) async {
    await _dio.patch(
      '/kitchen/orders/$orderId/items/$itemId/status',
      data: {'status': status},
    );
  }

  // ===================== CASHIER =====================

  Future<Map<String, dynamic>> getBill(String orderId) async {
    final res = await _dio.get('/cashier/orders/$orderId/bill');
    return res.data;
  }

  Future<Map<String, dynamic>> processPayment(
      Map<String, dynamic> data) async {
    final res = await _dio.post('/cashier/payments', data: data);
    return res.data;
  }

  Future<List<dynamic>> getPayments() async {
    final res = await _dio.get('/cashier/payments');
    return res.data as List<dynamic>;
  }

  /// Downloads the invoice PDF bytes for a paid order.
  Future<List<int>> getInvoicePdf(String orderId) async {
    final res = await _dio.get(
      '/cashier/orders/$orderId/invoice',
      options: Options(responseType: ResponseType.bytes),
    );
    return res.data as List<int>;
  }

  // ===================== MENU =====================

  Future<List<dynamic>> getMenuItems(
      {String? branchId, String? categoryId}) async {
    final res = await _dio.get('/menu', queryParameters: {
      if (branchId != null) 'branch_id': branchId,
      if (categoryId != null) 'category_id': categoryId,
    });
    return res.data as List<dynamic>;
  }

  Future<List<dynamic>> getMenuCategories() async {
    final res = await _dio.get('/menu/categories');
    return res.data as List<dynamic>;
  }

  Future<Map<String, dynamic>> createMenuItem(Map<String, dynamic> data) async {
    final res = await _dio.post('/menu', data: data);
    return res.data;
  }

  Future<Map<String, dynamic>> updateMenuItem(
      String id, Map<String, dynamic> data) async {
    final res = await _dio.patch('/menu/$id', data: data);
    return res.data;
  }

  Future<void> deleteMenuItem(String id) async {
    await _dio.delete('/menu/$id');
  }

  // ===================== INVENTORY =====================

  Future<List<dynamic>> getIngredients(
      {String? branchId, bool? lowStockOnly}) async {
    final res = await _dio.get('/inventory/ingredients', queryParameters: {
      if (branchId != null) 'branch_id': branchId,
      if (lowStockOnly != null) 'low_stock_only': lowStockOnly,
    });
    return res.data as List<dynamic>;
  }

  Future<List<dynamic>> getLowStockAlerts({String? branchId}) async {
    final res =
        await _dio.get('/inventory/alerts/low-stock', queryParameters: {
      if (branchId != null) 'branch_id': branchId,
    });
    return res.data as List<dynamic>;
  }

  Future<Map<String, dynamic>> createIngredient(
      Map<String, dynamic> data) async {
    final res = await _dio.post('/inventory/ingredients', data: data);
    return res.data;
  }

  Future<Map<String, dynamic>> addInventoryTransaction(
      Map<String, dynamic> data) async {
    final res = await _dio.post('/inventory/transactions', data: data);
    return res.data;
  }

  Future<List<dynamic>> getInventoryTransactions(
      {String? ingredientId, String? branchId}) async {
    final res = await _dio.get('/inventory/transactions', queryParameters: {
      if (ingredientId != null) 'ingredient_id': ingredientId,
      if (branchId != null) 'branch_id': branchId,
    });
    return res.data as List<dynamic>;
  }

  // ===================== USERS =====================

  Future<List<dynamic>> getUsers() async {
    final res = await _dio.get('/users');
    return res.data as List<dynamic>;
  }

  Future<Map<String, dynamic>> createUser(Map<String, dynamic> data) async {
    final res = await _dio.post('/users', data: data);
    return res.data;
  }

  Future<Map<String, dynamic>> updateUser(
      String id, Map<String, dynamic> data) async {
    final res = await _dio.patch('/users/$id', data: data);
    return res.data;
  }

  Future<void> deleteUser(String id) async {
    await _dio.delete('/users/$id');
  }

  // ===================== REPORTS =====================

  Future<Map<String, dynamic>> getSalesReport(
      String startDate, String endDate, {String? branchId}) async {
    final res = await _dio.get('/reports/sales', queryParameters: {
      'start_date': startDate,
      'end_date': endDate,
      if (branchId != null) 'branch_id': branchId,
    });
    return res.data;
  }

  Future<List<dynamic>> getTopItemsReport() async {
    final res = await _dio.get('/reports/top-items');
    return res.data as List<dynamic>;
  }

  // ===================== AUDIT LOGS =====================

  Future<List<dynamic>> getAuditLogs({String? userId, String? action}) async {
    final res = await _dio.get('/audit-logs', queryParameters: {
      if (userId != null) 'user_id': userId,
      if (action != null) 'action': action,
    });
    return res.data as List<dynamic>;
  }
}
