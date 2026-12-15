// lib/providers/auth_provider.dart

import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../config/constants.dart';
import '../models/user.dart';
import '../services/api_service.dart';
import '../services/websocket_service.dart';
import '../services/offline_storage_service.dart';

// ===================== SERVICE PROVIDERS =====================

final apiServiceProvider = Provider<ApiService>((ref) => ApiService());

final wsServiceProvider = Provider<WebSocketService>((ref) {
  final service = WebSocketService();
  ref.onDispose(service.dispose);
  return service;
});

final offlineStorageProvider = Provider<OfflineStorageService>((ref) {
  return OfflineStorageService();
});

// ===================== AUTH STATE =====================

class AuthState {
  final User? user;
  final String? accessToken;
  final bool isLoading;
  final String? error;

  const AuthState({
    this.user,
    this.accessToken,
    this.isLoading = false,
    this.error,
  });

  bool get isAuthenticated => user != null && accessToken != null;

  AuthState copyWith({
    User? user,
    String? accessToken,
    bool? isLoading,
    String? error,
  }) {
    return AuthState(
      user: user ?? this.user,
      accessToken: accessToken ?? this.accessToken,
      isLoading: isLoading ?? this.isLoading,
      error: error,
    );
  }
}

class AuthNotifier extends StateNotifier<AuthState> {
  final ApiService _api;
  final WebSocketService _ws;

  AuthNotifier(this._api, this._ws) : super(const AuthState());

  Future<bool> login(String username, String password) async {
    state = const AuthState(isLoading: true);
    try {
      final data = await _api.login(username, password);
      final user = User.fromJson(data['user'] as Map<String, dynamic>);
      state = AuthState(user: user, accessToken: data['access_token'] as String);
      await _ws.connect();
      return true;
    } catch (e) {
      state = AuthState(error: _friendlyError(e));
      return false;
    }
  }

  Future<void> restoreSession() async {
    final token = await _api.accessToken;
    if (token == null) return;
    try {
      final meData = await _api.getMe();
      final user = User.fromJson(meData);
      state = AuthState(user: user, accessToken: token);
      await _ws.connect();
    } catch (_) {
      state = const AuthState();
    }
  }

  Future<void> logout() async {
    _ws.disconnect();
    final refreshToken = await _api.refreshTokenValue ?? '';
    await _api.logout(refreshToken);
    state = const AuthState();
  }

  bool hasPermission(String permission) {
    final role = state.user?.role;
    if (role == null) return false;
    return RolePermissions.has(role, permission);
  }

  String _friendlyError(Object e) {
    final msg = e.toString();
    if (msg.contains('401')) return 'Invalid username or password';
    if (msg.contains('403')) return 'Account is deactivated';
    if (msg.contains('SocketException') || msg.contains('timeout')) {
      return 'Cannot reach server. Check your connection.';
    }
    return 'Login failed. Please try again.';
  }
}

final authProvider = StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  return AuthNotifier(ref.read(apiServiceProvider), ref.read(wsServiceProvider));
});

// ===================== WEBSOCKET STREAM =====================

final wsMessagesProvider = StreamProvider<Map<String, dynamic>>((ref) {
  return ref.read(wsServiceProvider).messages;
});

final wsConnectionStateProvider = StreamProvider<WSConnectionState>((ref) {
  return ref.read(wsServiceProvider).connectionState;
});

// ===================== NOTIFICATIONS =====================

final unreadNotificationsProvider = StateProvider<int>((ref) => 0);
