// lib/screens/cashier_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/order.dart';
import '../providers/auth_provider.dart';
import '../providers/data_providers.dart';

class CashierScreen extends ConsumerWidget {
  const CashierScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final orders = ref.watch(cashierQueueProvider);

    ref.listen(wsMessagesProvider, (_, next) {
      next.whenData((msg) {
        const triggers = {'new_order', 'order_status_changed', 'payment_processed'};
        if (triggers.contains(msg['event'])) {
          ref.invalidate(cashierQueueProvider);
        }
      });
    });

    return Scaffold(
      appBar: AppBar(
        title: const Text('💵 Cashier'),
        backgroundColor: Colors.green.shade700,
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(cashierQueueProvider),
          ),
        ],
      ),
      body: orders.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (orderList) => orderList.isEmpty
            ? const Center(child: Text('No orders awaiting payment'))
            : RefreshIndicator(
                onRefresh: () async => ref.invalidate(cashierQueueProvider),
                child: ListView.builder(
                  padding: const EdgeInsets.all(12),
                  itemCount: orderList.length,
                  itemBuilder: (ctx, i) => _BillCard(order: orderList[i]),
                ),
              ),
      ),
    );
  }
}

class _BillCard extends ConsumerWidget {
  final Order order;
  const _BillCard({required this.order});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text('Table ${order.table?.tableNumber ?? "?"}',
                    style:
                        const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                Text(order.orderNumber,
                    style: const TextStyle(color: Colors.grey, fontSize: 12)),
              ],
            ),
            const Divider(height: 16),
            ...order.items.map((item) => Padding(
                  padding: const EdgeInsets.symmetric(vertical: 3),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                          child:
                              Text('${item.menuItem?.name ?? "Item"} x${item.quantity}')),
                      Text('Rs ${item.totalPrice.toStringAsFixed(2)}',
                          style: const TextStyle(fontWeight: FontWeight.w600)),
                    ],
                  ),
                )),
            const Divider(),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Subtotal'),
                Text('Rs ${order.subtotal.toStringAsFixed(2)}'),
              ],
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('VAT (13%)'),
                Text('Rs ${order.taxAmount.toStringAsFixed(2)}'),
              ],
            ),
            const Divider(),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('TOTAL',
                    style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                Text('Rs ${order.totalAmount.toStringAsFixed(2)}',
                    style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                        color: Colors.green)),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: ElevatedButton.icon(
                    icon: const Icon(Icons.payment),
                    label: const Text('Process Payment'),
                    style: ElevatedButton.styleFrom(backgroundColor: Colors.green),
                    onPressed: () => _showPaymentDialog(context, ref),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton(
                  icon: const Icon(Icons.picture_as_pdf, color: Colors.red),
                  tooltip: 'Print Invoice',
                  onPressed: () {
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Invoice available after payment')),
                    );
                  },
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  void _showPaymentDialog(BuildContext ctx, WidgetRef ref) {
    String selectedMethod = 'cash';
    final tenderCtrl =
        TextEditingController(text: order.totalAmount.toStringAsFixed(2));

    showDialog(
      context: ctx,
      builder: (context) => AlertDialog(
        title: const Text('Process Payment'),
        content: StatefulBuilder(
          builder: (ctx2, setState) => SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  'Total: Rs ${order.totalAmount.toStringAsFixed(2)}',
                  style: const TextStyle(
                      fontSize: 20, fontWeight: FontWeight.bold, color: Colors.green),
                ),
                const SizedBox(height: 16),
                const Align(
                    alignment: Alignment.centerLeft, child: Text('Payment Method:')),
                ...['cash', 'card', 'qr_payment', 'mobile_banking'].map((m) =>
                    RadioListTile<String>(
                      value: m,
                      groupValue: selectedMethod,
                      title: Text(m.replaceAll('_', ' ').toUpperCase()),
                      onChanged: (v) => setState(() => selectedMethod = v!),
                    )),
                if (selectedMethod == 'cash')
                  TextField(
                    controller: tenderCtrl,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true),
                    decoration: const InputDecoration(
                      labelText: 'Amount Tendered (Rs)',
                      prefixIcon: Icon(Icons.money),
                    ),
                  ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: Colors.green),
            onPressed: () async {
              final tendered = double.tryParse(tenderCtrl.text) ?? order.totalAmount;
              await ref.read(apiServiceProvider).processPayment({
                'order_id': order.id,
                'payment_method': selectedMethod,
                if (selectedMethod == 'cash') 'amount_tendered': tendered,
              });
              ref.invalidate(cashierQueueProvider);
              ref.invalidate(tablesProvider);
              if (context.mounted) Navigator.pop(context);
              if (ctx.mounted) {
                ScaffoldMessenger.of(ctx).showSnackBar(
                  SnackBar(
                    content: Text(
                        'Payment processed! Change: Rs ${(tendered - order.totalAmount).toStringAsFixed(2)}'),
                    backgroundColor: Colors.green,
                  ),
                );
              }
            },
            child: const Text('Confirm Payment'),
          ),
        ],
      ),
    );
  }
}
