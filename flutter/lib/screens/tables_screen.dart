// lib/screens/tables_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../config/theme.dart';
import '../models/restaurant_table.dart';
import '../providers/auth_provider.dart';
import '../providers/data_providers.dart';

class TablesScreen extends ConsumerWidget {
  const TablesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final tables = ref.watch(tablesProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Table Management'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(tablesProvider),
          ),
        ],
      ),
      body: tables.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (tableList) {
          if (tableList.isEmpty) {
            return const Center(child: Text('No tables found'));
          }
          final counts = {
            'available':
                tableList.where((t) => t.status == 'available').length,
            'occupied': tableList.where((t) => t.status == 'occupied').length,
            'reserved': tableList.where((t) => t.status == 'reserved').length,
            'cleaning': tableList.where((t) => t.status == 'cleaning').length,
          };
          return Column(
            children: [
              _TableStatusBar(counts: counts),
              Expanded(
                child: RefreshIndicator(
                  onRefresh: () async => ref.invalidate(tablesProvider),
                  child: GridView.builder(
                    padding: const EdgeInsets.all(16),
                    gridDelegate:
                        const SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: 3,
                      crossAxisSpacing: 10,
                      mainAxisSpacing: 10,
                    ),
                    itemCount: tableList.length,
                    itemBuilder: (ctx, i) => _TableCard(table: tableList[i]),
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _TableStatusBar extends StatelessWidget {
  final Map<String, int> counts;
  const _TableStatusBar({required this.counts});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      color: Colors.grey.shade100,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceAround,
        children: [
          _StatusChip('Available', counts['available'] ?? 0, Colors.green),
          _StatusChip('Occupied', counts['occupied'] ?? 0, Colors.red),
          _StatusChip('Reserved', counts['reserved'] ?? 0, Colors.orange),
          _StatusChip('Cleaning', counts['cleaning'] ?? 0, Colors.blue),
        ],
      ),
    );
  }
}

class _StatusChip extends StatelessWidget {
  final String label;
  final int count;
  final Color color;
  const _StatusChip(this.label, this.count, this.color);

  @override
  Widget build(BuildContext context) => Column(
        children: [
          Text('$count',
              style: TextStyle(
                  fontSize: 20, fontWeight: FontWeight.bold, color: color)),
          Text(label, style: TextStyle(fontSize: 11, color: color)),
        ],
      );
}

class _TableCard extends ConsumerWidget {
  final RestaurantTable table;
  const _TableCard({required this.table});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final color = AppTheme.tableStatusColor(table.status);
    return GestureDetector(
      onTap: () => _showTableOptions(context, ref),
      child: Container(
        decoration: BoxDecoration(
          color: color.withOpacity(0.1),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: color, width: 2),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.table_restaurant, color: color, size: 32),
            Text('Table ${table.tableNumber}',
                style: TextStyle(fontWeight: FontWeight.bold, color: color)),
            Text(table.status.toUpperCase(),
                style: TextStyle(fontSize: 10, color: color)),
            Text('Cap: ${table.capacity}',
                style: const TextStyle(fontSize: 10, color: Colors.grey)),
          ],
        ),
      ),
    );
  }

  void _showTableOptions(BuildContext ctx, WidgetRef ref) {
    showModalBottomSheet(
      context: ctx,
      shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (_) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('Table ${table.tableNumber}',
                  style:
                      const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
              const SizedBox(height: 16),
              if (table.status == 'available')
                ListTile(
                  leading: const Icon(Icons.add_circle, color: Colors.orange),
                  title: const Text('New Order'),
                  onTap: () {
                    Navigator.pop(ctx);
                    ctx.push('/orders/new?tableId=${table.id}');
                  },
                ),
              if (table.status == 'occupied' && table.currentOrderId != null)
                ListTile(
                  leading: const Icon(Icons.receipt, color: Colors.blue),
                  title: const Text('View Order'),
                  onTap: () {
                    Navigator.pop(ctx);
                    ctx.push('/orders/${table.currentOrderId}');
                  },
                ),
              ListTile(
                leading: const Icon(Icons.cleaning_services, color: Colors.purple),
                title: const Text('Mark as Cleaning'),
                onTap: () async {
                  await ref
                      .read(apiServiceProvider)
                      .updateTable(table.id, {'status': 'cleaning'});
                  ref.invalidate(tablesProvider);
                  if (ctx.mounted) Navigator.pop(ctx);
                },
              ),
              ListTile(
                leading: const Icon(Icons.check_circle, color: Colors.green),
                title: const Text('Mark Available'),
                onTap: () async {
                  await ref
                      .read(apiServiceProvider)
                      .updateTable(table.id, {'status': 'available'});
                  ref.invalidate(tablesProvider);
                  if (ctx.mounted) Navigator.pop(ctx);
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}
