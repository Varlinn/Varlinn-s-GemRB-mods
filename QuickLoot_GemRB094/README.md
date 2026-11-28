# QuickLoot bar for GemRB 0.9.4

A Dragonspear UI++-style one-click loot strip above the action bar, built for
the 32-bit GemRB 0.9.4 build that embeds Python 3.12.

## Features

- Toggle button (`Loot`) beside the message-window expand arrows.
- 12-slot horizontal strip with left/right pagination.
- Full 320px proximity sweep of unlocked, untrapped area containers and ground
  piles, via the included native helper `quickloot_core.pyd`.
- Item icons, stack counts, tooltips and unidentified/magical border tints.
- Gold stacks go straight to the party pool.
- Pickup prefers the single selected character; otherwise it walks party slots
  1..N until one has inventory room.

## Files

- `quickloot/QuickLoot.py` - the GUI script.
- `quickloot/quickloot_core.pyd` - compiled native helper (32-bit, Python 3.12).
- `quickloot/ActionsWindow.py` / `MessageWindow.py` - patched 0.9.4 scripts.
- `quickloot/*.original.py` - pristine files for rollback.
- `quickloot/ProximityBindingSource.patch.md` - C++ source for the helper.

## Install (WeiDU)

1. Copy `QuickLoot_GemRB094` into your game directory.
2. Copy an existing WeiDU exe (e.g. `setup-gui.exe`) to `setup-quickloot.exe`.
3. Run `setup-quickloot.exe` and install component 100.

## Manual install

Copy the four `.py` files and `quickloot_core.pyd` from `quickloot/` into
`GUIScripts/`, overwriting `ActionsWindow.py` and `MessageWindow.py`.
Restart GemRB.

## Uninstall / rollback

Uninstall the WeiDU component, or copy the `*.original.py` files back over
`GUIScripts/ActionsWindow.py` and `GUIScripts/MessageWindow.py`, then delete
`GUIScripts/QuickLoot.py` and `GUIScripts/quickloot_core.pyd`.

## Compatibility

- Built against GemRB 0.9.4 headers and the installed 32-bit
  `libgemrb_core.dll` / `libpython3.12.dll`. It will NOT work with GemRB 0.9.5
  (different Python version/ABI).
- If the native helper cannot load, QuickLoot falls back to the open container
  plus party-members' feet piles.
- The included patched `ActionsWindow.py` does not contain the Spell Menu hook;
  if you use both mods, install Spell Menu first and then re-apply the
  QuickLoot hook manually.
