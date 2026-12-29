import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_hbb/common/tapdesk_rules.dart';

void main() {
  group('classifyShutdownFailure', () {
    test('maps the terminal permission refusal from the host', () {
      expect(
        classifyShutdownFailure('No permission of terminal'),
        ShutdownFailure.remoteTerminalNotAllowed,
      );
      expect(
        classifyShutdownFailure('no permission OF terminal'),
        ShutdownFailure.remoteTerminalNotAllowed,
      );
    });

    test('maps the no-signed-in-user refusal from the host', () {
      expect(
        classifyShutdownFailure(
            'No active console user logged on, please connect and logon first.'),
        ShutdownFailure.noDesktopUser,
      );
    });

    test('keeps unknown reasons as unknown (caller falls back to raw text)',
        () {
      expect(
          classifyShutdownFailure('Wrong password'), ShutdownFailure.unknown);
      expect(classifyShutdownFailure(''), ShutdownFailure.unknown);
    });
  });

  test('menu whitelist keeps only Refresh and Ctrl+Alt+Del', () {
    expect(tapdeskMenuWhitelist, <String>{'refresh', 'send_ctrl_alt_del'});
  });
}
