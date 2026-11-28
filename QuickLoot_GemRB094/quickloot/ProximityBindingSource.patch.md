# QuickLoot proximity binding (optional, for full ~320px sweep)

GemRB 0.9.4/0.9.5 Python bindings do **not** expose container enumeration,
positions, or gold addition. `GUIScripts/QuickLoot.py` therefore works with the
currently open container and party members' feet piles only. With the two
functions below compiled into GemRB, it automatically switches to a full
proximity sweep (`hasattr(GemRB, "GetNearbyLoot")`).

This patch was NOT compiled or tested here (no C++ toolchain available). It is
written against the GemRB v0.9.4 sources in
`gemrb/plugins/GUIScript/GUIScript.cpp` and the `Container`/`TileMap` headers,
and should also apply with minor line-offset changes to 0.9.5.

## 1. Add the functions

Add near the existing container functions (`GemRB_GetContainerItem` /
`GemRB_ChangeContainerItem` area) of `GUIScript.cpp`:

```cpp
PyDoc_STRVAR(GemRB_GetNearbyLoot__doc,
	"===== GetNearbyLoot =====\n"
	"\n"
	"**Prototype:** GemRB.GetNearbyLoot (globalID, radius)\n"
	"\n"
	"**Description:** Returns a list of lootable item slots in unlocked, "
	"untrapped containers within radius of the actor.\n"
	"\n"
	"**Parameters:**\n"
	"  * globalID - the actor\n"
	"  * radius   - distance in game pixels\n"
	"\n"
	"**Return value:** list of dicts with Container, Slot, ItemResRef, "
	"ItemName, Usages0, Flags\n");

static PyObject* GemRB_GetNearbyLoot(PyObject* /*self*/, PyObject* args)
{
	int globalID, radius;
	PARSE_ARGS(args, "ii", &globalID, &radius);
	GET_GAME();
	GET_ACTOR_GLOBAL();

	Map* area = actor->GetCurrentArea();
	if (!area || !area->TMap) {
		Py_RETURN_NONE;
	}

	PyObject* loot = PyList_New(0);
	const size_t count = area->TMap->GetContainerCount();
	for (size_t i = 0; i < count; ++i) {
		Container* c = area->TMap->GetContainer(i);
		if (!c) continue;
		if (c->IsLocked() || (c->Flags & CONT_DISABLED) || c->Trapped) continue;
		if (Distance(actor->Pos, c->Pos) > radius) continue;

		const unsigned int slots = c->inventory.GetSlotCount();
		for (unsigned int j = 0; j < slots; ++j) {
			const CREItem* item = c->inventory.GetSlotItem(j);
			if (!item) continue;
			PyObject* entry = Py_BuildValue("{s:i,s:i,s:s,s:i,s:i,s:i}",
				"Container", (int)i,
				"Slot", (int)j,
				"ItemResRef", item->ItemResRef.c_str(),
				"ItemName", (int)item->ItemName,
				"Usages0", (int)item->Usages0,
				"Flags", (int)item->Flags);
			PyList_Append(loot, entry);
			Py_DECREF(entry);
		}
	}
	return loot;
}

PyDoc_STRVAR(GemRB_TakeFromAreaContainer__doc,
	"===== TakeFromAreaContainer =====\n"
	"\n"
	"**Prototype:** GemRB.TakeFromAreaContainer (globalID, containerIdx, slot)\n"
	"\n"
	"**Description:** Moves one item from an area container into the actor's "
	"inventory. Gold stacks are added to party gold.\n");

static PyObject* GemRB_TakeFromAreaContainer(PyObject* /*self*/, PyObject* args)
{
	int globalID, containerIdx, slot;
	PARSE_ARGS(args, "iii", &globalID, &containerIdx, &slot);
	GET_GAME();
	GET_ACTOR_GLOBAL();

	Map* area = actor->GetCurrentArea();
	if (!area || !area->TMap) {
		Py_RETURN_NONE;
	}
	Container* c = area->TMap->GetContainer(containerIdx);
	if (!c || c->IsLocked() || (c->Flags & CONT_DISABLED) || c->Trapped) {
		Py_RETURN_NONE;
	}
	if (slot < 0 || (unsigned int)slot >= c->inventory.GetSlotCount()) {
		Py_RETURN_NONE;
	}

	CREItem* item = c->RemoveItem((unsigned int)slot, 0);
	if (!item) {
		Py_RETURN_NONE;
	}

	ResRef Sound;
	OverrideSound(item->ItemResRef, Sound, IS_DROP);
	const int gold = core->CanMoveItem(item);
	if (gold != -1) { // gold: CanMoveItem returns the amount
		game->PartyGold += gold;
		delete item;
	} else {
		const int res = actor->inventory.AddSlotItem(item, SLOT_ONLYINVENTORY);
		if (res != ASI_SUCCESS) {
			c->AddItem(item); // inventory full; put it back
		}
	}
	if (Sound && Sound[0]) {
		core->GetAudioDrv()->Play(Sound, SFXChannel::GUI);
	}
	Py_RETURN_NONE;
}
```

Notes:
- `CREItem::ItemName`, `Usages0`, `Flags` and `ItemResRef` are public fields
  (see `gemrb/core/Inventory.h`). If `ItemName` is not directly accessible in
  your branch, call `gamedata->GetSpell`/`GetItem` or expose only `ItemResRef`
  and let Python call `GemRB.GetItem()` for the display name.
- `CONT_DISABLED` is defined in `Scriptable/Container.h`, already included by
  `GUIScript.cpp`.
- `Distance()`, `OverrideSound()`, `IS_DROP`, `SLOT_ONLYINVENTORY` and
  `ASI_SUCCESS` are all already used in `GUIScript.cpp`.

## 2. Register the methods

In the `GemRB` method table (near `METHOD(ChangeContainerItem, ...)`):

```cpp
	METHOD(GetNearbyLoot, METH_VARARGS),
	METHOD(TakeFromAreaContainer, METH_VARARGS),
```

## 3. Python behavior

`GUIScripts/QuickLoot.py` checks `hasattr(GemRB, "GetNearbyLoot")` and uses
`GetNearbyLoot(pc, 320)` / `TakeFromAreaContainer(...)` when available;
otherwise it falls back to the open container + party feet piles. No Python
changes are needed after building the helper.
