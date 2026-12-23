# PiKeys · On-screen keyboard for Raspberry Pi OS

[Русская инструкция](README.ru.md) · [Installation](#installation) · [Controls](#controls)

PiKeys is a floating virtual keyboard for **Wayland and Labwc**. Use a mouse to type into a terminal or browser, move the keyboard away from the text cursor, and resize it without changing your desktop layout.

![PiKeys showing the Tools panel and English layout](pikeys.png)

**Tested on Raspberry Pi 5 with 64-bit Raspberry Pi OS (Debian 13 Trixie) and Labwc.** The keys support English and Russian. The interface defaults to English. Click the gear, then **Language: English** to switch to Russian. This setting is saved independently of the typing layout. Other Wayland compositors need the virtual keyboard and GTK layer shell protocols. X11 is unsupported.

## Installation

Run these commands in a terminal on the Pi desktop. A standard user can build and run PiKeys. Only the package installation needs sudo.

```bash
sudo apt update
sudo apt install git curl gcc libc6-dev libwayland-dev libwayland-bin libxkbcommon-dev python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1
git clone https://github.com/Darksteel73/PiKeys.git
cd PiKeys
sh build.sh
python3 keys.py
```

The build downloads two [Wayland protocol definitions](https://github.com/swaywm/wlroots/tree/master/protocol), verifies their SHA-256 checksums, and compiles a small local input library. Run `python3 keys.py` from the same directory next time. No system keyboard configuration is changed.

## Controls

Click a text field first, then use the on-screen keys. PiKeys sends input to the currently focused application.

| Control | Action |
| --- | --- |
| Top handle / lower right corner | Drag to move / resize. Double-click the handle to restore 900 × 300. |
| RU · EN | Choose a layout. Enable **Dual labels** in settings to see both alphabets. |
| Tools | Clipboard shortcuts, undo, redo, select all and LXTerminal launcher. |
| Fn · #+= · 123 | Function and navigation keys, symbols and a separate number pad. |
| Gear | Interface language, opacity, repeat speed and delay, position lock and edge docking. |
| Minus / cross | Collapse to a movable button / hide. Run PiKeys again to show it. |

**Terminal tip.** Enable **Tools → Terminal mode** to send Ctrl+Shift+C and Ctrl+Shift+V with the copy and paste buttons. Switch it off for ordinary text fields. The launcher requires LXTerminal.

Tap a modifier once for the next key, twice to lock it, or drag from Ctrl to a letter. **Сброс клавиш** clears modifiers. Hold a letter, arrow or Backspace to repeat. With the wlr foreign toplevel protocol, PiKeys cancels pending input when it detects a switch to another window. It cannot detect changes between fields in the same window.

## Checks and troubleshooting

- Run `python3 test_layout.py` to check layout geometry. The interactive checks `test_ui.py`, `test_shortcuts.py` and `test_features.py` open temporary windows. Leave focus on them until each check finishes.
- If the build reports a checksum mismatch, check the upstream change before continuing. For a fresh download remove only the affected XML file in `deps/`.
- If the keyboard appears but cannot type, check the desktop session and compositor support for `zwp_virtual_keyboard_manager_v1`.
- Window geometry and options live in `position.json` and `preferences.json` inside the checkout. Both are ignored by Git.
