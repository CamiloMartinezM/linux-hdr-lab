# Licensing and provenance

## Linux HDR Lab

The original tools, tests and documentation are licensed under the [GNU General Public License, version 3 only](LICENSE) (SPDX `GPL-3.0-only`). They are provided without warranty.

## Upstream patches and test media

The following materials retain their own license terms.

- [Mutter 51.2](https://github.com/GNOME/mutter/tree/51.2) · [GPL-2.0-or-later](LICENSES/GPL-2.0.txt). The patch changes [meta-multi-texture-format.c](https://github.com/GNOME/mutter/blob/51.2/src/compositor/meta-multi-texture-format.c) and [meta-shaped-texture.c](https://github.com/GNOME/mutter/blob/51.2/src/compositor/meta-shaped-texture.c) for P010 sampling and PQ reference white. Upstream notices include Barco NV (2018), Intel Corporation (2008), Red Hat, Inc. (2012), Canonical Ltd. (2021) and Neil Moore (2022). Changes prepared in December 2026.
- [mpv v0.41.0](https://github.com/mpv-player/mpv/tree/v0.41.0) · new contributions to the optional mpv patch are offered under the [GNU Lesser General Public License, version 2.1](LICENSES/LGPL-2.1.txt) or any later version (SPDX `LGPL-2.1-or-later`). The patch changes Wayland color description handling and adds an option. Changes prepared in December 2026. Preserve upstream notices and consult [mpv's per-file terms](https://github.com/mpv-player/mpv/blob/v0.41.0/Copyright) when building or distributing a player.
- The [public test clip](docs/media.md#public-motion-test) is provided separately by [SampleFiles](https://samplefiles.com/license/) under [CC0 1.0](LICENSES/CC0-1.0.txt). The offline signal is generated locally by this project.
- The [live-action stills](docs/media.md#live-action-scenes) come from *Meridian* (2016) and *Sparks* (2017) by Netflix via [Netflix Open Content](https://opencontent.netflix.com/) under [CC BY 4.0](LICENSES/CC-BY-4.0.txt). The tool resizes four frames, converts them to BT.2020 PQ and holds each for six seconds. Keep the source, credit, license link and a description of changes with any shared adaptation.

The [comparison](docs/demo.avif) and [scene reel](docs/scenes.avif) use those same Netflix frames. Both AVIFs resize the images, convert them to 10-bit BT.2020 PQ and add timed dissolves. The comparison includes virtual GNOME display captures, the project's gray pattern, interpolated brightness sweeps, labels and readouts. The graphics use Lato Semibold by Łukasz Dziedzic. [Preview details](docs/media.md#readme-previews)

No third-party executable, library, firmware, monitor profile, original TIFF or full video is distributed here. Check the applicable source, license and notice obligations before redistributing any built software.
