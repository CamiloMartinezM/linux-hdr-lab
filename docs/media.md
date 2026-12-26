# Two independent signals

## Offline comparison

`./hdr-lab compare` uses one display and two Wayland surfaces. mpv's direct video renderer presents a P010 buffer. The left side of that video is black. mpv draws a separate ARGB subtitle surface containing the left grays and all the labels. Changing the compositor's SDR reference should affect that surface. The five grays on the right are encoded into the PQ video itself. If you see only the right set, the control is missing. A single screenshot or a single encoded side-by-side movie would flatten the distinction.

[The generator](../hdr_lab/signals.py) applies the inverse [SMPTE ST 2084 EOTF](https://pub.smpte.org/pub/st2084/st2084-2014.pdf), scales the normalized signal to 10-bit video range 64–940 and rounds once. Both chroma planes stay at 512. The 8-bit sRGB values target the same light levels at a reference white of 203 cd/m². The [Wayland color-management protocol](https://wayland.app/protocols/color-management-v1) describes reference luminance and PQ defaults.

| Nominal cd/m² | Left sRGB code | Right 10-bit PQ code |
| ---: | ---: | ---: |
| 10 | 63 | 327 |
| 25 | 98 | 394 |
| 50 | 136 | 450 |
| 100 | 186 | 509 |
| 203 | 255 | 573 |

The columns should be roughly comparable near 203 cd/m² SDR white. Differences in viewing conditions, quantization and display processing remain possible. Watch **changes over time**. No exact visual match is required. Restoring white should restore the starting appearance.

`./hdr-lab generate` builds a temporary 1920×1080 lossless HEVC file. It decodes the first frame and compares every sample with the input. It also checks stream and frame tags with ffprobe. The high-peak range pattern used in [virtual tests](results.md) stays off the physical screen.

## Live-action scenes

The optional scenes are individual frames from *Meridian* (2016) and *Sparks* (2017) by Netflix. [Netflix Open Content](https://opencontent.netflix.com/) makes the frames available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The links below open the original 16-bit TIFFs.

| Start | Original frame | Source primaries | What to watch |
| --- | --- | --- | --- |
| 00:00 | [Meridian 05994](https://s3.amazonaws.com/download.opencontent.netflix.com/Meridian/tiffs/Meridian_UHD4k5994p_HDR_P3PQ_05994.tif) | P3-D65 | Face, lamp and white shirt |
| 00:06 | [Sparks 08200](https://s3.amazonaws.com/download.opencontent.netflix.com/sparks/HDR10_1000nit_PQ_2020_image_sequence/SPARKS_HDR10_4K_2020_PQ_1000nits_08200.tif) | BT.2020 | Sky, trees and a worker in silhouette |
| 00:12 | [Sparks 06250](https://s3.amazonaws.com/download.opencontent.netflix.com/sparks/HDR10_1000nit_PQ_2020_image_sequence/SPARKS_HDR10_4K_2020_PQ_1000nits_06250.tif) | BT.2020 | Sparks and their reflection on steel |
| 00:18 | [Meridian 10450](https://s3.amazonaws.com/download.opencontent.netflix.com/Meridian/tiffs/Meridian_UHD4k5994p_HDR_P3PQ_10450.tif) | P3-D65 | Shadows on the face and the bright window |

`./hdr-lab sample --scenes` downloads and verifies [these four frames](../hdr_lab/scenes.py). It keeps the original filenames under `$XDG_CACHE_HOME/linux-hdr-lab` or `~/.cache/linux-hdr-lab`. If a file is corrupt, remove just that TIFF and rerun the command. It reuses the other verified frames.

`./hdr-lab compare --scenes` and `./hdr-lab play --scenes` verify the cached files before decoding. FFmpeg interprets full-range RGB PQ according to the source sequence, converts the primaries where needed, resizes to fit 1920 × 1080, pads the wider frames and converts to narrow-range 10-bit 4:2:0 BT.2020 PQ. The tool encodes those samples losslessly in a temporary 24-second HEVC video. No audio, tone mapping or saturation boost is added. Reusing the same frame keeps the light level of the source fixed during each adjustment.

In the live comparison, hold one picture with **Space**, change SDR white and restore it. The strip should respond independently of the picture. A recording combines the layers into one video. Watching a recording can show a previous result, but moving your brightness control during replay cannot repeat the two-surface test. Still frames also cannot test motion or flicker.

## README previews

The [30-second comparison](demo.avif) pairs captures from two isolated GNOME 51.2 displays. Each chapter sweeps SDR reference white from 203 to 101.5 cd/m² and back. The readout shows the compositor setting. It does not measure light coming from a panel.

For each chapter and build we captured 51 verified reference-white levels, one per percentage point from 50% to 100%. We ordered the captures by brightness and interpolated between adjacent samples for smooth playback. The sweep is edited for clarity. It cannot show how quickly the compositor responds to a keypress or whether a physical screen flickers. The first chapter uses the captured patch centers with larger labels. Short dissolves connect the chapters while reference white is back at 100%.

| Start | Test | What to watch |
| --- | --- | --- |
| 00:00 | mpv direct P010 | Both SDR groups dim. Only the far-right HDR group stays steady. |
| 00:06 | VLC 4, low light | The white shirt dims on the left. |
| 00:12 | mpv GPU Next, daylight | The sky and trees stay bright on the right. |
| 00:18 | VLC 4, welding | Compare the sparks and their reflections. |
| 00:24 | mpv direct P010 with player-side reference matching | Both sides already hold brightness. Look for a slight green cast on the left. |

The [12-second scene reel](scenes.avif) shows the four [Netflix frames](#live-action-scenes) without overlays. A new picture appears every three seconds. The scenes stay still between transitions so you can examine shadows and highlights.

Both [animated AVIFs](https://aomediacodec.github.io/av1-avif/) are 1280 × 720 at 60 fps, with 10-bit limited-range BT.2020 primaries, ST 2084 PQ transfer and BT.2020 non-constant luminance (CICP 9/16/9). The files preserve HDR. Browser support for animation and HDR output varies. A browser may show a still or map highlights to SDR. Use the live tests for your display and [the measured results](results.md) for numerical comparisons.

When replacing a preview, review every frame and its metadata for privacy, keep the [media credits](../NOTICE.md) and update [the public file check](../tools/check-public).

## Public motion test

The [SampleFiles 4K HDR10 MP4](https://samplefiles.com/video/mp4/sample-4k-10s-hdr10/) shows saturated color bars, moving detail and a running timecode. Its [publisher license](https://samplefiles.com/license/) specifies [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The file is fetched directly from the publisher on request. Test playback disables audio.

- [Direct MP4](https://samplefiles-cdn.com/video/mp4/sample-4k-10s-hdr10.mp4) · 10 seconds · 3840 × 2160 at 30 fps
- AV1 Main, `yuv420p10le`, narrow range, BT.2020 non-constant luminance, ST 2084 PQ

Run `./hdr-lab sample` with curl and an AV1-capable ffprobe. It verifies the download, stream and first frame. Playback checks the cached file again. If the publisher replaces the clip, review its source, format and license before updating [the verification code](../hdr_lab/sample.py).

The clip lives at `~/.cache/linux-hdr-lab/sample-4k-10s-hdr10.mp4` by default. If you set `XDG_CACHE_HOME`, look under that cache root instead. Delete just the MP4 to discard the download or retry a corrupt file.

`./hdr-lab compare --clip` loops the original clip under a separate SDR strip. The moving marker and timecode belong to the video. The five gray tiles in the strip should respond to SDR brightness. The colored bars are useful to check visibility and motion, but cannot establish correct saturation or skin tones. Use the deterministic grays for quantitative comparisons.
