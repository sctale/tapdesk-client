/// TapDesk 的纯规则：不依赖 Flutter 绑定 / FFI，便于单测。
library;

import 'widgets/keyboard_shortcuts/shortcut_constants.dart';

/// host 在关机失败时回的英文原文 → 已知原因。
enum ShutdownFailure {
  remoteTerminalNotAllowed,
  noDesktopUser,
  unknown,
}

ShutdownFailure classifyShutdownFailure(String note) {
  final lower = note.toLowerCase();
  if (lower.contains('no permission of terminal')) {
    return ShutdownFailure.remoteTerminalNotAllowed;
  }
  if (lower.contains('no active console user')) {
    return ShutdownFailure.noDesktopUser;
  }
  return ShutdownFailure.unknown;
}

/// 会话 ⋮ 菜单白名单（按 actionId）：
/// 其余上游项（请求管理员提权、系统账户密码、发送剪贴板按键、重置画布、备注、
/// 查看摄像头、终端、TCP 隧道、切换角色、截图、复制指纹、光标跟随、画质/缩放…）
/// 要么依赖对端远程终端（官方 1.4.5 起不来），要么是桌面专属。
/// 锁定和关机已经上到常驻底部栏，这里不再重复。
const Set<String> tapdeskMenuWhitelist = <String>{
  kShortcutActionRefresh,
  kShortcutActionSendCtrlAltDel,
};
