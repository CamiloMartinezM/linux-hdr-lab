# Troubleshoot the first failing step

## The HDR option is missing

1. Run `./hdr-lab doctor` in a terminal **on the target desktop**. A remote shell, container or sandbox can see a different environment. Use a Wayland session for these tests.
2. Select the correct monitor. Check HDR in its on-screen menu, use the preferred resolution, extend displays and try a direct connection. If necessary try a lower refresh rate temporarily to isolate bandwidth or adapter limitations. Restore your original settings after the test. A 4K input mode on a lower-resolution panel does not add physical pixels.
3. **HDR offered** reflects the active GNOME configuration. **HDR (BT.2100)** indicates the selected mode. A native SDR color mode is still SDR. Missing data can mean that the compositor uses another API or that Python lacks `gi.repository.Gio`. Check the display settings directly. Avoid editing monitor XML or enabling experimental flags from an unrelated GNOME release.

On KDE Plasma or another Wayland compositor, use its own display controls. After independently confirming HDR, try `./hdr-lab play --manual --clip` with the downloaded sample. The tool does not configure other desktops. Verify window placement yourself. A compositor may ignore a fullscreen output request. On GNOME, `--manual` cannot force a known SDR output into HDR.

## A tool or codec is missing

Use your distribution's package manager to look up the tools. For example, on Fedora the following queries list available packages and providers. These queries may refresh package metadata.

```sh
dnf info python3-gobject mpv ffmpeg-free curl libva-utils
dnf provides '*/bin/ffprobe'
```

- Python 3.10+ and the standard library run the CLI. The launcher uses the system Python. PyGObject enables GNOME detection. Check distribution packages for mpv, ffmpeg, ffprobe and curl. FFmpeg packages sometimes omit the libx265 encoder. Playback of the public clip only requires an AV1 decoder, ffprobe, a supported player and a working graphics path. Curl is used for the initial fetch.
- Check `mpv --no-config --vo=help`, `mpv --no-config --hwdec=help`, `ffmpeg -hide_banner -encoders` and `vainfo` locally. Look for an HEVC Main 10 or AV1 Profile 0 decode entry for the relevant test. Advertised features are only a starting point. Verify actual playback.
- With VA-API unavailable, try `./hdr-lab play --clip`. Press **f** in mpv to switch to a window. Keep it entirely on the HDR display with an ordinary SDR window beside it. A GPU-rendered subtitle may be blended into the video, so this tool reserves the independent gray strip for the direct renderer. See [mpv's output and color options](https://mpv.io/manual/stable/).
- Avoid replacing packages until you know which component is missing. Do not mix unknown driver libraries with the desktop session.

## The report says unverified

The client probe follows named BT.2020 primaries and the PQ transfer function through image creation, a ready event, assignment and a commit on the same Wayland surface. It also looks for P010 plus limited-range BT.2020 or an HDR10 packed 10-bit Vulkan swapchain. It observes one playback interval. It cannot prove the path stayed unchanged on every frame. See [color management](https://wayland.app/protocols/color-management-v1) and [color representation](https://wayland.app/protocols/color-representation-v1).

An ICC profile, a different valid description, unrecognized log wording, missing debug traces or another renderer can produce an inconclusive result. Check player versions and the Wayland path. A compositor advertising support and an application **using** that support are different checks. Do not force an SDR source to carry a PQ tag to make the check pass.

On a hybrid laptop the monitor, decoder and Vulkan renderer can use different GPUs. Inspect `vulkaninfo --summary` and `vainfo` privately. If the correct installed ICD manifest is known, compare one run with `VK_DRIVER_FILES` set **only for that command**. For example, on a system where the tested Mesa Radeon manifest exists and drives that output, try the following command.

```sh
VK_DRIVER_FILES=/usr/share/vulkan/icd.d/radeon_icd.x86_64.json ./hdr-lab play --clip
```

Other systems need their own driver selection. Keep the default if it works. Avoid exporting this globally.

## VLC

The tested [VLC 4 revision](https://github.com/videolan/vlc/tree/53e81c5d2dfab87729c031eb99066e35636e8e72) had Qt on Wayland, [Vulkan WSI](https://github.com/videolan/vlc/blob/53e81c5d2dfab87729c031eb99066e35636e8e72/modules/video_output/wayland/vulkan.c) and [libplacebo output](https://github.com/videolan/vlc/blob/53e81c5d2dfab87729c031eb99066e35636e8e72/modules/video_output/libplacebo/display.c). The tested VLC 3 builds did not provide this path. Check which executable you are running before changing software. Keep any development build separate.

```sh
./hdr-lab play --player vlc --clip
```

The CLI uses `vlc` on PATH. For a trusted private prefix with `bin/vlc` and `lib/vlc`, set `HDR_LAB_VLC_PREFIX` for the invocation. It uses temporary settings, no media library and automatic color hints. On a multi-monitor desktop, pass `--manual` and check the display yourself. If VLC starts paused before presenting a frame, its selected swapchain may appear in the logs without a committed image. The test allows initial playback and holds the last static frame. Close VLC to finish the check.

## Everything dims or the colors seem wrong

- Compare **the same control** on the same output. A monitor control, DDC/CI utility, laptop backlight, automatic brightness, dynamic contrast, local dimming and panel power limiting can affect both sides independently of the compositor.
- Check for player profiles, tone mapping, color filters, night light and shell extensions. Record previous values before temporarily changing any. A more saturated SDR presentation is an unreliable reference for a different HDR grade.
- If the direct path alone tints grays, use the stock Vulkan path as a low-risk alternative and verify PQ. If both respond to the desktop white control, reproduce in [the virtual experiment](experiment.md) before considering source changes.
- If playback is correct, reuse the working path for trusted local content. For example, with an absolute path in `VIDEO`, these commands use ordinary audio and leave existing configuration files untouched. Run **one** at a time.

```sh
mpv --no-config --vo=gpu-next --gpu-api=vulkan --gpu-context=waylandvk \
    --target-colorspace-hint=yes -- "$VIDEO"

mpv --no-config --vo=dmabuf-wayland --hwdec=vaapi --hwdec-software-fallback=no -- "$VIDEO"
```

Test fullscreen and windowed modes separately. A direct scanout path can bypass composition. If the issue only occurs inside a browser or protected stream, verify that application's own decode and output path separately.

## Keep the working player settings

If the clean Vulkan test passes, you can opt into that renderer for selected files. Back up your mpv configuration first. Append this [named profile](https://mpv.io/manual/stable/#profiles) **at the end** of the existing mpv configuration, typically `~/.config/mpv/mpv.conf`. Choose a different name if that profile already exists.

```ini
[hdr-wayland]
vo=gpu-next
gpu-api=vulkan
gpu-context=waylandvk
target-colorspace-hint=yes
```

Use `mpv --profile=hdr-wayland -- "$VIDEO"` with an absolute path in `VIDEO`. Other settings and scripts can still affect playback. Compare with the clean invocation above if results differ. If the **direct** test worked better, replace the four option lines with `vo=dmabuf-wayland`, `hwdec=vaapi` and `hwdec-software-fallback=no` on separate lines. This profile needs compatible hardware decoding for every file you use it with.

Omit the profile flag to return to normal playback. Remove the added section to undo the configuration change. Recheck after a driver, compositor or player upgrade.
