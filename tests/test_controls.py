"""Testes sem ações reais, inclusive ao usar descoberta automática do unittest."""
import asyncio
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop-agent"))
import controls as c
import audio_devices as devices
from contextlib import nullcontext


class Protocol(unittest.TestCase):
    def setUp(self):
        self.clock = Mock(return_value=0)
        self.execute = Mock(return_value=(0, 60, False))
        self.bridge = c.Controls(self.execute, self.clock)
        self.send = self.bridge.process

    def boot(self):
        self.assertEqual(self.send("N2T 0000 9"), [b"N2R 0000 9 0 060 0\n"])
        self.execute.assert_called_once_with(9)
        self.execute.reset_mock()

    def test_format_and_sequence(self):
        for line in ("N2T 0000 1", "N2T 0001 0", "N2T 0000 9 extra", "calc", "N2T 0000 10"):
            self.assertEqual(self.send(line), [])
        self.execute.assert_not_called()
        self.boot()
        self.bridge.authorize(6)
        for line in ("N2T 0000 9", "N2T 0002 6", "N2T 0001 9", "N2T 0001 6 calc", "N2R 0001 6 0 060 0"):
            self.assertEqual(self.send(line), [])
        self.assertEqual(self.send("N2T 0001 6"), [b"N2R 0001 6 0 060 0\n"])
        self.assertEqual(self.send("N2T 0001 6"), [])
        self.execute.assert_called_once_with(6)

    def test_requires_matching_recent_click(self):
        self.boot()
        self.send("N2T 0001 4")
        self.bridge.authorize(5)
        self.send("N2T 0002 7")
        self.bridge.authorize(0)
        self.clock.return_value = 3
        self.send("N2T 0003 0")
        self.execute.assert_not_called()

    def test_external_volume_only_on_change(self):
        self.assertEqual(self.send("N2Q"), [])
        self.execute.assert_not_called()
        self.boot()
        self.bridge.authorize(6)
        self.assertEqual(self.send("N2Q"), [])
        self.execute.assert_called_once_with(9)
        self.execute.reset_mock()
        self.execute.return_value = (0, 8, True)
        self.assertEqual(self.send("N2Q"), [])
        self.execute.assert_not_called()
        self.clock.return_value = 1
        self.assertEqual(self.send("N2Q"), [b"N2V 008 1\n"])
        self.execute.assert_called_once_with(9)
        self.assertEqual(self.send("N2S 008 1"), [])
        self.assertEqual(self.bridge.displayed, 1)
        self.assertEqual(self.send("N2T 0001 6"), [b"N2R 0001 6 0 008 1\n"])
        self.execute.assert_called_with(6)
        self.clock.return_value = 2
        self.assertEqual(self.send("N2Q"), [])

    def test_audio_disconnected_and_recovered(self):
        self.boot()
        self.execute.side_effect = [OSError(), (2, 999, False), (0, 60, False)]
        for t, reply in enumerate(([b"N2V 999 0\n"], [], [b"N2V 060 0\n"])):
            self.clock.return_value = t
            self.assertEqual(self.send("N2Q"), reply)
        self.assertEqual(self.bridge.received, 1)

    def test_expired_click_does_not_block_new_click(self):
        self.boot()
        self.bridge.authorize(0)
        self.clock.return_value = 3
        self.bridge.authorize(2)
        self.send("N2T 0001 2")
        self.execute.assert_called_once_with(2)

    def test_double_click_launch(self):
        self.boot()
        for i in (1, 2, 3):
            self.clock.return_value = i * .55
            self.bridge.authorize(7)
            response = self.send(f"N2T {i:04} 7")
            if i == 2:
                self.assertEqual(response, [b"N2R 0002 7 2 060 0\n"])
        self.assertEqual(self.execute.call_count, 2)

    def test_error_and_wrap(self):
        self.boot()
        self.bridge.expected = 9999
        self.execute.side_effect = [OSError("mock"), (0, 100, True)]
        self.bridge.authorize(0)
        with patch("builtins.print"):
            self.assertEqual(self.send("N2T 9999 0"), [b"N2R 9999 0 3 060 0\n"])
        self.bridge.authorize(1)
        self.assertEqual(self.send("N2T 0001 1"), [b"N2R 0001 1 0 100 1\n"])


class DeviceControls(unittest.TestCase):
    def setUp(self):
        self.state = (0, "1/2 FONES")
        self.execute = Mock(return_value=(0, 40, False))
        self.clock = Mock(return_value=0)
        self.b = c.Controls(self.execute, self.clock, lambda: self.state)
        self.assertEqual(self.b.process("N2T 0000 9")[1], b"N2D 0 1/2 FONES\n")
        self.execute.reset_mock()

    def tap(self, seq, key):
        self.b.authorize(key)
        return self.b.process(f"N2T {seq:04} {key}")

    def test_mic_missing_and_external_change(self):
        self.state = (2, "1/2 FONES")
        self.assertEqual(self.tap(1, "M"), [b"N2R 0001 M 2 040 0\n", b"N2D 2 1/2 FONES\n"])
        self.state = (1, "1/2 FONES")
        self.assertEqual(self.tap(2, "M")[0], b"N2R 0002 M 2 040 0\n")
        self.execute.assert_not_called()
        self.assertEqual(self.tap(3, "M")[0], b"N2R 0003 M 0 040 0\n")
        self.execute.assert_called_once_with("M")

    def test_output_requires_click_and_limits_repeats(self):
        self.assertEqual(self.b.process("N2T 0001 O")[0], b"N2R 0001 O 2 040 0\n")
        self.assertEqual(self.b.process("N2T 0002 O HDMI"), [])
        self.assertEqual(self.tap(2, "O")[0], b"N2R 0002 O 0 040 0\n")
        self.assertEqual(self.tap(3, "O")[0], b"N2R 0003 O 2 040 0\n")
        self.execute.assert_called_once_with("O")

    def test_external_changes_do_not_require_volume_change(self):
        self.state = (1, "2/2 HDMI")
        self.assertEqual(self.b.process("N2Q"), [b"N2D 1 2/2 HDMI\n"])
        self.clock.return_value = 1
        self.assertEqual(self.b.process("N2Q"), [])
        self.b.process("N2K")
        self.assertEqual(self.b.displayed, 1)

    def test_labels_and_rotation(self):
        items = [("1", "Alto-falantes (Áudio HD)"), ("2", "HDMI\n" + "x"*70)]
        self.assertEqual(devices.output_label(items, "1"), "1/2 ALTO-FALANTES (AUDIO HD)")
        self.assertEqual(len(devices.output_label(items, "2")), 45)
        self.assertNotIn("\n", devices.output_label(items, "2"))
        self.assertEqual(devices.next_output(items, "2"), "1")
        self.assertEqual(devices.next_output(items, "1"), "2")
        self.assertIsNone(devices.next_output(items[:1], "1"))
        self.assertIsNone(devices.next_output([], "1"))
        self.assertIsNone(devices.next_output(items, "removed"))

    @patch("audio_devices.invoke")
    @patch("audio_devices.endpoint")
    @patch("audio_devices.muted")
    def test_capture_mute_verified(self, muted, endpoint, invoke):
        endpoint.return_value = nullcontext("mic")
        muted.side_effect = [False, True, True, False, False, False]
        self.assertTrue(devices.toggle_microphone())
        self.assertTrue(devices.toggle_microphone())
        self.assertFalse(devices.toggle_microphone())
        endpoint.assert_called_with(devices.CAPTURE)
        self.assertEqual([x.args[3] for x in invoke.call_args_list], [1, 0, 1])

    def test_partial_output_failure_rolls_back(self):
        roles = {0: "a", 1: "a", 2: "calls"}
        def apply(policy, role, value):
            if role == 1:
                raise OSError("mock")
            roles[role] = value
        with patch("audio_devices.default_id", side_effect=lambda enum, role: roles[role]), \
             patch("audio_devices.set_default", side_effect=apply):
            with self.assertRaises(OSError):
                devices.change_roles(None, None, {0: "b", 1: "b"})
        self.assertEqual(roles, {0: "a", 1: "a", 2: "calls"})

    @patch("controls.volume", return_value=(40, False))
    @patch("controls.switch_output", return_value=False)
    def test_single_output_unavailable(self, switch, volume):
        self.assertEqual(c.windows_action("O"), (2, 40, False))


class Actions(unittest.TestCase):
    def test_media(self):
        manager, session = Mock(), Mock()
        manager.request_async = AsyncMock(return_value=manager)
        manager.get_current_session.return_value = None
        self.assertEqual(asyncio.run(c.transport(4, manager)), c.NO_SESSION)
        manager.get_current_session.return_value = session
        for i, name in enumerate(["try_skip_previous_async", "try_toggle_play_pause_async", "try_skip_next_async"], 3):
            fn = AsyncMock(side_effect=[True, False])
            setattr(session, name, fn)
            self.assertEqual(asyncio.run(c.transport(i, manager)), c.OK)
            self.assertEqual(asyncio.run(c.transport(i, manager)), c.UNAVAILABLE)
            self.assertEqual(fn.await_count, 2)

    @patch("controls.volume", side_effect=OSError)
    @patch("controls.subprocess.Popen")
    def test_apps_without_audio(self, popen, volume):
        for i, exe in enumerate(["calc.exe", "notepad.exe", "explorer.exe"], 6):
            self.assertEqual(c.windows_action(i), (0, 999, False))
            args, kw = popen.call_args
            self.assertEqual(len(args[0]), 1)
            self.assertTrue(Path(args[0][0]).is_absolute())
            self.assertEqual(Path(args[0][0]).name, exe)
            self.assertFalse(kw["shell"])
        with self.assertRaises(ValueError):
            c.windows_action(10)
        self.assertEqual(popen.call_count, 3)
        self.assertEqual(c.windows_action(1), (c.UNAVAILABLE, 999, False))

    def test_level_limits(self):
        with patch("controls.invoke") as invoke:
            for level, expected in [(-.05, 0), (.5, .5), (1.05, 1)]:
                c.set_level(None, level)
                self.assertEqual(invoke.call_args.args[3], expected)


if __name__ == "__main__":
    unittest.main()
