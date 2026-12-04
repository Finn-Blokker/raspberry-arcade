"""
DOOM on the arcade: finds the Doom engine and game files, writes its settings
and starts it. The arcade itself does not contain any Doom code or data:

  * the engine is Chocolate Doom (or Crispy Doom), installed from apt by
    main/install.sh (GPL, packaged for Raspberry Pi OS),
  * the game files are the free Freedoom WADs (BSD licence, apt "freedoom"),
    or a doom.wad / doom1.wad / doom2.wad the owner puts in doom/wads/ or in
    ~/.local/share/picade-doom/ (never on GitHub: *.wad is in .gitignore).

The controls: Chocolate Doom can only put ONE action on a joystick button,
and with two buttons Doom needs fire AND use (doors, switches) on the same one.
So the arcade reads the stick and buttons itself (USB stick, GPIO or
keyboard, exactly like in the other games) and types keys into Doom through a
virtual keyboard (/dev/uinput, python3-evdev):

    stick         -> arrow keys     (up/down = walk, left/right = turn)
    Button 2      -> Enter          (Doom: fire + use, and OK in its menus)
    Button 1      -> Esc            (Doom's menu: QUIT GAME goes back)
    hold Button 1 -> back to the arcade straight away (after HOLD_QUIT_S)

Without the virtual keyboard Doom reads the USB stick itself (fire + menu
only: doors can't be opened then); install.sh sets the keyboard up.

Nothing here needs pygame, so it can be tested on its own.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WAD_DIR = os.path.join(HERE, "wads")                       # the owner's own WADs
DATA_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "picade-doom")
SYSTEM_WAD_DIRS = ("/usr/share/games/doom", "/usr/local/share/games/doom",
                   "/usr/share/doom", "/usr/local/share/doom")
PORTS = ("chocolate-doom", "crispy-doom")
PORT_DIRS = ("/usr/games", "/usr/local/games", "/usr/bin", "/usr/local/bin")
HOLD_QUIT_S = 2.0                   # hold Button 1 this long: back to the arcade

# game files, best first: (file name, what the menu calls it)
KNOWN_WADS = (("doom.wad", "DOOM"), ("doom2.wad", "DOOM II"),
              ("doom1.wad", "DOOM SHAREWARE"), ("freedoom1.wad", "FREEDOOM 1"),
              ("freedoom2.wad", "FREEDOOM 2"))

# Doom's settings files store keys as DOS scan codes (see Chocolate Doom's
# m_config.c, scantokey[])
SC_ESC, SC_ENTER, SC_BACKSPACE = 1, 28, 14
SC_UP, SC_DOWN, SC_LEFT, SC_RIGHT = 72, 80, 75, 77
SC_ALT, SC_RSHIFT = 56, 54
SC_COMMA, SC_PERIOD = 51, 52

# arcade action -> virtual key (evdev name) that the bridge types
BRIDGE_KEYS = {"up": "KEY_UP", "down": "KEY_DOWN", "left": "KEY_LEFT",
               "right": "KEY_RIGHT", "button2": "KEY_ENTER", "button1": "KEY_ESC"}


# ----------------------------------------------------------------------------
# Finding things
# ----------------------------------------------------------------------------
def find_port():
    """Path of the Doom engine, or None if it isn't installed."""
    for name in PORTS:
        path = shutil.which(name)
        if path:
            return path
        for d in PORT_DIRS:                 # /usr/games is not always on the PATH
            path = os.path.join(d, name)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


def find_wads(dirs=None):
    """[(title, path)] of the Doom game files found, best first. The owner's
    own files (doom/wads/, ~/.local/share/picade-doom/) come before the
    system's Freedoom."""
    if dirs is None:
        dirs = (WAD_DIR, DATA_DIR) + SYSTEM_WAD_DIRS
    found = {}
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for name in names:
            low = name.lower()
            if low in found:
                continue
            for wad, _title in KNOWN_WADS:
                if low == wad and os.path.isfile(os.path.join(d, name)):
                    found[low] = os.path.join(d, name)
    return [(title, found[wad]) for wad, title in KNOWN_WADS if wad in found]


# ----------------------------------------------------------------------------
# Settings files
# ----------------------------------------------------------------------------
def _write(path, values):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for key, value in values:
            f.write("%-28s %s\n" % (key, value))


def write_configs(cfg_dir, port, arcade_cfg, bridge):
    """Write Doom's two settings files (made fresh every start: Doom saves
    over them when it quits, that's fine). Returns (default.cfg, extra.cfg)."""
    os.makedirs(cfg_dir, exist_ok=True)
    fire = SC_ENTER                     # Button 2 = Enter = fire + use (doors)
    joy = arcade_cfg.get("joy_buttons", {})
    b1 = [int(n) for n in joy.get("button1", [1])] or [1]
    b2 = [int(n) for n in joy.get("button2", [0])] or [0]
    doom = [
        ("mouse_sensitivity", 5), ("sfx_volume", 8), ("music_volume", 8),
        ("show_messages", 1),
        ("key_right", SC_RIGHT), ("key_left", SC_LEFT),
        ("key_up", SC_UP), ("key_down", SC_DOWN),
        ("key_strafeleft", SC_COMMA), ("key_straferight", SC_PERIOD),
        ("key_fire", fire), ("key_use", fire),
        ("key_strafe", SC_ALT), ("key_speed", SC_RSHIFT),
        ("use_mouse", 0),
        # the bridge types keys, so Doom must not read the stick as well
        ("use_joystick", 0 if bridge else 1),
        ("joyb_fire", -1 if bridge else b2[0]),
        ("joyb_strafe", -1), ("joyb_use", -1), ("joyb_speed", -1),
        ("screenblocks", 10), ("detaillevel", 0), ("usegamma", 0),
        ("snd_channels", 8),
    ]
    fullscreen = bool(arcade_cfg.get("fullscreen", True))
    extra = [
        ("fullscreen", 1 if fullscreen else 0),
        # the 4:3 picture fills the width of the tall screen (bars above/below)
        ("aspect_ratio_correct", 1), ("integer_scaling", 0),
        ("window_width", 540), ("window_height", 960),
        ("startup_delay", 500), ("show_endoom", 0), ("grabmouse", 0),
        ("novert", 1), ("vanilla_keyboard_mapping", 1),
        ("joystick_index", -1 if bridge else 0),
        ("joystick_x_axis", 0), ("joystick_x_invert", 0),
        ("joystick_y_axis", 1), ("joystick_y_invert", 0),
        ("joyb_menu_activate", -1 if bridge else b1[0]),
        ("joyb_toggle_automap", -1), ("joyb_strafeleft", -1),
        ("joyb_straferight", -1), ("joyb_prevweapon", -1), ("joyb_nextweapon", -1),
        ("key_menu_activate", SC_ESC), ("key_menu_back", SC_BACKSPACE),
        ("key_menu_forward", SC_ENTER), ("key_menu_confirm", SC_ENTER),
        ("key_menu_abort", SC_ESC),
    ]
    name = os.path.basename(port or "chocolate-doom")
    if name.endswith(".exe"):
        name = name[:-4]
    default_cfg = os.path.join(cfg_dir, "default.cfg")
    extra_cfg = os.path.join(cfg_dir, "%s.cfg" % name)
    _write(default_cfg, doom)
    _write(extra_cfg, extra)
    return default_cfg, extra_cfg


def command(port, wad, default_cfg, extra_cfg, save_dir):
    return [port, "-iwad", wad, "-config", default_cfg, "-extraconfig", extra_cfg,
            "-savedir", save_dir]


# ----------------------------------------------------------------------------
# The virtual keyboard
# ----------------------------------------------------------------------------
class KeyBridge:
    """Types the arcade's stick and buttons into Doom as keys (via /dev/uinput).
    make() returns None (with the reason in .why) when that isn't possible."""
    why = ""

    def __init__(self, ui, codes):
        self.ui = ui
        self.codes = codes              # action -> evdev key code
        self.down = set()               # actions whose key is down now

    @classmethod
    def make(cls):
        if not sys.platform.startswith("linux"):
            cls.why = "no virtual keyboard on this computer"
            return None
        try:
            from evdev import UInput, ecodes
        except ImportError:
            cls.why = "python3-evdev is not installed"
            return None
        codes = {a: getattr(ecodes, k) for a, k in BRIDGE_KEYS.items()}
        try:
            ui = UInput({ecodes.EV_KEY: sorted(set(codes.values()))},
                        name="ict-academie-arcade-keys")
        except Exception as exc:        # usually: no permission for /dev/uinput
            cls.why = "can't use /dev/uinput (%s)" % exc
            return None
        return cls(ui, codes)

    def _key(self, action, value):
        self.ui.write(1, self.codes[action], value)       # 1 = EV_KEY
        self.ui.syn()

    def update(self, presses, held):
        """presses: actions pressed this frame, held: actions held now."""
        for a in presses:
            if a in self.codes and a not in self.down:
                self._key(a, 1)
                self.down.add(a)
        for a in list(self.down):
            if a not in held:
                self._key(a, 0)
                self.down.discard(a)

    def close(self):
        try:
            for a in list(self.down):
                self._key(a, 0)
            self.down.clear()
            self.ui.close()
        except Exception:
            pass


# ----------------------------------------------------------------------------
# Starting it
# ----------------------------------------------------------------------------
class DoomRun:
    """One running Doom. start() returns (DoomRun, None) or (None, why)."""

    def __init__(self, proc, bridge):
        self.proc = proc
        self.bridge = bridge
        self.b1_held = 0.0
        self.stopping = None            # seconds since we asked Doom to stop

    @classmethod
    def start(cls, wad, arcade_cfg):
        port = find_port()
        if not port:
            return None, "not_installed"
        if not wad or not os.path.isfile(wad):
            return None, "no_wad"
        bridge = KeyBridge.make()
        if bridge is None:
            print("Doom: no virtual keyboard (%s) - Doom reads the stick itself, "
                  "doors can't be opened. Run main/install.sh once." % KeyBridge.why)
        cfg_dir = os.path.join(DATA_DIR, "config")
        save_dir = os.path.join(DATA_DIR, "saves")
        try:
            os.makedirs(save_dir, exist_ok=True)
            default_cfg, extra_cfg = write_configs(cfg_dir, port, arcade_cfg, bridge is not None)
            cmd = command(port, wad, default_cfg, extra_cfg, save_dir)
            print("Starting Doom:", " ".join(cmd))
            proc = subprocess.Popen(cmd, cwd=DATA_DIR)
        except OSError as exc:
            if bridge:
                bridge.close()
            print("Doom could not start:", exc)
            return None, "failed"
        return cls(proc, bridge), None

    def running(self):
        return self.proc.poll() is None

    def update(self, dt, presses, held):
        """Called every frame while Doom runs. Returns True once it has quit."""
        if self.bridge:
            self.bridge.update(presses, held)
        if "button1" in held:
            self.b1_held += dt
        else:
            self.b1_held = 0.0
        if self.b1_held >= HOLD_QUIT_S and self.stopping is None:
            self.stop()
        if self.stopping is not None:
            self.stopping += dt
            # Chocolate Doom turns the 1st TERM into "quit?", the 2nd into "yes"
            if self.stopping > 0.3 and self.running():
                self._signal("terminate")
            if self.stopping > 2.0 and self.running():
                self._signal("kill")
        return not self.running()

    def stop(self):
        if self.stopping is None:
            self.stopping = 0.0
            self._signal("terminate")

    def _signal(self, how):
        try:
            getattr(self.proc, how)()
        except OSError:
            pass

    def close(self):
        """Doom has quit (or the arcade is closing): clean up."""
        if self.running():
            self._signal("kill")
            try:
                self.proc.wait(2)
            except subprocess.TimeoutExpired:
                pass
        if self.bridge:
            self.bridge.close()
            self.bridge = None
        return self.proc.returncode
