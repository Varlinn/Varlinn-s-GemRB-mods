# GemRB - Infinity Engine Emulator
#
# QuickLoot.py - a Dragonspear UI++-style one-click loot strip above the
# action bar.
#
# API limitations (GemRB 0.9.5):
#   * There is no GemRB.GetContainerCount(), no container-position/flags
#     getter and no actor-position getter in the Python bindings.  A true
#     "all containers within 320px" scan needs a C++ helper, which this
#     Python-only mod does not ship.
#   * What IS available: the currently open container (GetContainer(0) /
#     GetContainerItem(0, i)) and the ground pile at each PC's feet
#     (GetContainerItem(pc, i)).  Those are what this strip aggregates.
#   * There is no GameAddGold(); ChangeContainerItem() already routes gold
#     item stacks into the party pool, so we simply use that for gold too.

import GemRB
from GUIDefines import *

# Optional native helper (quickloot_core.pyd).  When present it replaces the
# Python-only fallback with a real proximity sweep.
try:
	import quickloot_core as _quickloot_core
	GemRB.GetNearbyLoot = _quickloot_core.GetNearbyLoot
	GemRB.TakeFromAreaContainer = _quickloot_core.TakeFromAreaContainer
except Exception as e:
	_quickloot_core = None

IE_GUI_INVALID = 255

WINDOW_ID = 60001
ID_PAGE_LEFT = 1
ID_PAGE_RIGHT = 2
ID_SLOT_BASE = 10
TOGGLE_ID = 2000

SLOT_SIZE = 42
SLOT_PITCH = 44
PAGE_SIZE = 12
POUND = 8
MAX_CONTAINER_SLOTS = 60
LOOT_RADIUS = 320

BarWindow = None
ToggleButton = None
ToggleWindow = None
AnchorView = None
PageOffset = 0
Loot = []
LastSignature = None
TopView = None

BAR_COLOR = {'r': 26, 'g': 22, 'b': 18, 'a': 245}
SLOT_COLOR = {'r': 48, 'g': 38, 'b': 28, 'a': 255}
UNIDENTIFIED_BORDER = {'r': 80, 'g': 140, 'b': 255, 'a': 255}
MAGICAL_BORDER = {'r': 255, 'g': 90, 'b': 70, 'a': 255}


def _log(message):
	try:
		GemRB.Log(LOG_WARNING, "QuickLoot", str(message))
	except Exception:
		print("QuickLoot:", message)


def _add_view(ctype, cid, frame, construct_args=None):
	global TopView
	if construct_args is None:
		view = GemRB.CreateView(cid, ctype, frame)
	else:
		view = GemRB.CreateView(cid, ctype, frame, construct_args)
	created = BarWindow.AddSubview(view, TopView, cid)
	GemRB.RemoveScriptingRef(view)
	TopView = created
	return created


def _create_button(cid, x, y, w, h):
	return _add_view(IE_GUI_BUTTON, cid, {'x': x, 'y': y, 'w': w, 'h': h})


def _create_label(cid, x, y, w, h, font, text, align):
	return _add_view(IE_GUI_LABEL, cid, {'x': x, 'y': y, 'w': w, 'h': h},
		(font, text, align))


def _is_gold(item):
	return item['ItemResRef'].upper().startswith("GOLD")


def GatherLoot():
	"""Nearby loot; uses the optional C++ helper when it is available."""
	entries = []

	# Full radius sweep, if the optional proximity binding was built.
	if hasattr(GemRB, "GetNearbyLoot"):
		try:
			pc = GemRB.GameGetFirstSelectedActor()
			found = GemRB.GetNearbyLoot(pc, LOOT_RADIUS)
		except Exception as e:
			_log("GetNearbyLoot failed: %s" % e)
			found = None
		if found is not None:
			for entry in found:
				resref = entry['ItemResRef']
				try:
					name = GemRB.GetItem(resref)['ItemName']
				except Exception:
					name = 0
				entries.append({
					'owner': 'area',
					'container': entry['Container'],
					'slot': entry['Slot'],
					'item': {
						'ItemResRef': resref,
						'ItemName': name,
						'Usages0': entry['Usages0'],
						'Flags': entry['Flags'],
					},
				})
			return _sort_entries(entries)

	# Fallback: the container currently open (only exists while its window is open).
	try:
		container = GemRB.GetContainer(0)
		for i in range(container['ItemCount']):
			item = GemRB.GetContainerItem(0, i)
			if item:
				entries.append({'owner': 0, 'slot': i, 'item': item})
	except Exception:
		pass

	# Ground piles at the feet of every party member.  Party IDs are 1..10
	# in BG2; nonexistent ones simply raise and are skipped.
	for pc in range(1, 11):
		try:
			GemRB.GetPlayerName(pc, 0)
		except Exception:
			continue
		for i in range(MAX_CONTAINER_SLOTS):
			try:
				item = GemRB.GetContainerItem(pc, i)
			except Exception:
				break
			if item is None:
				break
			entries.append({'owner': pc, 'slot': i, 'item': item})

	return _sort_entries(entries)


def _sort_entries(entries):
	# Gold first, then alphabetically by displayed name.
	entries.sort(key=lambda e: (not _is_gold(e['item']),
		GemRB.GetString(e['item']['ItemName']).lower()))
	return entries


def _signature(entries):
	return tuple((e['owner'], e.get('container', -1), e['slot'],
		e['item']['ItemResRef'], e['item'].get('Usages0', 0)) for e in entries)


def _style_flat_button(btn, label):
	btn.SetSprites("", 0, 0, 0, 0, 0)
	btn.SetBackground(SLOT_COLOR)
	btn.SetColor({'r': 255, 'g': 211, 'b': 128, 'a': 255})
	btn.SetFont("NORMAL")
	btn.SetText(label)
	btn.SetState(IE_GUI_BUTTON_UNPRESSED)


def _take(entry):
	owner = entry['owner']
	slot = entry['slot']
	try:
		if owner == 'area':
			# With a single character selected, prefer them; otherwise the
			# native helper starts at party slot 1 and walks down.
			selected = GemRB.GetSelectedActors()
			preferred = selected[0] if selected and len(selected) == 1 else 0
			GemRB.TakeFromAreaContainer(entry['container'], slot, preferred)
		else:
			GemRB.ChangeContainerItem(owner, slot, 1)
	except Exception as e:
		_log("take failed: %s" % e)
	# Defer: deleting the clicked button from its own callback hangs the GUI.
	GemRB.SetTimedEvent(lambda: Refresh(True), 1)


def _clear_slots():
	global TopView
	for view in getattr(_clear_slots, "views", []):
		try:
			GemRB.RemoveView(view, True)
		except Exception as e:
			_log("could not remove slot: %s" % e)
	_clear_slots.views = []
	TopView = AnchorView


def _add_slot(entry, x, y):
	btn = _create_button(_new_id(), x, y, SLOT_SIZE, SLOT_SIZE)
	item = entry['item']
	try:
		data = GemRB.GetItem(item['ItemResRef'])
	except Exception:
		data = None
	btn.SetSprites("", 0, 0, 0, 0, 0)
	btn.SetBackground(SLOT_COLOR)
	btn.SetFlags(IE_GUI_BUTTON_PICTURE, OP_OR)
	btn.SetItemIcon(item['ItemResRef'], 0)
	btn.SetFont("NUMBER")
	count = item.get('Usages0', 0) or 0
	btn.SetText(str(count) if count > 1 else "")
	btn.SetTooltip(GemRB.GetString(item['ItemName']))
	if data:
		if not (item.get('Flags', 0) & IE_INV_ITEM_IDENTIFIED):
			btn.SetBorder(0, UNIDENTIFIED_BORDER, 1, 0)
		elif data.get('Flags', 0) & IE_ITEM_MAGICAL:
			btn.SetBorder(0, MAGICAL_BORDER, 1, 0)
	btn.SetState(IE_GUI_BUTTON_UNPRESSED)
	btn.OnPress(lambda b, e=entry: _take(e))
	_clear_slots.views.append(btn)


def _new_id():
	_next = getattr(_new_id, "value", 100)
	_next += 1
	_new_id.value = _next
	return _next


def Refresh(force=False):
	global Loot, PageOffset, LastSignature
	if not BarWindow:
		return
	entries = GatherLoot()
	signature = _signature(entries)
	if not force and signature == LastSignature:
		return
	LastSignature = signature
	Loot = entries

	max_page = max(0, (len(Loot) - 1) // PAGE_SIZE)
	if PageOffset > max_page:
		PageOffset = max_page

	_clear_slots()
	frame = BarWindow.GetFrame()
	y = 6
	x0 = 40
	for i in range(PAGE_SIZE):
		idx = PageOffset * PAGE_SIZE + i
		if idx >= len(Loot):
			break
		_add_slot(Loot[idx], x0 + i * SLOT_PITCH, y)

	# page arrows are persistent; just update their enabled state indirectly
	# by leaving them always clickable (clamped above).

	if not Loot:
		hint = ("Nothing at party feet or in the open container." 
			if not hasattr(GemRB, "GetNearbyLoot")
			else "Nothing to loot nearby.")
		msg = _create_label(_new_id(), 90, 6, frame['w'] - 180, SLOT_SIZE,
			"NORMAL", hint, IE_FONT_ALIGN_CENTER | IE_FONT_ALIGN_MIDDLE)
		_clear_slots.views.append(msg)


def ToggleQuickLoot():
	if BarWindow:
		CloseQuickLoot()
	else:
		OpenQuickLoot()


def OpenQuickLoot():
	global BarWindow, TopView, AnchorView, PageOffset, LastSignature
	if BarWindow:
		return
	actwin = GemRB.GetView("ACTWIN")
	if not actwin:
		_log("no action bar window; cannot place quickloot")
		return
	msgwin = GemRB.GetView("MSGWIN")
	f = (msgwin or actwin).GetFrame()
	bar_h = SLOT_SIZE + 12
	BarWindow = GemRB.CreateView(WINDOW_ID, IE_GUI_INVALID,
		{'x': f['x'], 'y': f['y'] - bar_h, 'w': f['w'], 'h': bar_h})
	# OP_OR: don't clobber DestroyOnClose set by the Window constructor.
	BarWindow.SetFlags(WF_BORDERLESS | WF_ALPHA_CHANNEL | WF_DESTROY_ON_CLOSE, OP_OR)
	BarWindow.SetBackground(BAR_COLOR)
	TopView = None
	AnchorView = None

	left = _create_button(ID_PAGE_LEFT, 4, 6, 32, SLOT_SIZE)
	_style_flat_button(left, "<")
	left.OnPress(lambda b: _page(-1))

	right = _create_button(ID_PAGE_RIGHT, f['w'] - 36, 6, 32, SLOT_SIZE)
	_style_flat_button(right, ">")
	right.OnPress(lambda b: _page(1))

	AnchorView = TopView
	PageOffset = 0
	LastSignature = None
	Refresh(True)

	# Window.Focus() only calls OrderFront() when it thinks the window is not
	# focused.  HUD windows use IgnoreEvents, so GetFocusWindow() may already
	# report this new window as focused while it is still at the back of the
	# stack.  Focusing the action bar first forces the next Focus() to reorder.
	actwin.Focus()
	BarWindow.Focus()


def _page(delta):
	global PageOffset
	max_page = max(0, (len(Loot) - 1) // PAGE_SIZE)
	PageOffset = max(0, min(max_page, PageOffset + delta))
	Refresh(True)


def CloseQuickLoot():
	global BarWindow, TopView, AnchorView
	window = BarWindow
	BarWindow = None
	TopView = None
	AnchorView = None
	_clear_slots.views = []
	LastSignature = None
	if window:
		try:
			window.Close()
		except Exception as e:
			_log("could not close bar: %s" % e)


def InstallToggleButton(message_window):
	global ToggleButton, ToggleWindow
	if ToggleButton and ToggleWindow == message_window:
		return
	ToggleButton = None
	ToggleWindow = message_window
	try:
		expand = message_window.GetControl(0)
		frame = expand.GetFrame()
		x = frame['x'] - 34
		y = frame['y']
	except Exception:
		x, y = 4, 4
	toggle = GemRB.CreateView(TOGGLE_ID, IE_GUI_BUTTON,
		{'x': x, 'y': y, 'w': 32, 'h': 28})
	created = message_window.AddSubview(toggle, message_window.GetControl(0), TOGGLE_ID)
	GemRB.RemoveScriptingRef(toggle)
	_style_flat_button(created, "Loot")
	created.OnPress(lambda b: ToggleQuickLoot())
	ToggleButton = created
