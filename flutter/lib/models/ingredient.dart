// lib/models/ingredient.dart
import 'package:freezed_annotation/freezed_annotation.dart';

part 'ingredient.freezed.dart';
part 'ingredient.g.dart';

@freezed
class Ingredient with _$Ingredient {
  const factory Ingredient({
    required String id,
    required String branchId,
    required String name,
    String? description,
    required String unit,
    double? minimumQuantity,
    double? reorderQuantity,
    double? currentQuantity,
    bool? isLowStock,
  }) = _Ingredient;

  factory Ingredient.fromJson(Map<String, dynamic> json) =>
      _$IngredientFromJson(json);
}
