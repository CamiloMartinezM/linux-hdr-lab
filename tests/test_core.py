# SPDX-License-Identifier: GPL-3.0-only
"""Offline behavior checks. No system configuration, player, media or network required."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from hdr_lab import cli, desktop, players, sample, scenes, signals


def monitor(connector: str, mode: int, current: bool = True) -> desktop.Monitor:
    """Simulate a display with private metadata the CLI must discard."""
    spec = (connector, "PRIVATE_VENDOR", "PRIVATE_PRODUCT", "PRIVATE_SERIAL")
    modes: list[desktop.Mode] = [("PRIVATE_ID", 1920, 1080, 59.944, 1, [], {"is-current": current})]
    props: desktop.Properties = {
        "supported-color-modes": [0, 1],
        "color-mode": mode,
        "display-name": "PRIVATE_LABEL",
    }
    return spec, modes, props


class Desktop(unittest.TestCase):
    def setUp(self) -> None:
        env = patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "test"})
        env.start()
        self.addCleanup(env.stop)

    def test_missing_gio_leaves_display_unconfirmed(self) -> None:
        with patch.object(desktop, "import_module", side_effect=ImportError):
            self.assertIsNone(desktop.monitors())

    def test_only_active_modes_and_safe_fields(self) -> None:
        outputs = desktop.sanitize(
            [
                monitor("eDP-1", 0),
                monitor("DP-1", 1),
                monitor("PRIVATE_CUSTOM", 1),
                monitor("DP-3", 1, False),
            ]
        )
        self.assertNotIn("PRIVATE", json.dumps(outputs))
        self.assertEqual(len(outputs), 3)
        self.assertEqual(outputs[1]["hz"], 59.94)
        self.assertIsNone(outputs[-1]["output"])
        self.assertEqual(desktop.choose(outputs, "DP-1", False), "DP-1")

    def test_one_active_hdr_output(self) -> None:
        outputs = desktop.sanitize([monitor("eDP-1", 2), monitor("HDMI-A-1", 1)])
        self.assertEqual(desktop.choose(outputs, None, False), "HDMI-A-1")
        with self.assertRaises(RuntimeError):
            desktop.choose(outputs, "eDP-1", True)

    def test_multiple_targets_require_selection(self) -> None:
        outputs = desktop.sanitize([monitor("DP-1", 1), monitor("DP-2", 1)])
        with self.assertRaises(RuntimeError):
            desktop.choose(outputs, None, False)
        self.assertEqual(desktop.choose(outputs, "DP-2", False), "DP-2")

    def test_unknown_requires_confirmation_and_wayland(self) -> None:
        with self.assertRaises(RuntimeError):
            desktop.choose(None, None, False)
        self.assertIsNone(desktop.choose(None, None, True))
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "x11"}), self.assertRaises(RuntimeError):
            desktop.choose(None, None, True)

    def test_banner_redaction(self) -> None:
        with (
            patch("hdr_lab.desktop.shutil.which", return_value="mpv"),
            patch("hdr_lab.desktop.sp.run") as run,
        ):
            run.return_value.stdout = "mpv v0.41.0 PRIVATE BUILD\nunrelated 90.2"
            self.assertEqual(desktop.version("mpv", []), "0.41.0")


class Commands(unittest.TestCase):
    def test_generate_stops_before_display_selection(self) -> None:
        with (
            patch.object(cli, "reference") as generate,
            patch.object(desktop, "monitors") as monitors,
            patch.object(players, "run") as run,
        ):
            cli.dispatch(cli.parser().parse_args(["generate"]))
            generate.assert_called_once()
            monitors.assert_not_called()
            run.assert_not_called()

    def test_missing_player_pipe_stops_child(self) -> None:
        with patch("hdr_lab.players.sp.Popen") as popen:
            proc = popen.return_value.__enter__.return_value
            proc.stdout = None
            with self.assertRaisesRegex(RuntimeError, "pipe"):
                players.run("mpv", Path("test.mp4"), Path("."))
            proc.kill.assert_called_once()

    def test_compare_scenes_keeps_separate_strip_and_target(self) -> None:
        with (
            patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "test"}),
            patch.object(desktop, "monitors", return_value=desktop.sanitize([monitor("DP-1", 1)])),
            patch.object(scenes, "reel", return_value=Path("scenes.mp4")),
            patch.object(signals, "subtitles") as strip,
            patch.object(players, "run") as run,
            redirect_stdout(io.StringIO()),
        ):
            cli.dispatch(cli.parser().parse_args(["compare", "--scenes"]))
            work = strip.call_args.args[0]
            strip.assert_called_once_with(work, clip=True, title="PQ scenes")
            run.assert_called_once_with(
                "direct", Path("scenes.mp4"), work, output="DP-1", pair=True, paused=False
            )

    def test_media_choices_are_exclusive(self) -> None:
        for action in ("play", "compare"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                cli.parser().parse_args([action, "--clip", "--scenes"])
            self.assertEqual(failure.exception.code, 2)


class Fixtures(unittest.TestCase):
    def test_signal_math(self) -> None:
        self.assertEqual(list(map(signals.pq_limited, signals.LEVELS)), [327, 394, 450, 509, 573])
        self.assertEqual(list(map(signals.srgb, signals.LEVELS)), [63, 98, 136, 186, 255])
        self.assertEqual((signals.pq_limited(0), signals.pq_limited(10000)), (64, 940))

    def test_pq_frame_has_empty_left_half_and_neutral_chroma(self) -> None:
        data = signals.frame("pq")
        self.assertEqual(len(data), 1920 * 1080 * 3)
        centers = [2 * (540 * 1920 + x) for x in signals.CENTERS]
        self.assertEqual(
            [int.from_bytes(data[i : i + 2], "little") for i in centers],
            [64] * 5 + [327, 394, 450, 509, 573],
        )
        self.assertEqual(data[1920 * 1080 * 2 :], b"\x00\x02" * (1920 * 540))

    def test_independent_sdr_layer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for clip in [False, True]:
                signals.subtitles(work, clip=clip)
                labels = (work / "sdr.ass").read_text()
                self.assertIn("3F3F3F", labels)
                self.assertIn("FFFFFF", labels)
                self.assertIn("PQ color bars" if clip else "PQ video", labels)
            args, env = players.command("direct", work / "test.mp4", work, pair=True, paused=False)
            self.assertIn("--loop-file=inf", args)
            self.assertIn("--sub-file=" + str(work / "sdr.ass"), args)
            self.assertIn("--hwdec-software-fallback=no", args)
            self.assertNotIn("DISPLAY", env)
            with self.assertRaises(RuntimeError):
                players.command("mpv", work / "pq.mkv", work, pair=True)


class Sample(unittest.TestCase):
    def test_scene_playback_requires_pinned_local_frames(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}),
            patch("hdr_lab.scenes.sp.run") as run,
        ):
            work = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "sample --scenes"):
                scenes.reel(work)
            for scene in scenes.SCENES:
                asset = replace(scene.asset, size=3, sha256=hashlib.sha256(b"abc").hexdigest())
                path = sample.cache(asset)
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(b"abc")
                self.assertEqual(sample.get(asset=asset), path)
                path.write_bytes(b"bad")
                with self.assertRaisesRegex(RuntimeError, "checksum"):
                    sample.get(download=True, asset=asset)
            run.assert_not_called()

    def test_refuse_wrong_bytes_before_decode(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(sample, "verify_tags") as probe,
        ):
            path = Path(tmp) / "test"
            path.write_bytes(b"abc")
            clip = replace(sample.CLIP, size=3)
            with self.assertRaises(RuntimeError):
                sample.verify(path, clip)
            probe.assert_not_called()
            sample.verify(path, replace(clip, sha256=hashlib.sha256(b"abc").hexdigest()))
            probe.assert_called_once_with(path, public=True)

    def test_player_never_downloads_or_overwrites(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}),
            patch("hdr_lab.sample.sp.run") as run,
        ):
            with self.assertRaises(RuntimeError):
                sample.get()
            path = sample.cache()
            path.parent.mkdir()
            path.write_bytes(b"unexpected")
            with self.assertRaises(RuntimeError):
                sample.get(download=True)
            self.assertEqual(path.read_bytes(), b"unexpected")
            run.assert_not_called()

    def test_reject_checkout_cache(self) -> None:
        with (
            patch.dict(os.environ, {"XDG_CACHE_HOME": str(Path(__file__).resolve().parent)}),
            self.assertRaises(RuntimeError),
        ):
            sample.cache()

    def test_reject_mismatch_on_either_layer(self) -> None:
        stream: dict[str, object] = {**sample.FORMAT, "codec_name": "av1", "width": 3840, "height": 2160}
        with patch("hdr_lab.sample.sp.run") as run:
            for tag in ("frames", "streams"):
                doc: dict[str, list[dict[str, object]]] = {
                    "streams": [dict(stream)],
                    "frames": [dict(sample.FORMAT)],
                }
                doc[tag][0]["color_transfer"] = "bt709"
                run.return_value.stdout = json.dumps(doc)
                with self.assertRaises(RuntimeError):
                    sample.verify_tags(Path("mock"), public=True)


if __name__ == "__main__":
    unittest.main()
