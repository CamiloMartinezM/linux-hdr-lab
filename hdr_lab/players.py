# SPDX-License-Identifier: GPL-3.0-only
"""Player arguments and a narrow, in-memory parser for Wayland client traces."""

import os
import re
import subprocess as sp
from pathlib import Path


class Evidence:
    """Follow a single player's description from named parameters through surface commit."""

    def __init__(self) -> None:
        self.creators: dict[str, set[str]] = {}
        self.descriptions: dict[str, bool] = {}
        self.ready: set[str] = set()
        self.surfaces: dict[str, str] = {}
        self.pending: dict[str, bool] = {}
        self.representations: dict[str, str] = {}
        self.limited_surfaces: set[str] = set()
        self.committed = False
        self.p010 = self.limited = self.vulkan = False

    def feed(self, line: str) -> None:
        """Keep only protocol object references and capability flags, never log lines."""
        if "VO: [dmabuf-wayland]" in line and "vaapi[p010]" in line:
            self.p010 = True
        if "UNORM_PACK32 + VK_COLOR_SPACE_HDR10_ST2084_EXT" in line and "10G10" in line:
            self.vulkan = True
        line = line.replace("@", "#")
        if "->" not in line:
            match = re.search(r"wp_image_description_v1#(\d+)\.ready2?\(", line)
            if match and match[1] in self.descriptions:
                self.ready.add(match[1])
            return
        msg = line.split("->", 1)[1].strip()
        match = re.match(
            r"wp_color_manager_v1#\d+\.get_surface\(new id "
            r"wp_color_management_surface_v1#(\d+), wl_surface#(\d+)\)",
            msg,
        )
        if match:
            self.surfaces[match[1]] = match[2]
            self.pending.pop(match[2], None)
        match = re.match(
            r"wp_color_representation_manager_v1#\d+\.get_surface\(new id "
            r"wp_color_representation_surface_v1#(\d+), wl_surface#(\d+)\)",
            msg,
        )
        if match:
            self.representations[match[1]] = match[2]
            self.limited_surfaces.discard(match[2])
        match = re.match(
            r"wp_color_representation_surface_v1#(\d+)\.set_coefficients_and_range\((.+)\)", msg
        )
        if match and match[1] in self.representations:
            surface = self.representations[match[1]]
            if match[2] == "6, 2":
                self.limited_surfaces.add(surface)
            else:
                self.limited_surfaces.discard(surface)
        match = re.match(r"wp_image_description_v1#(\d+)\.destroy\(\)", msg)
        if match:
            self.ready.discard(match[1])
            self.descriptions.pop(match[1], None)
        match = re.match(r"wp_image_description_creator_params_v1#(\d+)\.(.*)", msg)
        if match:
            creator, operation = match.groups()
            values = self.creators.setdefault(creator, set())
            if operation in ("set_primaries_named(6)", "set_tf_named(11)"):
                values.add(operation)
            created = re.fullmatch(r"create\(new id wp_image_description_v1#(\d+)\)", operation)
            if created:
                self.descriptions[created[1]] = len(values) == 2
                self.ready.discard(created[1])
                del self.creators[creator]
        match = re.match(
            r"wp_color_management_surface_v1#(\d+)\."
            r"set_image_description\(wp_image_description_v1#(\d+),",
            msg,
        )
        if match and match[1] in self.surfaces:
            ref = match[2]
            self.pending[self.surfaces[match[1]]] = ref in self.ready and self.descriptions.get(ref, False)
        match = re.match(r"wp_color_management_surface_v1#(\d+)\.(?:un)?set_image_description\(\)", msg)
        if match and match[1] in self.surfaces:
            self.pending.pop(self.surfaces[match[1]], None)
        match = re.match(r"wl_surface#(\d+)\.commit\(", msg)
        if match and self.pending.pop(match[1], False):
            self.committed = True
            self.limited |= match[1] in self.limited_surfaces

    def confirmed(self, player: str) -> bool:
        """Require separate transport evidence from the player for this test."""
        return self.committed and ((self.p010 and self.limited) if player == "direct" else self.vulkan)


def command(
    player: str,
    path: Path,
    work: Path,
    *,
    output: str | None = None,
    pair: bool = False,
    paused: bool = True,
    sdr: bool = False,
) -> tuple[list[str], dict[str, str]]:
    """Build an isolated player invocation. Never inject color corrections."""
    env = dict(os.environ, WAYLAND_DEBUG="client")
    for key in ("DISPLAY", "XAUTHORITY", "MPV_HOME", "FFREPORT", "G_MESSAGES_DEBUG"):
        env.pop(key, None)
    if pair and player != "direct":
        raise RuntimeError("The side-by-side test needs separate Wayland surfaces.")
    if player == "vlc":
        if output:
            raise RuntimeError("VLC chooses its own monitor. Use mpv to target a connector.")
        binary = "vlc"
        prefix = os.environ.get("HDR_LAB_VLC_PREFIX")
        if prefix:
            base = Path(prefix).resolve()
            binary = str(base / "bin/vlc")
            env["LD_LIBRARY_PATH"] = f"{base}/lib:{base}/lib/vlc"
        for key in ("VLC_PLUGIN_PATH", "VLC_LIB_PATH", "VLC_DATA_PATH", "VLC_LIBEXEC_PATH"):
            env.pop(key, None)
        env["QT_QPA_PLATFORM"] = "wayland"
        for kind in ("CONFIG", "DATA", "CACHE", "STATE"):
            folder = work / kind
            folder.mkdir(mode=0o700, exist_ok=True)
            env["XDG_" + kind + "_HOME"] = str(folder)
        args = [
            binary,
            "-vv",
            "--no-one-instance",
            "--no-one-instance-when-started-from-file",
            "--no-qt-privacy-ask",
            "--no-metadata-network-access",
            "--qt-compositor=wayland",
            "--vout=libplacebo",
            "--pl-gpu=placebo_vk",
            "--vk-platform=vk_wl",
            "--pl-output-hint=0",
            "--no-audio",
            "--aout=dummy",
            "--no-media-library",
            "--no-spu",
            "--no-video-title-show",
            "--no-qt-fs-controller",
            "--no-osd",
            "--no-qt-video-autoresize",
            "--no-qt-titlebar",
            "--restore-playback-pos=0",
            "--no-drop-late-frames",
            "--fullscreen",
        ]
        args += ["--play-and-pause"] if paused else ["--play-and-exit"]
    else:
        args = [
            "mpv",
            "-v",
            "--no-config",
            "--no-load-scripts",
            "--no-ytdl",
            "--no-audio",
            "--no-osc",
            "--osd-level=0",
            "--no-input-terminal",
            "--no-resume-playback",
            "--no-save-position-on-quit",
            "--no-sub-auto",
            "--fullscreen",
            "--title=HDR Lab",
        ]
        if paused:
            args += ["--pause", "--keep-open=always"]
        if output:
            args.append("--fs-screen-name=" + output)
        if player == "direct":
            args += ["--vo=dmabuf-wayland", "--hwdec=vaapi", "--hwdec-software-fallback=no"]
        else:
            args += [
                "--vo=gpu-next",
                "--gpu-context=waylandvk",
                "--gpu-api=vulkan",
                "--target-colorspace-hint=no" if sdr else "--target-colorspace-hint=yes",
            ]
        if pair:
            args += ["--sub-ass-override=no", "--sub-file=" + str(work / "sdr.ass"), "--sid=1"]
            if not paused:
                args.append("--loop-file=inf")
        args.append("--")
    return [*args, str(path)], env


def run(
    player: str,
    path: Path,
    work: Path,
    *,
    output: str | None = None,
    pair: bool = False,
    paused: bool = True,
) -> None:
    """Drain traces locally and report only positive, scoped observations."""
    args, env = command(player, path, work, output=output, pair=pair, paused=paused)
    evidence = Evidence()
    with sp.Popen(args, env=env, stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.STDOUT) as proc:
        try:
            if proc.stdout is None:
                raise RuntimeError("Player output pipe is unavailable.")
            for line in proc.stdout:
                evidence.feed(line.decode("utf-8", "replace"))
        except BaseException:
            proc.kill()
            raise
        if proc.wait():
            raise RuntimeError("Playback failed. See docs/troubleshooting.md for player requirements.")
    print(
        "BT.2020 PQ description committed during playback —",
        "observed" if evidence.committed else "unverified",
    )
    if player == "direct":
        print(
            "P010 and limited BT.2020 signals —",
            "observed" if evidence.p010 and evidence.limited else "unverified",
        )
    else:
        print("10-bit HDR10 Vulkan swapchain —", "observed" if evidence.vulkan else "unverified")
    if not evidence.confirmed(player):
        raise RuntimeError("Inconclusive output. Check the player and compositor before judging the image.")
    print("Client signal verified. Panel brightness and color accuracy require separate checks.")
