// SPDX-License-Identifier: GPL-3.0-only
// Load exclusively through the isolated headless Shell in tools/test-render.
import Clutter from 'gi://Clutter';
import Readback from 'gi://Readback?version=1';
import GLib from 'gi://GLib';
import Cogl from 'gi://Cogl';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as Scripting from 'resource:///org/gnome/shell/ui/scripting.js';

const lab = GLib.getenv('HDR_TMP');

export function init() {
    if (!lab || GLib.getenv('HOME') !== lab + '/home' ||
        GLib.getenv('XDG_RUNTIME_DIR') !== lab + '/run' ||
        GLib.getenv('MUTTER_DEBUG_FORCE_HDR') !== '1' ||
        GLib.getenv('GSETTINGS_BACKEND') !== 'memory')
        throw new Error('An isolated test session is required');
    Main.sessionMode.hasOverview = false;
}

async function sample(white) {
    const [view] = global.stage.peek_stage_views();
    const p = new Clutter.Primaries({
        r_x: 0.708, r_y: 0.292, g_x: 0.17, g_y: 0.797,
        b_x: 0.131, b_y: 0.046, w_x: 0.3127, w_y: 0.3290,
    });
    const output = Clutter.ColorStateParams.new_full(
        global.stage.get_context(), Clutter.Colorspace.BT2020,
        Clutter.TransferFunction.PQ, p, -1, 0.005, 10000, white, 10000);
    view.color_state = output.get_blending(false);
    view.output_color_state = output;
    global.stage.queue_redraw();
    await Scripting.sleep(220);
    const fb = view.get_onscreen();
    if (fb.get_width() !== 1920 || fb.get_height() !== 1080)
        throw new Error('Unexpected framebuffer size');
    const pixels = Readback.get(fb, Cogl.PixelFormat.RGBA_8888).toArray();
    GLib.file_set_contents(lab + '/pixels', pixels);
}

export async function run() {
    Main.overview.hide();
    await Scripting.sleep(350);
    GLib.file_set_contents(lab + '/ready', GLib.getenv('WAYLAND_DISPLAY'));
    for (let i = 0; i < 3000; i++) {
        await Scripting.sleep(50);
        if (!GLib.file_test(lab + '/request', GLib.FileTest.EXISTS))
            continue;
        const key = new TextDecoder().decode(GLib.file_get_contents(lab + '/request')[1]).trim();
        GLib.unlink(lab + '/request');
        if (key === 'exit')
            break;
        if (!['203', '100', '83'].includes(key))
            throw new Error('Unexpected reference white');
        await sample(Number(key));
    }
}
