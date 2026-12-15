// lib/screens/orders_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import '../config/theme.dart';
import '../models/menu_item.dart';
import '../models/order.dart';
import '../providers/auth_provider.dart';
import '../providers/data_providers.dart';

// ============================================================
// ORDERS LIST SCREEN
// ============================================================

class OrdersScreen extends ConsumerStatefulWidget {
  const OrdersScreen({super.key});

  @override
  ConsumerState<OrdersScreen> createState() => _OrdersScreenState();
}

class _OrdersScreenState extends ConsumerState<OrdersScreen> {
  String? _statusFilter;

  @override
  Widget build(BuildContext context) {
    final orders = ref.watch(ordersProvider(_statusFilter));

    ref.listen(wsMessagesProvider, (_, next) {
      next.whenData((msg) {
        const triggers = {'new_order', 'order_status_changed'};
        if (triggers.contains(msg['event'])) {
          ref.invalidate(ordersProvider(_statusFilter));
        }
      });
    });

    return Scaffold(
      appBar: AppBar(
        title: const Text('Orders'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(ordersProvider(_statusFilter)),
          ),
        ],
      ),
      body: Column(
        children: [
          _StatusFilterBar(
            selected: _statusFilter,
            onSelect: (s) => setState(() => _statusFilter = s),
          ),
          Expanded(
            child: orders.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => Center(child: Text('Error: $e')),
              data: (list) => list.isEmpty
                  ? const Center(child: Text('No orders found'))
                  : RefreshIndicator(
                      onRefresh: () async =>
                          ref.invalidate(ordersProvider(_statusFilter)),
                      child: ListView.builder(
                        padding: const EdgeInsets.all(12),
                        itemCount: list.length,
                        itemBuilder: (ctx, i) => _OrderListTile(order: list[i]),
                      ),
                    ),
            ),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: () => context.push('/orders/new'),
        child: const Icon(Icons.add),
      ),
    );
  }
}

class _StatusFilterBar extends StatelessWidget {
  final String? selected;
  final ValueChanged<String?> onSelect;
  const _StatusFilterBar({required this.selected, required this.onSelect});

  static const _statuses = [
    null,
    'pending',
    'confirmed',
    'preparing',
    'ready',
    'served',
    'paid',
    'cancelled'
  ];

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 48,
      child: ListView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 12),
        children: _statuses.map((s) {
          final isSelected = s == selected;
          return Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: ChoiceChip(
              label: Text(s == null ? 'All' : s.toUpperCase()),
              selected: isSelected,
              onSelected: (_) => onSelect(s),
            ),
          );
        }).toList(),
      ),
    );
  }
}

class _OrderListTile extends StatelessWidget {
  final Order order;
  const _OrderListTile({required this.order});

  @override
  Widget build(BuildContext context) {
    final color = AppTheme.orderStatusColor(order.status);
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        onTap: () => context.push('/orders/${order.id}'),
        leading: CircleAvatar(
          backgroundColor: color.withOpacity(0.15),
          child: Text('${order.table?.tableNumber ?? "?"}',
              style: TextStyle(color: color, fontWeight: FontWeight.bold)),
        ),
        title: Text(order.orderNumber),
        subtitle: Text('${order.items.length} items • Rs ${order.totalAmount.toStringAsFixed(2)}'),
        trailing: Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
          decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(12)),
          child: Text(order.status.toUpperCase(),
              style: const TextStyle(color: Colors.white, fontSize: 11)),
        ),
      ),
    );
  }
}

// ============================================================
// NEW ORDER SCREEN
// ============================================================

class NewOrderScreen extends ConsumerStatefulWidget {
  final String? tableId;
  const NewOrderScreen({super.key, this.tableId});

  @override
  ConsumerState<NewOrderScreen> createState() => _NewOrderScreenState();
}

class _NewOrderScreenState extends ConsumerState<NewOrderScreen> {
  String? _selectedTableId;
  final Map<String, int> _cart = {}; // menuItemId -> quantity
  final Map<String, String> _remarks = {}; // menuItemId -> remarks
  bool _submitting = false;

  @override
  void initState() {
    super.initState();
    _selectedTableId = widget.tableId;
  }

  @override
  Widget build(BuildContext context) {
    final tables = ref.watch(tablesProvider);
    final menuItems = ref.watch(menuItemsProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('New Order')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: tables.when(
              loading: () => const LinearProgressIndicator(),
              error: (e, _) => Text('Error loading tables: $e'),
              data: (tableList) {
                final available = tableList
                    .where((t) => t.status == 'available' || t.id == _selectedTableId)
                    .toList();
                return DropdownButtonFormField<String>(
                  initialValue: _selectedTableId,
                  decoration: const InputDecoration(labelText: 'Select Table'),
                  items: available
                      .map((t) => DropdownMenuItem(
                            value: t.id,
                            child: Text('Table ${t.tableNumber} (cap ${t.capacity})'),
                          ))
                      .toList(),
                  onChanged: (v) => setState(() => _selectedTableId = v),
                );
              },
            ),
          ),
          Expanded(
            child: menuItems.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => Center(child: Text('Error: $e')),
              data: (items) => ListView.builder(
                padding: const EdgeInsets.symmetric(horizontal: 12),
                itemCount: items.length,
                itemBuilder: (ctx, i) => _MenuItemTile(
                  item: items[i],
                  quantity: _cart[items[i].id] ?? 0,
                  onChanged: (qty) => setState(() {
                    if (qty <= 0) {
                      _cart.remove(items[i].id);
                    } else {
                      _cart[items[i].id] = qty;
                    }
                  }),
                  onRemarksChanged: (text) => _remarks[items[i].id] = text,
                ),
              ),
            ),
          ),
          _CartSummaryBar(
            cart: _cart,
            submitting: _submitting,
            onSubmit: _submitOrder,
          ),
        ],
      ),
    );
  }

  Future<void> _submitOrder() async {
    if (_selectedTableId == null || _cart.isEmpty) return;
    setState(() => _submitting = true);

    try {
      final items = _cart.entries
          .map((e) => {
                'menu_item_id': e.key,
                'quantity': e.value,
                if (_remarks[e.key]?.isNotEmpty == true) 'remarks': _remarks[e.key],
              })
          .toList();

      await ref.read(apiServiceProvider).createOrder({
        'table_id': _selectedTableId,
        'branch_id': _selectedTableId, // placeholder; backend resolves real branch
        'items': items,
      });

      ref.invalidate(tablesProvider);
      ref.invalidate(ordersProvider(null));

      if (mounted) {
        context.pop();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Order placed successfully!'), backgroundColor: Colors.green),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('Failed to place order: $e')));
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }
}

class _MenuItemTile extends StatelessWidget {
  final MenuItem item;
  final int quantity;
  final ValueChanged<int> onChanged;
  final ValueChanged<String> onRemarksChanged;

  const _MenuItemTile({
    required this.item,
    required this.quantity,
    required this.onChanged,
    required this.onRemarksChanged,
  });

  @override
  Widget build(BuildContext context) {
    final selected = quantity > 0;
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(item.name, style: const TextStyle(fontWeight: FontWeight.bold)),
                      Text('Rs ${item.price.toStringAsFixed(2)}',
                          style: const TextStyle(color: Colors.grey)),
                    ],
                  ),
                ),
                IconButton(
                  icon: const Icon(Icons.remove_circle_outline),
                  onPressed: quantity > 0 ? () => onChanged(quantity - 1) : null,
                ),
                Text('$quantity', style: const TextStyle(fontSize: 16)),
                IconButton(
                  icon: const Icon(Icons.add_circle_outline),
                  onPressed: item.isAvailable ? () => onChanged(quantity + 1) : null,
                ),
              ],
            ),
            if (selected)
              TextField(
                decoration: const InputDecoration(
                  labelText: 'Remarks (e.g. less spicy, no onion)',
                  isDense: true,
                ),
                onChanged: onRemarksChanged,
              ),
          ],
        ),
      ),
    );
  }
}

class _CartSummaryBar extends ConsumerWidget {
  final Map<String, int> cart;
  final bool submitting;
  final VoidCallback onSubmit;

  const _CartSummaryBar({
    required this.cart,
    required this.submitting,
    required this.onSubmit,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final totalItems = cart.values.fold<int>(0, (a, b) => a + b);
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.08), blurRadius: 8, offset: const Offset(0, -2))],
      ),
      child: SafeArea(
        top: false,
        child: Row(
          children: [
            Text('$totalItems items selected'),
            const Spacer(),
            ElevatedButton.icon(
              icon: submitting
                  ? const SizedBox(
                      width: 16, height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : const Icon(Icons.send),
              label: const Text('Send to Kitchen'),
              onPressed: (cart.isEmpty || submitting) ? null : onSubmit,
            ),
          ],
        ),
      ),
    );
  }
}

// ============================================================
// ORDER DETAIL SCREEN
// ============================================================

class OrderDetailScreen extends ConsumerWidget {
  final String orderId;
  const OrderDetailScreen({super.key, required this.orderId});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final orderAsync = ref.watch(orderDetailProvider(orderId));

    ref.listen(wsMessagesProvider, (_, next) {
      next.whenData((msg) {
        if (msg['event'] == 'order_status_changed') {
          ref.invalidate(orderDetailProvider(orderId));
        }
      });
    });

    return Scaffold(
      appBar: AppBar(title: const Text('Order Details')),
      body: orderAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (order) => ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Text(order.orderNumber, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            Text('Table ${order.table?.tableNumber ?? "?"} • Status: ${order.status.toUpperCase()}'),
            const Divider(height: 24),
            ...order.items.map((item) => ListTile(
                  title: Text('${item.menuItem?.name ?? "Item"} x${item.quantity}'),
                  subtitle: item.remarks != null ? Text(item.remarks!) : null,
                  trailing: Text('Rs ${item.totalPrice.toStringAsFixed(2)}'),
                )),
            const Divider(),
            ListTile(title: const Text('Total'), trailing: Text('Rs ${order.totalAmount.toStringAsFixed(2)}')),
          ],
        ),
      ),
    );
  }
}
