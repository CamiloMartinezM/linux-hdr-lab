# 🖥️ Linux HDR Lab

<p align="center">
  <a href="#-first-run">First run</a> ·
  <a href="#-try-real-scenes">Real scenes</a> ·
  <a href="docs/results.md">Test results</a> ·
  <a href="docs/troubleshooting.md">Troubleshooting</a>
</p>

<p align="center">
  <img src="docs/demo.avif" alt="Five side-by-side GNOME tests. As SDR white drops, the HDR grays, white shirt, sky and sparks dim on stock GNOME and stay steady on the patched build. The last scene compares a subtle green tint.">
</p>

**Watch the HDR grays, then the white shirt.** On stock [GNOME](https://www.gnome.org/) 51.2 (left), both dimmed along with the desktop. On the right, a patch to [Mutter](https://gitlab.gnome.org/GNOME/mutter), GNOME's Wayland compositor, kept both steady.

The [two animations](docs/media.md#readme-previews) use 10-bit HDR AVIF at 60 fps. Your browser may tone-map them to SDR or show only the first frame. Run the [live test](#-first-run) to check your own display.

If your desktop looks washed out or dimming it also darkens a movie, check three things separately.

1. Does your desktop have HDR enabled on the right display?
2. Does your player send a 10-bit PQ image to the [Wayland](https://wayland.freedesktop.org/) compositor?
3. Can you change the brightness of ordinary SDR content while HDR levels stay steady?

Start with the unmodified desktop and player. The basic commands run from the checkout, leave your settings alone and never require root. The optional GNOME experiment is separate.

If you're using a coding assistant, point it to [AGENTS.md](AGENTS.md) and ask it to diagnose your HDR output and test the smallest reversible change. It can start with read-only checks.

## 🚀 First run

Open a terminal in your Wayland session. The offline comparison uses the following tools.

- [Python](https://www.python.org/) 3.10 or later, plus [PyGObject](https://pygobject.gnome.org/) for GNOME display detection.
- [mpv](https://mpv.io/) with `dmabuf-wayland` and [VA-API](https://github.com/intel/libva) decoding for HEVC Main 10.
- [FFmpeg](https://ffmpeg.org/) with `libx265` and [`ffprobe`](https://ffmpeg.org/ffprobe.html).

Package builds vary, even within a distribution. [Check available packages and codecs](docs/troubleshooting.md#a-tool-or-codec-is-missing).

```sh
./hdr-lab doctor
./hdr-lab generate
./hdr-lab compare
```

- **Doctor** lists active GNOME outputs, modes, tool versions and available renderers. On GNOME, open **Settings → Displays**, select the HDR screen, keep its preferred resolution and enable HDR. Run the check again. For multiple HDR screens use the connector it reports, for example `./hdr-lab compare --output DP-1`.
- **Generate** checks the color tags and verifies that the generated 10-bit samples survive a lossless encode and decode. The files are temporary.
- **Compare** opens two sets of five gray patches. The left set and labels are on an SDR surface. The right set is PQ video at nominal 10, 25, 50, 100 and 203 cd/m². No brightness filter is applied. [How the pattern works](docs/media.md)

Note the initial brightness. Change **only the desktop's SDR brightness or reference white** for that output, then restore it. On the tested GNOME HDR output the shell brightness slider adjusted reference white. A keyboard key might operate the laptop backlight or the monitor instead. Leave physical controls alone. Press **q** to close mpv and read the signal checks.

| What you see | What to do |
| --- | --- |
| Left changes, right stays steady | The tested path separates SDR and PQ. Keep it and skip the patch. |
| Both change | Verify the output, brightness control and PQ report first. Then try the other renderer below. |
| Dark grays have a green tint only in direct mode | Compare the same PQ patches with `./hdr-lab play`. Check the [P010 experiment](docs/experiment.md) if the difference persists. |
| No left patches, neither side changes, or the report says unverified | The test is inconclusive. [Troubleshoot the missing step](docs/troubleshooting.md) before changing the compositor. |

**Already working?** [Save the working path as an opt-in mpv profile](docs/troubleshooting.md#keep-the-working-player-settings).

**No VA-API or HEVC encoder?** The public clip plays through mpv's [Vulkan](https://www.vulkan.org/) renderer without needing libx265 or hardware decoding. Press **f** in mpv for a window next to ordinary SDR content. Other Wayland desktops can try `--manual` after checking HDR and window placement themselves. The GNOME patch only applies to [Mutter](https://gitlab.gnome.org/GNOME/mutter).

## 🎬 Try real scenes

<p align="center">
  <img src="docs/scenes.avif" alt="Four scenes without overlays. A man beside a lamp, a worker silhouetted against the sky, orange sparks on steel and a face beside a bright window.">
</p>

Both animations use frames from *Meridian* and *Sparks* by [Netflix Open Content](https://opencontent.netflix.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The frames are resized, converted to BT.2020 PQ and joined with short dissolves. [Source frames and conversion](docs/media.md#live-action-scenes)

```sh
./hdr-lab sample --scenes
./hdr-lab compare --scenes
./hdr-lab play --scenes
```

The first command downloads and verifies the four original HDR frames. The other two work offline with those files using FFmpeg with TIFF, `zscale` and `libx265`. In the live test each scene stays on screen for six seconds.

`compare --scenes` loops the pictures with a separate SDR gray strip. Watch the white shirt and the strip together. **Only the strip should dim.** Press **Space** to hold a scene and **q** to close. `play --scenes` runs once through mpv's Vulkan renderer. Add `--player vlc` to try the [VLC 4 path](docs/troubleshooting.md#vlc). Use the offline grays above for a numerical check.

## 🎞️ Try moving video

```sh
./hdr-lab sample
./hdr-lab play --clip
./hdr-lab compare --clip
```

Only `sample` requests a download. It verifies the [10-second 4K HDR10 AV1 clip](https://samplefiles.com/video/mp4/sample-4k-10s-hdr10/) and keeps it in your user cache. The [publisher dedicates it to the public domain under CC0](https://samplefiles.com/license/). Playback is silent.

`play --clip` runs once. `compare --clip` loops the PQ color bars with a separate strip of SDR grays at the bottom. Watch the grays while adjusting the same control. This second mode requires VA-API AV1 10-bit decoding. The offline pattern is the more precise brightness test. The colored bars help check motion, color and player negotiation.

| Command | Path under test |
| --- | --- |
| `./hdr-lab play` | Same five PQ levels on black using mpv GPU Next, Vulkan and Wayland. Look on the right. |
| `./hdr-lab play --player direct` | Same levels via VA-API P010, with no subtitle surface. |
| `./hdr-lab play --clip --player vlc` | Optional [VLC](https://www.videolan.org/vlc/) 4 development build with [libplacebo](https://libplacebo.org/), Vulkan and Wayland. [Setup and caveats](docs/troubleshooting.md#vlc) |

A successful report means the client committed a BT.2020 PQ description and logged matching 10-bit transport evidence during this test. It cannot certify the cable signal, panel depth, peak luminance or the creative intent of a scene. [Wayland specifies color per surface](https://wayland.app/protocols/color-management-v1), so an HDR file, a player badge or the monitor's HDR indicator alone cannot establish that the video arrived as HDR.

## 📊 What to expect compared with Windows

| Question | Windows | Linux and the GNOME configuration tested here |
| --- | --- | --- |
| Can I dim SDR separately? | The [external-display SDR slider](https://support.microsoft.com/en-us/windows/hardware/display-graphics/hdr-settings-in-windows) changes SDR relative to HDR. Built-in displays have different brightness controls. | Linux desktops choose their own policies. In [Mutter](https://gitlab.gnome.org/GNOME/mutter) 51.2, the [HDR brightness control](https://github.com/GNOME/mutter/blob/51.2/src/backends/meta-backlight-ref-white.c) changed the reference used in our composited SDR and PQ tests. The experiment kept PQ patches steady while SDR changed. |
| Can I calibrate highlights and adjust saturation? | The [Windows HDR Calibration app](https://support.microsoft.com/en-us/windows/hardware/display-graphics/calibrate-your-hdr-display-using-the-windows-hdr-calibration-app) provides guided patterns and a saturation adjustment on supported hardware. | The tested GNOME Displays panel lacked an equivalent guided HDR workflow. These signals can reveal a problem. Measuring luminance or validating color accuracy requires an instrument. |
| Does enabling HDR cover every application? | Windows also depends on the application, display and graphics path. | [GNOME's Wayland HDR support](https://release.gnome.org/48/) needs cooperating clients. The tested VLC 3 builds sent SDR via XWayland. Native mpv and a specific VLC 4 build sent PQ. Results can differ across versions, drivers, browsers and other compositors. |
| Does the fix cover every format? | Windows HDR support also varies by format and device. | We tested composited BT.2020 PQ. No claim is made for HLG, dynamic metadata, direct scanout, games, streaming DRM or automatic SDR-to-HDR conversion. The patch adds no calibration or metadata passthrough. |

**Result on the reference stack.** When virtual reference white dropped from 203 to 83 cd/m², the 100-nit PQ patch fell from code 129 to 107 on stock [Mutter](https://gitlab.gnome.org/GNOME/mutter). It held at 129 with the experiment. SDR still dimmed. A separate P010 conversion correction removed a small neutral-gray bias. The figures come from 8-bit readbacks of a virtual output. Physical panel luminance was outside the test. [Versions, exact results and limits](docs/results.md)

Colors that look more saturated can also reflect a wide-gamut display stretching SDR. Judge neutrals, retained highlights and the signal checks before changing saturation. This project leaves your picture presets and player configuration alone.

## 📚 Where to go next

- [Troubleshoot by symptom and get repeatable player commands](docs/troubleshooting.md)
- [Understand the reference signals, download and license](docs/media.md)
- [Reproduce the two GNOME issues and try a reversible fix](docs/experiment.md) on the **exact tested build only**. A failed compositor can end the session. No login changes happen during normal tests.
- [Agent workflow](AGENTS.md) for adapting the investigation to another computer

The [tested versions](docs/results.md) record one working setup. Check capabilities and retest after updates. A newer system may already solve the problem.

## 🤝 Contributing

Run the following checks from the checkout. The project settings cover the Python modules, tests and extensionless commands. Ruff, mypy and Pyright are development tools. Normal playback does not need them.

```sh
ruff check
ruff format --check
mypy
pyright
python3 -B -m unittest discover -s tests -v
./hdr-lab generate
tools/check-public
```

Review the files yourself. When reporting results, summarize the tests or review `./hdr-lab doctor --json`. Omit private paths, identifiers, display dumps, raw player traces and screenshots.

## 📜 License

The original tools, tests and documentation use [GNU GPLv3 only](LICENSE) (`GPL-3.0-only`).

The [Mutter](https://gitlab.gnome.org/GNOME/mutter) and [mpv](https://mpv.io/) patches retain their upstream terms. The moving bars are CC0. The Netflix frames used in the animations and the live scene test are CC BY 4.0. See [licensing and upstream credits](NOTICE.md) for details.

---

<div align="center">

If this tool helped you, consider giving it a ⭐ on [GitHub](https://github.com/CamiloMartinezM/linux-hdr-lab)

</div>
