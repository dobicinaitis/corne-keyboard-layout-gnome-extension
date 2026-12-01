import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const KEYBINDING = 'toggle-overlay';
const FADE_MS = 140;

// Colours baked into the layer SVGs for layer keys (see tools/build_layers.py).
const SVG_ACCENT_RIM = '#5f8fc7';
const SVG_ACCENT_FACE = '#9ec5f2';

// GNOME's accent palette (libadwaita).
const ACCENTS = {
    blue: '#3584e4',
    teal: '#2190a4',
    green: '#3a944a',
    yellow: '#c88800',
    orange: '#ed5b00',
    red: '#e62d42',
    pink: '#d56199',
    purple: '#9141ac',
    slate: '#6f8396',
    brown: '#986a44',
};

const hexToRgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
const rgbToHex = rgb => '#' + rgb.map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
const mixWithWhite = (hex, amount) =>
    rgbToHex(hexToRgb(hex).map(v => v + (255 - v) * amount));

export default class KeyboardLayoutExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._index = this._loadIndex();
        this._focused = -1; // -1 = show all layers

        Main.wm.addKeybinding(
            KEYBINDING,
            this._settings,
            Meta.KeyBindingFlags.NONE,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW,
            () => this._toggle());
    }

    disable() {
        Main.wm.removeKeybinding(KEYBINDING);
        this._close(true);
        this._settings = null;
        this._index = null;
    }

    _loadIndex() {
        const file = Gio.File.new_for_path(`${this.path}/layers/index.json`);
        const [, bytes] = file.load_contents(null);
        return JSON.parse(new TextDecoder().decode(bytes));
    }

    _toggle() {
        if (this._overlay)
            this._close();
        else
            this._open();
    }

    // The rectangle the overlay covers. With "span-monitors" on and a monitor
    // touching the current one side by side (e.g. an ultrawide split into two
    // screens), this is their union, so the keyboard is centred on the seam.
    _targetRect() {
        const lm = Main.layoutManager;
        const cur = lm.currentMonitor;
        if (!this._settings.get_boolean('span-monitors'))
            return cur;

        const touching = lm.monitors.filter(m =>
            m !== cur &&
            (m.x === cur.x + cur.width || m.x + m.width === cur.x) &&
            m.y < cur.y + cur.height && cur.y < m.y + m.height);
        if (touching.length === 0)
            return cur;

        // Prefer the right-hand neighbour if there are several.
        const other = touching.find(m => m.x > cur.x) ?? touching[0];
        const x = Math.min(cur.x, other.x);
        const y = Math.min(cur.y, other.y);
        return {
            x, y,
            width: Math.max(cur.x + cur.width, other.x + other.width) - x,
            height: Math.max(cur.y + cur.height, other.y + other.height) - y,
        };
    }

    _open() {
        const monitor = this._targetRect();
        this._monitor = monitor;

        this._overlay = new St.Widget({
            style_class: 'kbl-overlay',
            reactive: true,
            can_focus: true,
            x: monitor.x,
            y: monitor.y,
            width: monitor.width,
            height: monitor.height,
            layout_manager: new Clutter.BinLayout(),
            opacity: 0,
        });
        this._card = new St.BoxLayout({
            vertical: true,
            style_class: 'kbl-card',
            x_align: Clutter.ActorAlign.CENTER,
            y_align: Clutter.ActorAlign.CENTER,
            x_expand: true,
            y_expand: true,
        });
        this._overlay.add_child(this._card);

        this._overlay.connect('key-press-event', (_a, event) => this._onKey(event));
        this._overlay.connect('button-press-event', () => {
            this._close();
            return Clutter.EVENT_STOP;
        });

        Main.uiGroup.add_child(this._overlay);
        this._grab = Main.pushModal(this._overlay, {actionMode: Shell.ActionMode.POPUP});
        if (!this._grab) {
            this._close(true);
            return;
        }
        this._overlay.grab_key_focus();

        this._render();
        this._overlay.ease({
            opacity: 255,
            duration: FADE_MS,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
        });
    }

    _close(immediate = false) {
        const overlay = this._overlay;
        if (!overlay)
            return;
        this._overlay = null;
        this._card = null;

        if (this._grab) {
            Main.popModal(this._grab);
            this._grab = null;
        }

        if (immediate) {
            overlay.destroy();
            return;
        }
        overlay.reactive = false;
        overlay.ease({
            opacity: 0,
            duration: FADE_MS,
            mode: Clutter.AnimationMode.EASE_IN_QUAD,
            onComplete: () => overlay.destroy(),
        });
    }

    _onKey(event) {
        const count = this._index.layers.length;
        switch (event.get_key_symbol()) {
        case Clutter.KEY_Escape:
        case Clutter.KEY_q:
        case Clutter.KEY_Q:
            this._close();
            break;
        case Clutter.KEY_a:
        case Clutter.KEY_A:
        case Clutter.KEY_0:
            this._focus(-1);
            break;
        case Clutter.KEY_Right:
            this._focus(((this._focused + 2) % (count + 1)) - 1);
            break;
        case Clutter.KEY_Left:
            this._focus(((this._focused + count + 1) % (count + 1)) - 1);
            break;
        default: {
            const sym = event.get_key_symbol();
            if (sym >= Clutter.KEY_1 && sym < Clutter.KEY_1 + count) {
                const i = sym - Clutter.KEY_1;
                this._focus(this._focused === i ? -1 : i);
            }
            return Clutter.EVENT_PROPAGATE;
        }
        }
        return Clutter.EVENT_STOP;
    }

    _focus(i) {
        this._focused = i;
        this._render();
    }

    _render() {
        if (!this._card)
            return;
        this._card.destroy_all_children();

        const {layers, aspect} = this._index;
        const {width: mw, height: mh} = this._monitor;
        const titleH = 34;
        const hintH = 30;
        const shown = this._focused < 0
            ? layers.map((l, i) => i)
            : [this._focused];

        const availH = mh * 0.92 - hintH - shown.length * titleH;
        const imgH = Math.max(80, Math.min(availH / shown.length, (mw * 0.92) / aspect));
        const imgW = Math.round(imgH * aspect);

        for (const i of shown) {
            const layer = layers[i];
            const title = new St.Label({
                text: `${i + 1} · ${layer.name}`,
                style_class: 'kbl-layer-title',
                x_align: Clutter.ActorAlign.CENTER,
            });
            this._card.add_child(title);
            this._card.add_child(this._makeImage(layer.file, imgW, Math.round(imgH)));
        }

        this._card.add_child(new St.Label({
            text: this._focused < 0
                ? '1-3 focus a layer  ·  ←/→ cycle  ·  Esc close'
                : 'A all layers  ·  ←/→ cycle  ·  Esc close',
            style_class: 'kbl-hint',
            x_align: Clutter.ActorAlign.CENTER,
        }));
    }

    // Name of the current GNOME accent colour ('blue' if unavailable).
    _accentName() {
        try {
            const source = Gio.SettingsSchemaSource.get_default();
            const schema = source.lookup('org.gnome.desktop.interface', true);
            if (schema?.has_key('accent-color')) {
                const name = new Gio.Settings({settings_schema: schema}).get_string('accent-color');
                if (name in ACCENTS)
                    return name;
            }
        } catch (e) {
            console.error(`keyboard-layout: reading accent colour failed: ${e}`);
        }
        return 'blue';
    }

    // Layer SVG recoloured with the accent, cached on disk (re-made when the
    // accent or the source SVG changes). Falls back to the original file.
    _themedFile(file) {
        const sourcePath = `${this.path}/layers/${file}`;
        try {
            const accent = this._accentName();
            const source = Gio.File.new_for_path(sourcePath);
            const mtime = source.query_info('time::modified', Gio.FileQueryInfoFlags.NONE, null)
                .get_attribute_uint64('time::modified');
            const dir = GLib.build_filenamev([GLib.get_user_cache_dir(), 'keyboard-layout']);
            GLib.mkdir_with_parents(dir, 0o755);

            const name = `${accent}-${mtime}-${file}`;
            const target = Gio.File.new_for_path(GLib.build_filenamev([dir, name]));
            if (!target.query_exists(null)) {
                const [, bytes] = source.load_contents(null);
                const rim = ACCENTS[accent];
                const text = new TextDecoder().decode(bytes)
                    .replaceAll(SVG_ACCENT_RIM, rim)
                    .replaceAll(SVG_ACCENT_FACE, mixWithWhite(rim, 0.55));
                target.replace_contents(new TextEncoder().encode(text), null, false,
                    Gio.FileCreateFlags.REPLACE_DESTINATION, null);

                // Drop stale versions of this layer.
                const children = Gio.File.new_for_path(dir).enumerate_children(
                    'standard::name', Gio.FileQueryInfoFlags.NONE, null);
                for (const info of children) {
                    const n = info.get_name();
                    if (n !== name && n.endsWith(`-${file}`))
                        Gio.File.new_for_path(GLib.build_filenamev([dir, n])).delete(null);
                }
            }
            return target;
        } catch (e) {
            console.error(`keyboard-layout: theming ${file} failed: ${e}`);
            return Gio.File.new_for_path(sourcePath);
        }
    }

    _makeImage(file, w, h) {
        // St rasterises SVG backgrounds itself; "contain" keeps the aspect ratio.
        const uri = this._themedFile(file).get_uri();
        return new St.Widget({
            width: w,
            height: h,
            x_align: Clutter.ActorAlign.CENTER,
            style: `background-image: url("${uri}"); background-size: contain; ` +
                   'background-repeat: no-repeat; background-position: center;',
        });
    }
}
