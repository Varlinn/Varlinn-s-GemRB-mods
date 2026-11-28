# All-at-once Spell Menu for GemRB 0.9.5 (BG2 / BGT)

A GemRB GUI-script mod inspired by Bubb's Spell Menu. Pressing the normal
**Cast Spell** button on the action bar opens a single overlay containing every
memorized spell, grouped by level and spellbook.

## Features

- Spell grid grouped by level: arcane (left) and divine/innate (right).
- Filters: **All / Mage / Priest / Innate**.
- Live search box; typing filters the grid, Enter casts the first match.
- Remaining cast count drawn on each spell icon.
- Left-click casts (normal targeting flow), right-click opens the standard
  spell description window.
- Escape, Close, or clicking outside the panel closes the overlay.
- Modded/custom `.spl` spells appear automatically.

## Files

- `customspellmenu/CustomSpellMenu.py` — the overlay module (0.9.5 variant: uses
  `ActionsWindow.SetActionLevel()` for restore).
- `customspellmenu/ActionsWindow.py` — patched 0.9.5 action-bar script (adds the
  hook in `ActionCastPressed()`, preserving its `SettingButtons` handling).
- `customspellmenu/ActionsWindow.original.py` — pristine 0.9.5 file for rollback.

## Install (WeiDU)

1. Copy this whole `CustomSpellMenu_GemRB095` folder into your game directory.
2. Copy an existing WeiDU binary in the game directory (for example
   `setup-gui.exe`) to `setup-customspellmenu.exe`.
3. Run `setup-customspellmenu.exe` and install component 100.

WeiDU backs up any files it replaces under `customspellmenu/backup/`.

## Manual install

Copy `CustomSpellMenu.py` and the patched `ActionsWindow.py` into your
`GUIScripts/` folder, overwriting the existing `ActionsWindow.py`. Restart GemRB.
If your setup puts custom scripts in `python/` instead, copy the two `.py` files
there instead.

## Uninstall / rollback

Run the WeiDU component's uninstall, or copy `ActionsWindow.original.py` back
over `GUIScripts/ActionsWindow.py` and delete `GUIScripts/CustomSpellMenu.py`.

## Notes

- This package targets GemRB **0.9.5**. Use the `CustomSpellMenu_GemRB094`
  package for 0.9.4; the two `ActionsWindow.py` files are NOT interchangeable.
- The overlay is non-modal and does not pause the game.
- It is intended for single-character spellcasting (like the original action
  bar). With multiple characters selected it uses the first selected actor.
