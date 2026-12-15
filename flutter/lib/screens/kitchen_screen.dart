// lib/screens/kitchen_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/order.dart';
import '../providers/auth_provider.dart';
import '../providers/data_providers.dart';

class KitchenScreen extends ConsumerWidget {
  const KitchenScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final orders = ref.watch(kitchenOrdersProvider);

    ref.listen(wsMessagesProvider, (_, next) {
      next.whenData((msg) {
        const triggers = {
          'new_order',
          'order_status_changed',
          'order_item_status',
        };
        if (triggers.contains(msg['event'])) {
          ref.invalidate(kitchenOrdersProvider);
        }
      });
    });

    return Scaffold(
      appBar: AppBar(
        title: const Text('🍳 Kitchen Display'),
        backgroundColor: Colors.red.shade700,
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(kitchenOrdersProvider),
          ),
        ],
      ),
      body: orders.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (orderList) => orderList.isEmpty
            ? const Center(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(Icons.check_circle, size: 80, color: Colors.green),
                    SizedBox(height: 16),
                    Text('All caught up! No pending orders.',
                        style: TextStyle(fontSize: 18)),
                  ],
                ),
              )
            : RefreshIndicator(
                onRefresh: () async => ref.invalidate(kitchenOrdersProvider),
                child: ListView.builder(
                  padding: const EdgeInsets.all(12),
                  itemCount: orderList.length,
                  itemBuilder: (ctx, i) =>
                      _KitchenOrderCard(order: orderList[i]),
                ),
              ),
      ),
    );
  }
}

class _KitchenOrderCard extends ConsumerWidget {
  final Order order;
  const _KitchenOrderCard({required this.order});

  Color get _statusColor {
    switch (order.status) {
      case 'preparing':
        return Colors.orange;
      case 'ready':
        return Colors.green;
      default:
        return Colors.red;
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final elapsed = DateTime.now().difference(order.createdAt);
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: _statusColor, width: 2),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text('Table ${order.table?.tableNumber ?? "?"}',
                    style: const TextStyle(
                        fontSize: 22, fontWeight: FontWeight.bold)),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                  decoration: BoxDecoration(
                      color: _statusColor, borderRadius: BorderRadius.circular(20)),
                  child: Text(
                    order.status.toUpperCase(),
                    style: const TextStyle(
                        color: Colors.white,
                        fontWeight: FontWeight.bold,
                        fontSize: 12),
                  ),
                ),
              ],
            ),
            Text('${order.orderNumber} • ${elapsed.inMinutes}m ago',
                style: const TextStyle(color: Colors.grey, fontSize: 12)),
            if (order.notes != null && order.notes!.isNotEmpty)
              Text('Note: ${order.notes}',
                  style: const TextStyle(
                      color: Colors.orange, fontStyle: FontStyle.italic)),
            const Divider(height: 16),
            ...order.items.map((item) => Padding(
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  child: Row(
                    children: [
                      Container(
                        width: 28,
                        height: 28,
                        decoration: BoxDecoration(
                            color: Colors.blue.shade100,
                            borderRadius: BorderRadius.circular(6)),
                        child: Center(
                          child: Text('${item.quantity}',
                              style: const TextStyle(fontWeight: FontWeight.bold)),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(item.menuItem?.name ?? 'Item',
                                style:
                                    const TextStyle(fontWeight: FontWeight.w600)),
                            if (item.remarks != null && item.remarks!.isNotEmpty)
                              Text('⚠ ${item.remarks}',
                                  style: const TextStyle(
                                      color: Colors.red, fontSize: 12)),
                            if (item.specialInstructions != null &&
                                item.specialInstructions!.isNotEmpty)
                              Text('ℹ ${item.specialInstructions}',
                                  style: const TextStyle(
                                      color: Colors.grey, fontSize: 12)),
                          ],
                        ),
                      ),
                      _ItemStatusBadge(
                        orderId: order.id,
                        itemId: item.id,
                        status: item.status,
                      ),
                    ],
                  ),
                )),
            const SizedBox(height: 12),
            Row(
              children: [
                if (order.status == 'pending' || order.status == 'confirmed')
                  Expanded(
                    child: OutlinedButton.icon(
                      icon: const Icon(Icons.restaurant, color: Colors.orange),
                      label: const Text('Start Preparing',
                          style: TextStyle(color: Colors.orange)),
                      style: OutlinedButton.styleFrom(
                          side: const BorderSide(color: Colors.orange)),
                      onPressed: () => _updateStatus(ref, 'preparing'),
                    ),
                  ),
                if (order.status == 'preparing') ...[
                  const SizedBox(width: 8),
                  Expanded(
                    child: ElevatedButton.icon(
                      icon: const Icon(Icons.done_all),
                      label: const Text('Mark Ready'),
                      style: ElevatedButton.styleFrom(backgroundColor: Colors.green),
                      onPressed: () => _updateStatus(ref, 'ready'),
                    ),
                  ),
                ],
              ],
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _updateStatus(WidgetRef ref, String status) async {
    await ref.read(apiServiceProvider).updateKitchenOrderStatus(order.id, status);
    ref.invalidate(kitchenOrdersProvider);
  }
}

class _ItemStatusBadge extends ConsumerWidget {
  final String orderId;
  final String itemId;
  final String status;
  const _ItemStatusBadge({
    required this.orderId,
    required this.itemId,
    required this.status,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    Color color;
    switch (status) {
      case 'preparing':
        color = Colors.orange;
        break;
      case 'ready':
        color = Colors.green;
        break;
      default:
        color = Colors.grey;
    }
    return GestureDetector(
      onTap: () => _cycleStatus(ref),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        decoration: BoxDecoration(
          color: color.withOpacity(0.2),
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: color),
        ),
        child: Text(status,
            style: TextStyle(
                color: color, fontSize: 11, fontWeight: FontWeight.bold)),
      ),
    );
  }

  Future<void> _cycleStatus(WidgetRef ref) async {
    final next = status == 'pending'
        ? 'preparing'
        : status == 'preparing'
            ? 'ready'
            : 'served';
    await ref.read(apiServiceProvider).updateItemStatus(orderId, itemId, next);
    ref.invalidate(kitchenOrdersProvider);
  }
}
