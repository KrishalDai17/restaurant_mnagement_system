// lib/services/offline_storage_service.dart

import 'dart:convert';
import 'package:hive_flutter/hive_flutter.dart';

/// Lightweight offline cache built on Hive.
/// Stores last-known lists (tables, orders, menu) so the app
/// remains usable with stale data when connectivity drops,
/// and queues actions (e.g. order creation) for later sync.
class OfflineStorageService {
  static const String _cacheBoxName = 'rms_cache';
  static const String _queueBoxName = 'rms_pending_actions';

  late Box _cacheBox;
  late Box _queueBox;

  Future<void> init() async {
    await Hive.initFlutter();
    _cacheBox = await Hive.openBox(_cacheBoxName);
    _queueBox = await Hive.openBox(_queueBoxName);
  }

  // ===================== CACHE READ/WRITE =====================

  Future<void> cacheList(String key, List<dynamic> data) async {
    await _cacheBox.put(key, jsonEncode(data));
    await _cacheBox.put('${key}_synced_at', DateTime.now().toIso8601String());
  }

  List<dynamic>? getCachedList(String key) {
    final raw = _cacheBox.get(key);
    if (raw == null) return null;
    try {
      return jsonDecode(raw as String) as List<dynamic>;
    } catch (_) {
      return null;
    }
  }

  DateTime? getLastSyncTime(String key) {
    final raw = _cacheBox.get('${key}_synced_at');
    if (raw == null) return null;
    return DateTime.tryParse(raw as String);
  }

  Future<void> clearCache() async {
    await _cacheBox.clear();
  }

  // ===================== PENDING ACTION QUEUE =====================
  // Used when offline: e.g. "create_order" payloads get queued
  // and replayed once connectivity is restored.

  Future<void> queueAction(String type, Map<String, dynamic> payload) async {
    final action = {
      'type': type,
      'payload': payload,
      'queued_at': DateTime.now().toIso8601String(),
    };
    await _queueBox.add(jsonEncode(action));
  }

  List<Map<String, dynamic>> getPendingActions() {
    return _queueBox.values
        .map((raw) => jsonDecode(raw as String) as Map<String, dynamic>)
        .toList();
  }

  Future<void> clearPendingActions() async {
    await _queueBox.clear();
  }

  Future<void> removeActionAt(int index) async {
    final key = _queueBox.keyAt(index);
    await _queueBox.delete(key);
  }

  int get pendingActionCount => _queueBox.length;
}
