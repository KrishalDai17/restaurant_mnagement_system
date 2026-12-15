// lib/models/menu_item.dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'menu_item.freezed.dart';
part 'menu_item.g.dart';

@freezed
class MenuCategory with _$MenuCategory {
  const factory MenuCategory({
    required String id,
    required String name,
    String? description,
    int? displayOrder,
    required bool isActive,
  }) = _MenuCategory;

  factory MenuCategory.fromJson(Map<String, dynamic> json) =>
      _$MenuCategoryFromJson(json);
}

@freezed
class MenuItem with _$MenuItem {
  const factory MenuItem({
    required String id,
    required String branchId,
    required String categoryId,
    MenuCategory? category,
    required String name,
    String? description,
    required double price,
    double? costPrice,
    String? imageUrl,
    required bool isAvailable,
    int? preparationTimeMinutes,
    int? displayOrder,
    required DateTime createdAt,
  }) = _MenuItem;

  factory MenuItem.fromJson(Map<String, dynamic> json) =>
      _$MenuItemFromJson(json);
}
