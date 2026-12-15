// lib/config/router.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'constants.dart';
import '../providers/auth_provider.dart';
import '../screens/login_screen.dart';
import '../screens/dashboard_screen.dart';
import '../screens/tables_screen.dart';
import '../screens/orders_screen.dart';
import '../screens/kitchen_screen.dart';
import '../screens/cashier_screen.dart';
import '../screens/inventory_screen.dart';
import '../screens/menu_reports_profile_settings_screens.dart';

/// Bridges Riverpod's authProvider changes into a Listenable that
/// GoRouter can observe to re-run its redirect logic whenever auth
/// state changes (login/logout), without rebuilding the whole router.
class AuthChangeNotifier extends ChangeNotifier {
  AuthChangeNotifier(Ref ref) {
    ref.listen(authProvider, (_, __) => notifyListeners());
  }
}

final authChangeNotifierProvider = Provider<AuthChangeNotifier>((ref) {
  return AuthChangeNotifier(ref);
});

/// Builds the app's GoRouter. Call once via a Provider so the same
/// instance persists across rebuilds; redirect always reads the
/// live auth state from [ref] at navigation time.
GoRouter buildRouter(Ref ref) {
  return GoRouter(
    initialLocation: AppRoutes.login,
    refreshListenable: ref.watch(authChangeNotifierProvider),
    redirect: (context, state) {
      final auth = ref.read(authProvider);
      final isLoggedIn = auth.isAuthenticated;
      final isLoginPage = state.matchedLocation == AppRoutes.login;

      if (!isLoggedIn && !isLoginPage) return AppRoutes.login;
      if (isLoggedIn && isLoginPage) return AppRoutes.dashboard;
      return null;
    },
    routes: [
      GoRoute(path: AppRoutes.login, builder: (_, __) => const LoginScreen()),
      GoRoute(
          path: AppRoutes.dashboard, builder: (_, __) => const DashboardScreen()),
      GoRoute(path: AppRoutes.tables, builder: (_, __) => const TablesScreen()),
      GoRoute(path: AppRoutes.orders, builder: (_, __) => const OrdersScreen()),
      GoRoute(
        path: AppRoutes.orderNew,
        builder: (context, state) => NewOrderScreen(
          tableId: state.uri.queryParameters['tableId'],
        ),
      ),
      GoRoute(
        path: AppRoutes.orderDetail,
        builder: (context, state) =>
            OrderDetailScreen(orderId: state.pathParameters['id']!),
      ),
      GoRoute(path: AppRoutes.kitchen, builder: (_, __) => const KitchenScreen()),
      GoRoute(path: AppRoutes.cashier, builder: (_, __) => const CashierScreen()),
      GoRoute(
          path: AppRoutes.inventory, builder: (_, __) => const InventoryScreen()),
      GoRoute(path: AppRoutes.menu, builder: (_, __) => const MenuScreen()),
      GoRoute(path: AppRoutes.reports, builder: (_, __) => const ReportsScreen()),
      GoRoute(path: AppRoutes.profile, builder: (_, __) => const ProfileScreen()),
      GoRoute(path: AppRoutes.settings, builder: (_, __) => const SettingsScreen()),
    ],
  );
}

/// Single app-wide router instance, built once via Riverpod so it
/// survives widget rebuilds and reacts to auth changes via
/// [authChangeNotifierProvider].
final routerProvider = Provider<GoRouter>((ref) => buildRouter(ref));
