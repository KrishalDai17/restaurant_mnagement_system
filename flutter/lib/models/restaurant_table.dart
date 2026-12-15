// lib/models/restaurant_table.dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'restaurant_table.freezed.dart';
part 'restaurant_table.g.dart';

@freezed
class RestaurantTable with _$RestaurantTable {
  const factory RestaurantTable({
    required String id,
    required String branchId,
    required int tableNumber,
    required int capacity,
    required String status,
    String? assignedWaiterId,
    String? currentOrderId,
    String? notes,
    required DateTime createdAt,
    required DateTime updatedAt,
  }) = _RestaurantTable;

  factory RestaurantTable.fromJson(Map<String, dynamic> json) =>
      _$RestaurantTableFromJson(json);
}
