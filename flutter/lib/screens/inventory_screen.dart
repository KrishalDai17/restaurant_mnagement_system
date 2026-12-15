// lib/screens/inventory_screen.dart

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/ingredient.dart';
import '../providers/auth_provider.dart';
import '../providers/data_providers.dart';

class InventoryScreen extends ConsumerWidget {
  const InventoryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ingredients = ref.watch(inventoryProvider);

    ref.listen(wsMessagesProvider, (_, next) {
      next.whenData((msg) {
        if (msg['event'] == 'low_stock_alert' ||
            msg['event'] == 'inventory_updated') {
          ref.invalidate(inventoryProvider);
        }
      });
    });

    return Scaffold(
      appBar: AppBar(
        title: const Text('📦 Inventory'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(inventoryProvider),
          ),
        ],
      ),
      body: ingredients.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text('Error: $e')),
        data: (items) {
          final lowStock = items.where((i) => i.isLowStock == true).toList();
          return Column(
            children: [
              if (lowStock.isNotEmpty)
                Container(
                  width: double.infinity,
                  margin: const EdgeInsets.all(12),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.red.shade50,
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: Colors.red.shade200),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.warning, color: Colors.red),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          '⚠ ${lowStock.length} items below minimum stock level!',
                          style: const TextStyle(
                              color: Colors.red, fontWeight: FontWeight.bold),
                        ),
                      ),
                    ],
                  ),
                ),
              Expanded(
                child: RefreshIndicator(
                  onRefresh: () async => ref.invalidate(inventoryProvider),
                  child: ListView.builder(
                    padding: const EdgeInsets.all(12),
                    itemCount: items.length,
                    itemBuilder: (ctx, i) => _IngredientCard(ingredient: items[i]),
                  ),
                ),
              ),
            ],
          );
        },
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _showAddStockDialog(context, ref),
        icon: const Icon(Icons.add),
        label: const Text('Add Stock'),
      ),
    );
  }

  void _showAddStockDialog(BuildContext context, WidgetRef ref) {
    final ingredientsAsync = ref.read(inventoryProvider);
    final items = ingredientsAsync.value ?? [];
    if (items.isEmpty) return;

    String? selectedId = items.first.id;
    final qtyCtrl = TextEditingController();

    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Add Inventory Stock'),
        content: StatefulBuilder(
          builder: (ctx2, setState) => Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<String>(
                initialValue: selectedId,
                items: items
                    .map((i) => DropdownMenuItem(value: i.id, child: Text(i.name)))
                    .toList(),
                onChanged: (v) => setState(() => selectedId = v),
                decoration: const InputDecoration(labelText: 'Ingredient'),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: qtyCtrl,
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                decoration: const InputDecoration(labelText: 'Quantity to Add'),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
          ElevatedButton(
            onPressed: () async {
              final qty = double.tryParse(qtyCtrl.text);
              if (qty == null || selectedId == null) return;
              final ingredient = items.firstWhere((i) => i.id == selectedId);
              await ref.read(apiServiceProvider).addInventoryTransaction({
                'branch_id': ingredient.branchId,
                'ingredient_id': ingredient.id,
                'transaction_type': 'add',
                'quantity': qty,
              });
              ref.invalidate(inventoryProvider);
              if (ctx.mounted) Navigator.pop(ctx);
            },
            child: const Text('Add'),
          ),
        ],
      ),
    );
  }
}

class _IngredientCard extends StatelessWidget {
  final Ingredient ingredient;
  const _IngredientCard({required this.ingredient});

  @override
  Widget build(BuildContext context) {
    final isLow = ingredient.isLowStock ?? false;
    final hasMin = (ingredient.minimumQuantity ?? 0) > 0;
    final pct = hasMin
        ? ((ingredient.currentQuantity ?? 0) / ingredient.minimumQuantity! * 100)
            .clamp(0.0, 200.0)
        : 100.0;

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: isLow ? Colors.red.shade100 : Colors.green.shade100,
          child: Icon(Icons.inventory_2, color: isLow ? Colors.red : Colors.green),
        ),
        title: Text(ingredient.name, style: const TextStyle(fontWeight: FontWeight.bold)),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${ingredient.currentQuantity ?? 0} ${ingredient.unit} / min: ${ingredient.minimumQuantity ?? 0} ${ingredient.unit}',
            ),
            const SizedBox(height: 4),
            LinearProgressIndicator(
              value: pct / 200,
              backgroundColor: Colors.grey.shade200,
              color: isLow ? Colors.red : Colors.green,
            ),
          ],
        ),
        trailing: isLow
            ? Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration:
                    BoxDecoration(color: Colors.red, borderRadius: BorderRadius.circular(12)),
                child: const Text('LOW',
                    style:
                        TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold)),
              )
            : null,
        isThreeLine: true,
      ),
    );
  }
}
