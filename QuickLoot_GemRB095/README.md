# QuickLoot bar for GemRB 0.9.5

A Dragonspear UI++-style one-click loot strip above the action bar, built for
the 64-bit GemRB 0.9.5 build that embeds Python 3.10.

## Features

- `Loot` toggle beside the message-window expand arrows.
- 12-slot horizontal strip with left/right pagination.
- Full 320px proximity sweep via the included 64-bit native helper.
- Item icons, stack counts, tooltips and unidentified/magical border tints.
- Gold stacks go straight to the party pool.
- Pickup prefers the single selected character; otherwise walks party slots
  1..N until one has inventory room.

## Install

1. Copy `QuickLoot_GemRB095` into your GemRB 0.9.5 game directory.
2. Copy an existing WeiDU exe to `setup-quickloot.exe`.
3. Run it and install component 100.

Manual install: copy the `.py` files and `quickloot_core.pyd` from `quickloot/`
into `GUIScripts/`, overwriting `ActionsWindow.py` and `MessageWindow.py`, then
restart GemRB.

## Rollback

Uninstall the WeiDU component, or restore `ActionsWindow.original.py` /
`MessageWindow.original.py` over the installed files and delete `QuickLoot.py`
and `quickloot_core.pyd`.

## Compatibility

Built against GemRB 0.9.5 and Python 3.10 (x64). The native helper calls
exported GemRB functions through MSVC-mangled names, so no GemRB C++ ABI
match is required. It will NOT work with GemRB 0.9.4/Python 3.12 (use the
`QuickLoot_GemRB094` package instead).
