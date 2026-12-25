import unittest
import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch

import reposts as app


def menu(*labels):
    root = ET.Element("hierarchy")
    for label in ("Copy link", "Send to", *labels):
        ET.SubElement(
            root,
            "node",
            {
                "package": "com.zhiliaoapp.musically",
                "content-desc": label,
                "class": "android.widget.Button",
                "enabled": "true",
                "clickable": "true",
                "bounds": "[16,1225][128,1372]",
            },
        )
    return root


class Test(unittest.TestCase):
    def test_wrong(self):
        foreign = menu("Delete repost")
        foreign[-1].set("package", "other")
        for r in [
            foreign,
            menu("Repost"),
            menu("Delete repost", "Delete repost"),
            menu("Delete"),
        ]:
            with self.assertRaises(RuntimeError):
                app.action(r, "Delete repost")

    def test_limit(self):
        step = Mock()
        app.batch(500, step, lambda n: None)
        self.assertEqual(step.call_count, 500)
        with self.assertRaises(ValueError):
            app.batch(501, step, print)
        self.assertEqual(step.call_count, 500)

    def test_ready_without_timer(self):
        with (
            unittest.mock.patch.object(
                app, "screen", return_value=menu("Delete repost")
            ),
            unittest.mock.patch.object(app.time, "sleep") as wait,
        ):
            self.assertEqual(app.ready(app.delete_point), (72, 1298))
            wait.assert_not_called()

    def test_transition(self):
        with (
            unittest.mock.patch.object(app, "reader", True),
            unittest.mock.patch.object(
                app, "screen", side_effect=[menu(), menu("Delete repost")]
            ),
        ):
            self.assertEqual(app.ready(app.delete_point), (72, 1298))

    def test_once(self):
        tap = Mock()
        app.remove(menu("Delete repost"), tap)
        tap.assert_called_once_with(72, 1298)
        with self.assertRaises(RuntimeError):
            app.remove(menu("Repost"), tap)
        self.assertEqual(tap.call_count, 1)

    def test_video_start(self):
        video = menu("Share video. 42 shares")
        video.remove(video[0])
        video.remove(video[0])
        video[0].set("bounds", "[608,1262][720,1367]")
        with (
            patch.object(app, "screen", return_value=video),
            patch.object(app, "tap") as tap,
        ):
            self.assertEqual(app.start(), "video")
            tap.assert_not_called()

    def test_missed_swipe(self):
        with (
            patch.object(app, "command") as cmd,
            patch.object(app, "ready", return_value=(664, 1314)),
            patch.object(
                app, "share", side_effect=[menu("Repost"), menu("Delete repost")]
            ),
            patch.object(app.time, "sleep"),
        ):
            result = app.next_menu()
            self.assertEqual(app.delete_point(result), (72, 1298))
            self.assertEqual(
                [c.args[0] for c in cmd.call_args_list], ["swipe", "keyevent", "swipe"]
            )

    def test_missed_share(self):
        with (
            patch.object(
                app,
                "ready",
                side_effect=[
                    (664, 1314),
                    RuntimeError("missing"),
                    (664, 1314),
                    menu("Delete repost"),
                ],
            ),
            patch.object(app, "tap") as tap,
        ):
            self.assertEqual(app.delete_point(app.share()), (72, 1298))
            self.assertEqual(tap.call_count, 2)

    def test_stuck(self):
        with (
            patch.object(app, "command") as cmd,
            patch.object(app, "ready", return_value=(664, 1314)),
            patch.object(app, "share", return_value=menu("Repost")),
            patch.object(app.time, "sleep"),
        ):
            with self.assertRaises(RuntimeError):
                app.next_menu()
            self.assertLessEqual(cmd.call_count, 7)

    def test_open_menu_resume(self):
        with (
            patch.object(app, "screen", return_value=menu("Repost")),
            patch.object(app, "tap") as tap,
        ):
            self.assertEqual(app.start(), "skip")
            tap.assert_not_called()

    def test_wait_before_swipe(self):
        with (
            patch.object(app, "ready", side_effect=RuntimeError("loading")),
            patch.object(app, "command") as cmd,
            patch.object(app, "share", side_effect=RuntimeError("loading")),
        ):
            with self.assertRaises(RuntimeError):
                app.next_menu()
            cmd.assert_not_called()

    def test_wrong_display(self):
        with (
            unittest.mock.patch.object(
                app, "run", return_value="Physical size: 1080x2400"
            ),
            unittest.mock.patch.object(app, "tap") as tap,
        ):
            with self.assertRaises(RuntimeError):
                app.preflight()
            tap.assert_not_called()

    def test_check_only(self):
        with (
            unittest.mock.patch("sys.argv", ["reposts.py", "--check", "--standard"]),
            unittest.mock.patch.object(app, "preflight"),
            unittest.mock.patch.object(app.fcntl, "flock"),
            unittest.mock.patch.object(app, "start", return_value="grid"),
            unittest.mock.patch.object(
                app, "share", return_value=menu("Delete repost")
            ),
            unittest.mock.patch.object(app, "command"),
            unittest.mock.patch.object(app, "remove") as remove,
        ):
            app.main()
            remove.assert_not_called()


if __name__ == "__main__":
    unittest.main()
