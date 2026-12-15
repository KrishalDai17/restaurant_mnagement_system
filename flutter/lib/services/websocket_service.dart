// lib/services/websocket_service.dart

import 'dart:async';
import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import '../config/constants.dart';

enum WSConnectionState { disconnected, connecting, connected, reconnecting }

/// Manages the single WebSocket connection to the backend.
/// Handles auto-reconnect with backoff, heartbeat ping/pong,
/// and exposes a broadcast stream of incoming events.
class WebSocketService {
  WebSocketChannel? _channel;
  final _storage = const FlutterSecureStorage();
  final _controller = StreamController<Map<String, dynamic>>.broadcast();
  final _stateController = StreamController<WSConnectionState>.broadcast();

  WSConnectionState _state = WSConnectionState.disconnected;
  int _retryCount = 0;
  Timer? _pingTimer;
  Timer? _reconnectTimer;
  StreamSubscription? _subscription;

  Stream<Map<String, dynamic>> get messages => _controller.stream;
  Stream<WSConnectionState> get connectionState => _stateController.stream;
  WSConnectionState get state => _state;

  void _setState(WSConnectionState newState) {
    _state = newState;
    _stateController.add(newState);
  }

  Future<void> connect() async {
    if (_state == WSConnectionState.connected ||
        _state == WSConnectionState.connecting) {
      return;
    }
    _setState(WSConnectionState.connecting);

    try {
      final token = await _storage.read(key: 'access_token');
      if (token == null) {
        _setState(WSConnectionState.disconnected);
        return;
      }

      _channel = WebSocketChannel.connect(
        Uri.parse('${AppConstants.wsUrl}?token=$token'),
      );

      _setState(WSConnectionState.connected);
      _retryCount = 0;

      _subscription = _channel!.stream.listen(
        (data) {
          try {
            final message = jsonDecode(data as String) as Map<String, dynamic>;
            _controller.add(message);
          } catch (_) {
            // Ignore malformed messages
          }
        },
        onDone: _handleDisconnect,
        onError: (_) => _handleDisconnect(),
        cancelOnError: true,
      );

      _startPingTimer();
    } catch (_) {
      _handleDisconnect();
    }
  }

  void _handleDisconnect() {
    _pingTimer?.cancel();
    _subscription?.cancel();

    if (_retryCount < AppConstants.wsMaxRetries) {
      _retryCount++;
      _setState(WSConnectionState.reconnecting);
      final delaySeconds = _retryCount * AppConstants.wsReconnectDelay.inSeconds;
      _reconnectTimer = Timer(Duration(seconds: delaySeconds), connect);
    } else {
      _setState(WSConnectionState.disconnected);
    }
  }

  void _startPingTimer() {
    _pingTimer?.cancel();
    _pingTimer = Timer.periodic(const Duration(seconds: 30), (_) {
      send({'event': WSEvents.ping});
    });
  }

  void send(Map<String, dynamic> message) {
    if (_state == WSConnectionState.connected) {
      _channel?.sink.add(jsonEncode(message));
    }
  }

  void disconnect() {
    _pingTimer?.cancel();
    _reconnectTimer?.cancel();
    _subscription?.cancel();
    _channel?.sink.close();
    _setState(WSConnectionState.disconnected);
    _retryCount = 0;
  }

  void dispose() {
    disconnect();
    _controller.close();
    _stateController.close();
  }
}
