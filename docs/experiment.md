# Optional GNOME source experiment

**A compositor failure can end your graphical session.** The default workflow makes no login changes. Run these steps only on a trusted local checkout. The build, virtual tests and optional one-start guard target the [exact Fedora packages in the reference run](results.md). Other systems should use the portable tests and investigate their own compositor.

## What changes

The [Mutter patch](../patches/mutter/mutter-51.2-pq.patch) has two independent parts in different files.

1. [P010 sampling](https://github.com/GNOME/mutter/blob/51.2/src/compositor/meta-multi-texture-format.c). P010 puts ten significant bits at the high end of each [16-bit word](https://learn.microsoft.com/en-us/windows/win32/medfound/10-bit-and-16-bit-yuv-video-formats). For limited range the shader rescales normalized samples by `65535 / (64 × 4 × 255)` before the existing YUV matrix. Neutral chroma 512 then lands at 128/255. Full-range handling uses a different scale and offset. Only limited BT.2020 was measured. RGB bypasses this correction.
2. [PQ composition](https://github.com/GNOME/mutter/blob/51.2/src/compositor/meta-shaped-texture.c). On PQ views the experiment uses the output white when mapping a PQ source into the blend buffer so the two reference-white factors cancel. It leaves the client's original description and decoded samples intact. The policy affects **every composed PQ surface** on those views, including games. An application doing its own compensation may respond differently. SDR and non-PQ views retain their normal mapping.

This is an experimental policy. Review [the brightness implementation](https://github.com/GNOME/mutter/blob/51.2/src/backends/meta-backlight-ref-white.c), [the transform](https://github.com/GNOME/mutter/blob/51.2/clutter/clutter/clutter-color-transform.c) and [Wayland metadata handling](https://github.com/GNOME/mutter/blob/51.2/src/wayland/meta-wayland-color-management.c) on the target release. The patch does not add missing mastering metadata support or change app tone mapping. If only one symptom reproduces, investigate that hunk separately before deploying anything.

## 1. Reproduce in a disposable session

Use an unmodified Fedora 45 x86_64 GNOME Shell and Mutter 51.2-1.fc45. Check `rpm -q mutter gnome-shell`. Install build or test dependencies only with the machine owner's approval. For this test you need the ordinary player requirements, D-Bus, a working GPU, the GNOME runtime, a C compiler, pkg-config, GLib development files, `gi-compile-repository` and standard Fedora shell utilities. The helper is specific to the Cogl 51 ABI.

```sh
tools/test-render stock
```

This starts a private headless GNOME Shell using a temporary home, runtime directory, bus and in-memory settings. It adjusts a **virtual** stage and samples its framebuffer. Only temporary files in the private session contain client logs. No desktop screenshot or physical brightness change is involved. Successful stock reproduction means the coupled response and direct P010 tint were observed. If the stock test fails, determine whether the behavior is already fixed, a client failed or the signal is inconclusive. Stop before activation.

Append `--rgb-only` to skip direct P010, `--vlc` for a compatible development build, and `--clip` after `./hdr-lab sample`. Use identical flags and per-process GPU selection in both runs. The [full reference run](results.md) used `--vlc --clip` with Mesa RADV selected. RGB-only results cannot validate the YUV conversion.

## 2. Build outside the checkout

Use a normal account, matching distribution build requirements and a fresh working directory. Fedora's source package for the tested release lists the build dependencies. Prepare them in an appropriate build environment, including Meson, Ninja, GNU patch, the compiler, binutils and Mutter's development headers. The helper does not install dependencies, apply Fedora packaging changes or write to system directories. It builds upstream with the two changes and stages one shared library.

```sh
work=$(mktemp -d)
curl -q --proto '=https' --proto-redir '=https' -fLsS \
  https://download.gnome.org/sources/mutter/51/mutter-51.2.tar.xz \
  -o "$work/mutter-51.2.tar.xz"
tools/build-mutter "$work/mutter-51.2.tar.xz" "$work/candidate"
tools/test-render candidate "$work/candidate"
tools/test-session "$work/candidate"
```

The helper verifies the [upstream archive](https://download.gnome.org/sources/mutter/51/) before extraction and refuses to overwrite an existing destination. Use a locally built, reviewed candidate only. These tests load native code with your account's privileges.

The candidate must keep PQ levels stable, preserve neutral grays, reproduce the expected values within one 8-bit readback code, retain a responsive SDR control and return to baseline. `tools/test-session` uses a disposable home and transient user service to test the dynamic linker and startup guard without replacing the real Shell service. A successful test is evidence for this build only. **It is fine to stop here.**

## 3. Optional single login

Proceed only after a full successful stock and candidate comparison, explicit consent and a recovery plan. Confirm access to a text console and save open work. Use the normal user session, default home and XDG layout. Start from the system Shell without competing overrides, preloads or custom library search paths. Never use sudo.

```sh
tools/session status
tools/session once "$work/candidate"
tools/session status
```

This copies a private library and guard to `~/.local/share/linux-hdr-lab/gnome/`. It writes one drop-in for `org.gnome.Shell@user.service`, reloads the user manager and creates a ticket. It never logs you out. The next Shell start consumes the ticket **before** checking the runtime fingerprints, linked dependencies and directory contents. If checks fail, no library path is supplied. A later start has no ticket. There is no permanent enable mode.

Log out and back in when ready. Check `tools/session status` for the active build. Repeat `./hdr-lab compare` on the same output. Check normal windows, fullscreen, SDR content and any other display. Stop on artifacts, instability, regressions or unexpected changes.

## 4. Cancel and recover

```sh
tools/session off
```

This removes the trial ticket, environment file and project drop-in. A loaded library stays mapped until logout. On the next login verify `tools/session status` reports the system build. Once inactive, the private `gnome` directory and temporary build directory can be removed.

If the graphical login fails, try the next login with the consumed ticket. To cancel from a text console, press **Ctrl+Alt+F3**, sign in as the same user and run `tools/session off` from the checkout. If the checkout is inaccessible, inspect the drop-in for the `Managed by linux-hdr-lab` header, then remove only the experiment files shown below.

```sh
rm -f -- "$HOME/.local/share/linux-hdr-lab/gnome/once.json" \
  "$HOME/.config/systemd/user/org.gnome.Shell@user.service.d/79-linux-hdr-lab.conf"
if [ -n "$XDG_RUNTIME_DIR" ]; then rm -f -- "$XDG_RUNTIME_DIR/linux-hdr-lab.env"; fi
systemctl --user daemon-reload
```

## Other builds and alternative experiment

After a distribution, driver or compositor update, rerun the stock tests. Never bypass package checks or reuse an old library on a new ABI. Compare the upstream code and downstream patches, rebase only the relevant part, rebuild from that release's source and repeat the controls in isolation. Keep new compatibility checks tied to a new result.

The [optional mpv-only experiment](../patches/mpv/README.md) explores matching the compositor's preferred white from a direct Wayland client. Use it separately on stock Mutter. It cannot fix P010 conversion inside the compositor.
