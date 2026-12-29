import 'package:flutter/material.dart';

/// TapDesk 视觉 token（只放"皮"：颜色 / 圆角 / 间距 / 状态色）。
///
/// 只保留当前界面用到的值；新组件要用新 token 时再加，避免出现一批"预留零引用"的字段。
class TapDeskTokens {
  TapDeskTokens._();

  // —— 品牌 ——
  static const Color accent = Color(0xFF0071FF);

  // —— 中性（浅色 / 深色）——
  static const Color lineLight = Color(0xFFE8E8EC);
  static const Color lineDark = Color(0xFF2A2D36);
  static const Color ink = Color(0xFF1A1A1F);
  static const Color inkSecondary = Color(0xFF8A8A93);
  static const Color card = Color(0xFFFFFFFF);

  // —— 圆角 / 间距 / 图标 ——
  static const double radiusCard = 14;
  static const double radiusAvatar = 12;
  static const double spaceXs = 4;
  static const double spaceMd = 12;
  static const double iconLg = 24;

  static bool isDark(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark;

  static Color line(BuildContext context) =>
      isDark(context) ? lineDark : lineLight;

  static Color secondaryText(BuildContext context) =>
      Theme.of(context).colorScheme.onSurfaceVariant;
}
