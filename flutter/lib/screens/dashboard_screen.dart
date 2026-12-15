// lib/screens/dashboard_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../config/constants.dart';
import '../models/user.dart';
import '../providers/auth_provider.dart';
import '../providers/data_providers.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);
    final user = auth.user;

    if (user == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    // React to real-time WebSocket events by invalidating relevant caches.
    ref.listen(wsMessagesProvider, (_, next) {
      next.whenData((msg) {
        final event = msg['event'] as String?;
        if (event == WSEvents.newOrder || event == WSEvents.orderStatusChanged) {
          ref.invalidate(ordersProvider(null));
          ref.invalidate(ordersProvider('served'));
          ref.invalidate(kitchenOrdersProvider);
          ref.invalidate(cashierQueueProvider);
        }
        if (event == WSEvents.tableStatusChanged) {
          ref.invalidate(tablesProvider);
        }
        if (event == WSEvents.lowStockAlert) {
          ref.invalidate(inventoryProvider);
          ref.invalidate(lowStockProvider);
        }
        if (event == WSEvents.notification) {
          ref.read(unreadNotificationsProvider.notifier).state++;
        }
      });
    });

    return Scaffold(
      appBar: AppBar(
        title: const Text('Dashboard'),
        actions: [
          Consumer(builder: (ctx, r, _) {
            final count = r.watch(unreadNotificationsProvider);
            return Stack(
              children: [
                IconButton(
                  icon: const Icon(Icons.notifications),
                  onPressed: () {
                    r.read(unreadNotificationsProvider.notifier).state = 0;
                  },
                ),
                if (count > 0)
                  Positioned(
                    right: 6,
                    top: 6,
                    child: Container(
                      padding: const EdgeInsets.all(4),
                      decoration: const BoxDecoration(
                          color: Colors.red, shape: BoxShape.circle),
                      child: Text(
                        '$count',
                        style: const TextStyle(color: Colors.white, fontSize: 10),
                      ),
                    ),
                  ),
              ],
            );
          }),
          IconButton(
            icon: const Icon(Icons.logout),
            onPressed: () async {
              await ref.read(authProvider.notifier).logout();
              if (context.mounted) context.go(AppRoutes.login);
            },
          ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _WelcomeBanner(user: user),
            const SizedBox(height: 20),
            Expanded(child: _RoleDashboard(role: user.role)),
          ],
        ),
      ),
    );
  }
}

class _WelcomeBanner extends StatelessWidget {
  final User user;
  const _WelcomeBanner({required this.user});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        gradient: LinearGradient(
            colors: [Colors.blue.shade800, Colors.blue.shade500]),
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        children: [
          CircleAvatar(
            backgroundColor: Colors.white24,
            child: Text(
              user.username.isNotEmpty ? user.username[0].toUpperCase() : '?',
              style:
                  const TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
            ),
          ),
          const SizedBox(width: 12),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Welcome, ${user.fullName?.trim().isNotEmpty == true ? user.fullName : user.username}!',
                style: const TextStyle(
                    color: Colors.white, fontSize: 18, fontWeight: FontWeight.bold),
              ),
              Text(
                user.role.replaceAll('_', ' ').toUpperCase(),
                style: const TextStyle(color: Colors.white70, fontSize: 12),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _RoleDashboard extends StatelessWidget {
  final String role;
  const _RoleDashboard({required this.role});

  static const List<Map<String, dynamic>> _allItems = [
    {
      'title': 'Tables',
      'icon': Icons.table_restaurant,
      'route': AppRoutes.tables,
      'color': Colors.blue,
      'roles': ['super_admin', 'manager', 'waiter']
    },
    {
      'title': 'Orders',
      'icon': Icons.receipt_long,
      'route': AppRoutes.orders,
      'color': Colors.orange,
      'roles': ['super_admin', 'manager', 'waiter', 'cashier']
    },
    {
      'title': 'Kitchen',
      'icon': Icons.kitchen,
      'route': AppRoutes.kitchen,
      'color': Colors.red,
      'roles': ['super_admin', 'manager', 'kitchen']
    },
    {
      'title': 'Cashier',
      'icon': Icons.point_of_sale,
      'route': AppRoutes.cashier,
      'color': Colors.green,
      'roles': ['super_admin', 'manager', 'cashier']
    },
    {
      'title': 'Menu',
      'icon': Icons.menu_book,
      'route': AppRoutes.menu,
      'color': Colors.purple,
      'roles': ['super_admin', 'manager']
    },
    {
      'title': 'Inventory',
      'icon': Icons.inventory_2,
      'route': AppRoutes.inventory,
      'color': Colors.teal,
      'roles': ['super_admin', 'manager', 'kitchen']
    },
    {
      'title': 'Reports',
      'icon': Icons.bar_chart,
      'route': AppRoutes.reports,
      'color': Colors.indigo,
      'roles': ['super_admin', 'manager']
    },
    {
      'title': 'Settings',
      'icon': Icons.settings,
      'route': AppRoutes.settings,
      'color': Colors.grey,
      'roles': ['super_admin']
    },
  ];

  @override
  Widget build(BuildContext context) {
    final items =
        _allItems.where((m) => (m['roles'] as List).contains(role)).toList();

    return GridView.builder(
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 2,
        crossAxisSpacing: 12,
        mainAxisSpacing: 12,
        childAspectRatio: 1.1,
      ),
      itemCount: items.length,
      itemBuilder: (ctx, i) => _DashboardCard(item: items[i]),
    );
  }
}

class _DashboardCard extends StatelessWidget {
  final Map<String, dynamic> item;
  const _DashboardCard({required this.item});

  @override
  Widget build(BuildContext context) {
    final color = item['color'] as Color;
    return GestureDetector(
      onTap: () => context.go(item['route'] as String),
      child: Container(
        decoration: BoxDecoration(
          color: color.withOpacity(0.1),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withOpacity(0.3)),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(item['icon'] as IconData, size: 48, color: color),
            const SizedBox(height: 8),
            Text(
              item['title'] as String,
              style: TextStyle(
                  fontSize: 16, fontWeight: FontWeight.bold, color: color),
            ),
          ],
        ),
      ),
    );
  }
}
