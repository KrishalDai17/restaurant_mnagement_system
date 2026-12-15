// lib/screens/menu_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:cached_network_image/cached_network_image.dart';
import '../models/menu_item.dart';
import '../providers/auth_provider.dart';
import '../providers/data_providers.dart';

// ============================================================
// MENU MANAGEMENT SCREEN
// ============================================================

class MenuScreen extends ConsumerWidget {
  const MenuScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final items = ref.watch(menuItemsProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Menu Management'),
        actions: [
          IconButton(icon: const Icon(Icons.refresh), onPressed: () => ref.invalidate(menuItemsProvider)),
        ],
      ),
      body: items.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (list) => list.isEmpty
            ? const Center(child: Text('No menu items yet'))
            : GridView.builder(
                padding: const EdgeInsets.all(12),
                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: 2, crossAxisSpacing: 12, mainAxisSpacing: 12, childAspectRatio: 0.85,
                ),
                itemCount: list.length,
                itemBuilder: (ctx, i) => _MenuItemCard(item: list[i]),
              ),
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: () => _showAddItemSheet(context, ref),
        child: const Icon(Icons.add),
      ),
    );
  }

  void _showAddItemSheet(BuildContext context, WidgetRef ref) {
    final nameCtrl = TextEditingController();
    final priceCtrl = TextEditingController();
    final descCtrl = TextEditingController();

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (ctx) => Padding(
        padding: EdgeInsets.only(
          left: 20, right: 20, top: 20,
          bottom: MediaQuery.of(ctx).viewInsets.bottom + 20,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Text('Add Menu Item', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
            const SizedBox(height: 16),
            TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Item Name')),
            const SizedBox(height: 12),
            TextField(controller: descCtrl, decoration: const InputDecoration(labelText: 'Description')),
            const SizedBox(height: 12),
            TextField(
              controller: priceCtrl,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: const InputDecoration(labelText: 'Price (Rs)'),
            ),
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: () async {
                final price = double.tryParse(priceCtrl.text);
                if (nameCtrl.text.isEmpty || price == null) return;
                await ref.read(apiServiceProvider).createMenuItem({
                  'name': nameCtrl.text,
                  'description': descCtrl.text,
                  'price': price,
                  'is_available': true,
                });
                ref.invalidate(menuItemsProvider);
                if (ctx.mounted) Navigator.pop(ctx);
              },
              child: const Text('Save Item'),
            ),
          ],
        ),
      ),
    );
  }
}

class _MenuItemCard extends ConsumerWidget {
  final MenuItem item;
  const _MenuItemCard({required this.item});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Container(
              color: Colors.grey.shade200,
              child: item.imageUrl != null
                  ? CachedNetworkImage(
                      imageUrl: item.imageUrl!,
                      fit: BoxFit.cover,
                      width: double.infinity,
                      errorWidget: (_, __, ___) => const Icon(Icons.restaurant_menu, size: 48),
                    )
                  : const Center(child: Icon(Icons.restaurant_menu, size: 48, color: Colors.grey)),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(10),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(item.name, style: const TextStyle(fontWeight: FontWeight.bold), maxLines: 1, overflow: TextOverflow.ellipsis),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('Rs ${item.price.toStringAsFixed(2)}', style: const TextStyle(color: Colors.green, fontWeight: FontWeight.bold)),
                    Switch(
                      value: item.isAvailable,
                      onChanged: (v) async {
                        await ref.read(apiServiceProvider).updateMenuItem(item.id, {'is_available': v});
                        ref.invalidate(menuItemsProvider);
                      },
                    ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

// ============================================================
// REPORTS SCREEN
// ============================================================

class ReportsScreen extends ConsumerStatefulWidget {
  const ReportsScreen({super.key});
  @override
  ConsumerState<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends ConsumerState<ReportsScreen> {
  Map<String, dynamic>? _report;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _loadReport();
  }

  Future<void> _loadReport() async {
    setState(() => _loading = true);
    try {
      final now = DateTime.now();
      final weekAgo = now.subtract(const Duration(days: 7));
      final data = await ref.read(apiServiceProvider).getSalesReport(
            weekAgo.toIso8601String(),
            now.toIso8601String(),
          );
      setState(() => _report = data);
    } catch (_) {
      setState(() => _report = null);
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Reports'),
        actions: [IconButton(icon: const Icon(Icons.refresh), onPressed: _loadReport)],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _report == null
              ? const Center(child: Text('No report data available'))
              : ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    Row(
                      children: [
                        Expanded(child: _StatCard(label: 'Revenue (7d)', value: 'Rs ${(_report!['total_revenue'] ?? 0).toStringAsFixed(0)}', color: Colors.green)),
                        const SizedBox(width: 12),
                        Expanded(child: _StatCard(label: 'Orders (7d)', value: '${_report!['total_orders'] ?? 0}', color: Colors.blue)),
                      ],
                    ),
                    const SizedBox(height: 20),
                    const Text('Daily Revenue', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                    const SizedBox(height: 12),
                    SizedBox(
                      height: 220,
                      child: _buildChart(_report!['daily_breakdown'] as List<dynamic>? ?? []),
                    ),
                    const SizedBox(height: 20),
                    const Text('Top Items', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                    ...((_report!['top_items'] as List<dynamic>? ?? []).map((item) => ListTile(
                          leading: const Icon(Icons.local_fire_department, color: Colors.orange),
                          title: Text(item['name'] ?? ''),
                          trailing: Text('${item['total_quantity'] ?? 0} sold'),
                        ))),
                  ],
                ),
    );
  }

  Widget _buildChart(List<dynamic> daily) {
    if (daily.isEmpty) return const Center(child: Text('No data'));
    final spots = <FlSpot>[];
    for (var i = 0; i < daily.length; i++) {
      final revenue = (daily[i]['revenue'] ?? 0).toDouble();
      spots.add(FlSpot(i.toDouble(), revenue));
    }
    return LineChart(
      LineChartData(
        gridData: const FlGridData(show: true),
        titlesData: const FlTitlesData(show: true),
        borderData: FlBorderData(show: false),
        lineBarsData: [
          LineChartBarData(
            spots: spots,
            isCurved: true,
            color: Colors.blue,
            barWidth: 3,
            dotData: const FlDotData(show: true),
            belowBarData: BarAreaData(show: true, color: Colors.blue.withOpacity(0.15)),
          ),
        ],
      ),
    );
  }
}

class _StatCard extends StatelessWidget {
  final String label;
  final String value;
  final Color color;
  const _StatCard({required this.label, required this.value, required this.color});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(color: color.withOpacity(0.1), borderRadius: BorderRadius.circular(12)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: TextStyle(color: color, fontSize: 12)),
          const SizedBox(height: 4),
          Text(value, style: TextStyle(color: color, fontSize: 22, fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }
}

// ============================================================
// PROFILE SCREEN
// ============================================================

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);
    final user = auth.user;

    return Scaffold(
      appBar: AppBar(title: const Text('Profile')),
      body: user == null
          ? const Center(child: Text('Not logged in'))
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                CircleAvatar(
                  radius: 40,
                  child: Text(user.username[0].toUpperCase(), style: const TextStyle(fontSize: 32)),
                ),
                const SizedBox(height: 12),
                Center(child: Text(user.fullName ?? user.username, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold))),
                Center(child: Text(user.role.replaceAll('_', ' ').toUpperCase(), style: const TextStyle(color: Colors.grey))),
                const SizedBox(height: 24),
                ListTile(leading: const Icon(Icons.email), title: const Text('Email'), subtitle: Text(user.email)),
                if (user.phoneNumber != null)
                  ListTile(leading: const Icon(Icons.phone), title: const Text('Phone'), subtitle: Text(user.phoneNumber!)),
                ListTile(
                  leading: const Icon(Icons.lock_outline),
                  title: const Text('Change Password'),
                  onTap: () {},
                ),
                ListTile(
                  leading: const Icon(Icons.logout, color: Colors.red),
                  title: const Text('Logout', style: TextStyle(color: Colors.red)),
                  onTap: () => ref.read(authProvider.notifier).logout(),
                ),
              ],
            ),
    );
  }
}

// ============================================================
// SETTINGS SCREEN (Super Admin only)
// ============================================================

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        children: [
          const _SectionHeader('User Management'),
          ListTile(leading: const Icon(Icons.people), title: const Text('Manage Users'), onTap: () {}),
          ListTile(leading: const Icon(Icons.security), title: const Text('Roles & Permissions'), onTap: () {}),
          const _SectionHeader('Restaurant'),
          ListTile(leading: const Icon(Icons.store), title: const Text('Branches'), onTap: () {}),
          ListTile(leading: const Icon(Icons.category), title: const Text('Menu Categories'), onTap: () {}),
          const _SectionHeader('System'),
          ListTile(leading: const Icon(Icons.history), title: const Text('Audit Logs'), onTap: () {}),
          ListTile(leading: const Icon(Icons.dark_mode), title: const Text('Dark Mode'), trailing: Switch(value: false, onChanged: (_) {})),
        ],
      ),
    );
  }
}

class _SectionHeader extends StatelessWidget {
  final String title;
  const _SectionHeader(this.title);
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
        child: Text(title, style: TextStyle(color: Colors.grey.shade600, fontWeight: FontWeight.bold, fontSize: 12)),
      );
}
