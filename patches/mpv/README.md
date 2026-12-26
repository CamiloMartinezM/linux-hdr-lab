# 🧪 Optional mpv-only experiment

This is an earlier, narrower approach for a direct Wayland client on **stock** Mutter. The [patch](mpv-0.41.0-pq.patch) adds `--wayland-pq-absolute=yes`, off by default. When the compositor supports explicit luminances and reports a compatible PQ/BT.2020 reference, it asks Wayland to use that white for the video description. It leaves the decoded pixels and separate subtitle surface alone.

This approach can lag during a brightness change. Rounding and presentation timing can cause a small step or flicker. It cannot change P010 sampling in GNOME or correct other applications. Do not combine it with the compositor experiment or use it for the [reference results](../../docs/results.md).

## 🔧 Reproduce the build

Use a fresh [mpv v0.41.0](https://github.com/mpv-player/mpv/tree/v0.41.0) source tree outside this checkout with matching build dependencies. We tested the release archive from the mpv 0.41.0-10.fc45 source RPM. From the repository root, set `source_dir` to that extracted tree.

```sh
patch --dry-run --batch --forward -F0 -p1 -d "$source_dir" < patches/mpv/mpv-0.41.0-pq.patch
patch --batch --forward -F0 -p1 -d "$source_dir" < patches/mpv/mpv-0.41.0-pq.patch
meson setup "$source_dir/build" "$source_dir" --wrap-mode=nodownload \
    -Dwayland=enabled -Ddmabuf-wayland=enabled -Dvaapi=enabled -Dvaapi-wayland=enabled
ninja -C "$source_dir/build" mpv
"$source_dir/build/mpv" --no-config --list-options | grep wayland-pq-absolute
```

On a verified HDR display compare the same public sample twice. Run `./hdr-lab sample` first. The direct path needs VA-API AV1 10-bit decoding.

```sh
clip="${XDG_CACHE_HOME:-$HOME/.cache}/linux-hdr-lab/sample-4k-10s-hdr10.mp4"
for setting in no yes; do
    "$source_dir/build/mpv" --no-config --no-audio --vo=dmabuf-wayland \
        --hwdec=vaapi --hwdec-software-fallback=no --loop-file=inf \
        --wayland-pq-absolute="$setting" -- "$clip"
done
```

Use a separate SDR window on the same display. Record the initial brightness, lower and restore it during each run, and press **q** to finish each pass. A new option appearing in help is only a build check. Verify the behavior independently. Close the private player and return to the distribution binary to undo the experiment. No installation is required.
