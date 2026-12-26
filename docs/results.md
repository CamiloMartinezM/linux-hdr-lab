# Reference run

These observations belong to one tested stack. They are a reproduction target for the source experiment. The ordinary player checks use feature detection.

| Component | Observed configuration |
| --- | --- |
| Desktop | Fedora Workstation 45 x86_64, Linux 7.3.11, GNOME Shell and Mutter 51.2-1.fc45, Wayland |
| Graphics path | AMD Radeon 780M, Mesa RADV 26.3.2, libva 2.24.1 |
| Playback | mpv 0.41.0-10, libplacebo 7.360.1, FFmpeg 9.0.3 |
| Optional VLC | [4.0 development revision 53e81c5](https://github.com/videolan/vlc/tree/53e81c5d2dfab87729c031eb99066e35636e8e72), Qt on Wayland, Vulkan libplacebo, automatic output hint. A local desktop ID change separated launchers. |
| Physical context | External HDR display over DisplayPort, 2560×1440 at about 165 Hz, plus an SDR laptop panel |
| Measured output | Private 1920×1080 virtual GNOME PQ display. No light meter. |

## What we reproduced

We compiled [the Mutter patch](../patches/mutter/mutter-51.2-pq.patch) from the pinned upstream source and used the system players or the specified VLC 4 build. We checked which library each private Shell process loaded. Both runs used the same compositor stage white sequence **203 → 100 → 83 → 203 cd/m²**. The test samples the center of each patch through an RGBA8 framebuffer readback. The values below are **green channel codes from 0 to 255**. All observations returned to baseline when the reference was restored.

| Input | Stock at 203 | Stock at 83 | Patched at 203 | Patched at 83 |
| --- | --- | --- | --- | --- |
| SDR subsurface, five grays | 75 96 113 130 148 | 58 77 92 108 125 | 75 96 113 130 148 | 58 77 92 108 125 |
| mpv P010, five PQ grays | 77 96 112 129 148 | 60 77 91 107 125 | 77 96 112 129 148 | 77 96 112 129 148 |
| mpv Vulkan, five PQ grays | 76 96 112 129 148 | 60 77 92 107 125 | 76 96 112 129 148 | 76 96 112 129 148 |
| VLC 4 Vulkan, 100-nit patch | 129 | 107 | 129 | 129 |

On the direct P010 path the 10-nit patch at 203 white read **RGB (75, 77, 75)** on stock and **(77, 77, 77)** with the patch. This small measured bias explains a possible tint in neutrals. It cannot explain every perceived difference between SDR tone mapping and HDR color grading.

The candidate test requires PQ code stability, channel neutrality and expected levels within one 8-bit code. It requires the SDR controls to decrease at each downward step. The unmodified mpv Vulkan path uses an explicit SDR control with output hints disabled because an SDR file can otherwise be presented on a PQ surface. VLC also passed a separate SDR control and a PQ range pattern extending to the maximum encoded level.

The optional [CC0 clip](media.md#public-motion-test) produced a committed BT.2020 PQ description with P010 via mpv direct and a 10-bit HDR10 Vulkan swapchain via mpv GPU Next and VLC 4 in **both** sessions. The separate SDR strip responded during the loop. These are playback and negotiation checks. Moving frames were excluded from numerical comparisons.

## Limits of this evidence

- Earlier tests of VLC 3.0.24 in both Fedora and Flatpak builds used XWayland/OpenGL without a PQ surface. Changing the compositor did not turn that output into HDR. The packaging format alone does not determine support.
- The observed session on an external panel had no visible flicker during playback with the compositor change. This is a subjective observation. Neither the virtual readback nor a single display validates cadence, panel response, peak brightness or color accuracy elsewhere.
- The virtual renderer exercises composition. Hardware scanout, alternative drivers, full-range P010, other matrices, mixed-monitor transitions, games, HLG and dynamic metadata require their own checks. No comparison to measured Windows output was performed.
- The [guard test](../tools/test-session) used a temporary home and a transient linker-only service. It verified a single launch, disarm, fallback on changed files and an interrupted launch. It did not log anyone out or perform a new desktop login.

## Adding another run

Record the changed components, driver family, protocol path, controls, commands, observed values and skipped cases. Keep measurements tied to a build. On upgrades reproduce stock behavior again before considering a port. A stock pass is a useful result.
