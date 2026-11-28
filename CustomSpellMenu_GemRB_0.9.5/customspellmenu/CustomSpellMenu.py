# GemRB - Infinity Engine Emulator
#
# CustomSpellMenu.py - an all-at-once spell grid inspired by Bubb's Spell Menu.
#
# GemRB 0.9.5 build.  Verified against the 0.9.5 GUIScripts and core sources;
# the CreateView/TextEdit-reparenting/BuildButton techniques are unchanged from
# 0.9.4.  The accompanying ActionsWindow.py is the 0.9.5 version with the hook.
#
# GemRB 0.9.4/0.9.5 notes (why this looks different from the usual pseudo-code):
#  * GemRB.CreateWindow() and Window.CreateTextEdit() do not exist.  We build a
#    full screen Window with GemRB.CreateView(id, IE_GUI_INVALID, frame), then
#    create buttons/labels with GView.CreateButton()/CreateLabel().
#  * There is no IE_GUI_EDIT_ON_CHANGE / IE_GUI_EDIT_ON_DONE constant; the
#    wrappers expose GControl.OnChange() and GTextEdit.OnDone()/OnCancel().
#  * CreateView() cannot make a TextEdit, so the one from GUICG window 5 is
#    reparented into our window (and the now-empty donor window is closed).
#  * GemRB.SpellCast() takes (pc, typeBitfield, spelldataIndex).  We reuse
#    ActionsWindow.SpellPressed() so target mode and the action bar are reset
#    exactly like a normal action-bar cast.

import GemRB
import GameCheck
import GUICommon
import ActionsWindow
from GUIDefines import *
from ie_spells import *

# GUIDefines.py in 0.9.4 does not export IE_GUI_INVALID
IE_GUI_INVALID = 255

# The window has no CHU controls, so we own the whole id space.
WINDOW_ID = 60000
ID_BACKDROP = 1
ID_PANEL = 2
ID_TITLE = 3
ID_SEARCH_LABEL = 4
ID_SEARCH_EDIT = 5
ID_FILTER_BASE = 10  # 10, 11, 12, 13
ID_CLOSE = 20
ID_FOOTER = 21

# Window flags accept the WF_* values from GUIDefines.
WF_FLAGS = WF_BORDERLESS | WF_ALPHA_CHANNEL | WF_DESTROY_ON_CLOSE

BACKDROP_COLOR = {'r': 0, 'g': 0, 'b': 0, 'a': 150}
PANEL_COLOR = {'r': 26, 'g': 22, 'b': 18, 'a': 245}
BUTTON_COLOR = {'r': 58, 'g': 46, 'b': 33, 'a': 255}
BUTTON_TEXT_COLOR = {'r': 255, 'g': 211, 'b': 128, 'a': 255}


def _style_flat_button(btn, label):
	# A sprite-backed Button hit-tests only the sprite's opaque pixels, which
	# would leave the label outside the clickable region.  Clearing the sprite
	# makes HitTest use the whole frame, and the background colour draws the box.
	btn.SetSprites("", 0, 0, 0, 0, 0)
	btn.SetBackground(BUTTON_COLOR)
	btn.SetColor(BUTTON_TEXT_COLOR)
	btn.SetFont("NORMAL")
	btn.SetText(label)
	btn.SetState(IE_GUI_BUTTON_UNPRESSED)

# filter key -> spellbook type
FILTERS = (
	('all', 'All'),
	('wizard', 'Mage'),
	('priest', 'Priest'),
	('innate', 'Innate'),
)
FILTER_BOOKTYPE = {
	'wizard': IE_SPELL_TYPE_WIZARD,
	'priest': IE_SPELL_TYPE_PRIEST,
	'innate': IE_SPELL_TYPE_INNATE,
}

# guibtbut BAM frames are 42x42; button frames must match so the whole
# visible sprite is inside the clickable region.
ICON_SIZE = 42
ICON_PITCH = 44
LEVEL_LABEL_W = 120
ICON_OFFSET = 124
ROW_HEIGHT = 48
MAX_PER_ROW = 7
GRID_TOP = 84
PANEL_HEIGHT = 640
PANEL_WIDTH = 900

MenuWindow = None
SearchEdit = None
FilterButtons = {}
GridViews = []
AllSpells = []
VisibleSpells = []
CurrentFilter = 'all'
CurrentPC = None
PanelX = 0
PanelY = 0
PanelW = PANEL_WIDTH
PanelH = PANEL_HEIGHT
NextGridID = 100

# View_AddSubview(..., sibling=None) appends at the BACK of the draw order.
# Tracking the last added view lets us insert each new one in front of it, so
# the panel and its controls are not hidden behind the full-screen backdrop.
TopView = None
BaseTopView = None


def _log(message):
	try:
		GemRB.Log(LOG_ERROR, "CustomSpellMenu", str(message))
	except Exception:
		print("CustomSpellMenu:", message)


def _new_id():
	global NextGridID
	NextGridID += 1
	return NextGridID


def _add_view(ctype, cid, frame, construct_args=None):
	"""Create a view and insert it in front of the last view we added."""
	global TopView
	if construct_args is None:
		view = GemRB.CreateView(cid, ctype, frame)
	else:
		view = GemRB.CreateView(cid, ctype, frame, construct_args)
	created = MenuWindow.AddSubview(view, TopView, cid)
	GemRB.RemoveScriptingRef(view)
	TopView = created
	return created


def _create_button(cid, x, y, w, h):
	return _add_view(IE_GUI_BUTTON, cid, {'x': x, 'y': y, 'w': w, 'h': h})


def _create_label(cid, x, y, w, h, font, text, alignment):
	return _add_view(IE_GUI_LABEL, cid, {'x': x, 'y': y, 'w': w, 'h': h},
		(font, text, alignment))


# ---------------------------------------------------------------------------
# Data gathering
# ---------------------------------------------------------------------------
def GatherSpells(pc):
	"""Every memorized spell, grouped by resref, with the remaining cast count.

	Custom/modded spells come along automatically because everything is read
	from the live CRE spellbook and SPL headers.
	"""
	spells = []
	for booktype in (IE_SPELL_TYPE_WIZARD, IE_SPELL_TYPE_PRIEST, IE_SPELL_TYPE_INNATE):
		typebit = 1 << booktype
		# 20 covers the normal 9 arcane / 7 divine levels plus modded extras.
		for level in range(20):
			slots = GemRB.GetMemorizedSpellsCount(pc, booktype, level, False)
			if not slots:
				continue

			grouped = {}
			order = []
			for i in range(slots):
				memo = GemRB.GetMemorizedSpell(pc, booktype, level, i)
				resref = memo['SpellResRef']
				key = resref.upper()
				if key not in grouped:
					data = GemRB.GetSpell(resref, True)
					if not data:
						continue
					index = GemRB.GetSpelldataIndex(pc, resref, typebit)
					spell = dict(data)
					spell['resref'] = resref
					spell['name'] = GemRB.GetString(data['SpellName'])
					spell['BookType'] = booktype
					spell['TypeBit'] = typebit
					spell['MemorizedLevel'] = level
					spell['SpellIndex'] = index + 1000 * typebit if index != -1 else -1
					spell['count'] = 0
					grouped[key] = spell
					order.append(key)
				if memo['Flags']:
					grouped[key]['count'] += 1

			for key in order:
				spells.append(grouped[key])
	return spells


# ---------------------------------------------------------------------------
# Casting / info
# ---------------------------------------------------------------------------
def _restore_action_bar():
	# 0.9.5 has SetActionLevel(), which also clears the action-bar
	# configuration flag; fall back to the raw variable if it is missing.
	if hasattr(ActionsWindow, "SetActionLevel"):
		ActionsWindow.SetActionLevel(UAW_STANDARD)
	else:
		GemRB.SetVar("ActionLevel", UAW_STANDARD)
	GemRB.SetVar("Type", 0)
	GemRB.SetVar("TopIndex", 0)
	GemRB.SetVar("QSpell", -1)
	try:
		ActionsWindow.CustomSpellMenuActive = False
		ActionsWindow.UpdateActionsWindow()
	except Exception as e:
		_log("could not restore action bar: %s" % e)


def _cast_spell(spell):
	if spell['count'] <= 0 or spell['SpellIndex'] < 0:
		return
	CloseCustomSpellMenu()
	# SpellPressed() handles target mode, quick-slot setup, SpellCast() and the
	# second SpellCast(-1, 0) that reinitialises the engine spell list.
	GemRB.SetVar("Spell", spell['SpellIndex'])
	GemRB.SetVar("Type", spell['TypeBit'])
	GemRB.SetVar("QSpell", -1)
	GemRB.SetVar("TopIndex", 0)
	ActionsWindow.SpellPressed()


def _show_info(spell):
	try:
		if spell['BookType'] == IE_SPELL_TYPE_WIZARD:
			import GUIMG
			GUIMG.OpenMageSpellInfoWindow(spell, "Memorized")
		else:
			import GUIPR
			GUIPR.OpenPriestSpellInfoWindow(spell)
	except Exception as e:
		_log("could not open spell info: %s" % e)


# ---------------------------------------------------------------------------
# Grid rendering
# ---------------------------------------------------------------------------
def _matches_filter(spell):
	if CurrentFilter == 'all':
		return True
	return spell['BookType'] == FILTER_BOOKTYPE[CurrentFilter]


def _filtered_spells():
	query = SearchEdit.QueryText().lower() if SearchEdit else ""
	result = [s for s in AllSpells if _matches_filter(s)]
	if query:
		result = [s for s in result if query in s['name'].lower()]
	result.sort(key=lambda s: (s['BookType'], s['MemorizedLevel'], s['name']))
	return result


def _clear_grid():
	global TopView
	for view in GridViews:
		try:
			GemRB.RemoveView(view, True)
		except Exception as e:
			_log("could not remove grid view: %s" % e)
	GridViews[:] = []
	# The deleted views were the frontmost ones; resume stacking after the
	# last persistent control (the footer label).
	TopView = BaseTopView


def _add_spell_button(spell, x, y):
	btn = _create_button(_new_id(), x, y, ICON_SIZE, ICON_SIZE)
	btn.SetSprites("guibtbut", 0, 0, 1, 2, 3)
	btn.SetSpellIcon(spell['resref'], 1)
	btn.SetFlags(IE_GUI_BUTTON_PICTURE | IE_GUI_BUTTON_ALIGN_BOTTOM | IE_GUI_BUTTON_ALIGN_RIGHT, OP_SET)
	btn.SetFont("NUMBER")
	btn.SetText(str(spell['count']) if spell['count'] else "")
	btn.SetTooltip("%s (%d left)" % (spell['name'], spell['count']))
	if spell['count'] > 0 and spell['SpellIndex'] >= 0:
		btn.SetState(IE_GUI_BUTTON_UNPRESSED)
		btn.OnPress(lambda b, s=spell: _cast_spell(s))
	else:
		btn.SetState(IE_GUI_BUTTON_DISABLED)
		btn.OnPress(None)
	btn.OnRightPress(lambda b, s=spell: _show_info(s))
	GridViews.append(btn)


def _render_column(spells, colx):
	by_level = {}
	for spell in spells:
		by_level.setdefault(spell['MemorizedLevel'], []).append(spell)

	y = PanelY + GRID_TOP
	for level in sorted(by_level):
		label = _create_label(
			_new_id(), colx, y, LEVEL_LABEL_W, ICON_SIZE, "REALMS",
			"Lvl %d" % (level + 1), IE_FONT_ALIGN_LEFT | IE_FONT_ALIGN_MIDDLE)
		GridViews.append(label)
		for i, spell in enumerate(by_level[level]):
			row = i // MAX_PER_ROW
			col = i % MAX_PER_ROW
			_add_spell_button(spell, colx + ICON_OFFSET + col * ICON_PITCH, y + row * ROW_HEIGHT)
		y += ROW_HEIGHT * (1 + (len(by_level[level]) - 1) // MAX_PER_ROW)


def RenderGrid():
	global VisibleSpells
	if not MenuWindow:
		return
	_clear_grid()
	VisibleSpells = _filtered_spells()

	if CurrentFilter in ('all', 'wizard'):
		left = [s for s in VisibleSpells if s['BookType'] == IE_SPELL_TYPE_WIZARD]
		right = [s for s in VisibleSpells if s['BookType'] != IE_SPELL_TYPE_WIZARD]
	else:
		left = [s for s in VisibleSpells]
		right = []

	left_x = PanelX + 16
	right_x = PanelX + PanelW // 2 + 4
	_render_column(left, left_x)
	if right:
		_render_column(right, right_x)

	if not VisibleSpells:
		msg = _create_label(
			_new_id(), PanelX + 16, PanelY + GRID_TOP, PanelW - 32, 30,
			"REALMS", "No matching spells.", IE_FONT_ALIGN_CENTER | IE_FONT_ALIGN_MIDDLE)
		GridViews.append(msg)


# ---------------------------------------------------------------------------
# Search box (reparented TextEdit)
# ---------------------------------------------------------------------------
def _create_search_edit():
	global TopView
	# GUICG 5 / control 2 is the character-name TextEdit in BG2.  CreateView
	# cannot make an IE_GUI_EDIT in 0.9.4, so we borrow this one.
	donor = GemRB.LoadWindow(5, "GUICG")
	donor.SetVisible(False)
	edit = donor.GetControl(2)
	if not edit:
		donor.Close()
		_log("GUICG window 5 has no TextEdit; search disabled")
		return None
	edit = MenuWindow.AddSubview(edit, TopView, ID_SEARCH_EDIT)
	TopView = edit
	donor.Close()
	edit.SetVisible(True)
	frame = edit.GetFrame()
	frame['x'] = PanelX + 495
	frame['y'] = PanelY + 42
	frame['w'] = 250
	frame['h'] = 26
	edit.SetFrame(frame)
	edit.SetFont("NORMAL")
	edit.SetText("")
	edit.OnChange(_on_search_change)
	edit.OnDone(_on_search_done)
	edit.OnCancel(CloseCustomSpellMenu)
	return edit


def _on_search_change():
	RenderGrid()


def _on_search_done():
	if not VisibleSpells:
		# in case a change event was missed
		RenderGrid()
	for spell in VisibleSpells:
		if spell['count'] > 0 and spell['SpellIndex'] >= 0:
			_cast_spell(spell)
			return


# ---------------------------------------------------------------------------
# Filters / close
# ---------------------------------------------------------------------------
def _set_filter(key):
	global CurrentFilter
	CurrentFilter = key
	for btn_key, btn in FilterButtons.items():
		btn.SetState(IE_GUI_BUTTON_SELECTED if btn_key == key else IE_GUI_BUTTON_UNPRESSED)
	RenderGrid()


def CloseCustomSpellMenu(*args):
	global MenuWindow, SearchEdit
	window = MenuWindow
	MenuWindow = None
	SearchEdit = None
	FilterButtons.clear()
	# Do not delete the grid views from inside a callback: the button whose
	# handler is running may be one of them.  Closing the window queues all of
	# its subviews for deletion after the handler returns.
	GridViews[:] = []
	AllSpells[:] = []
	VisibleSpells[:] = []
	if window:
		try:
			window.Close()
		except Exception as e:
			_log("could not close menu window: %s" % e)
	_restore_action_bar()


def _on_window_closed():
	# Fires when the engine closes the window for us (e.g. the built-in Escape
	# handler); CloseCustomSpellMenu() normally gets there first.
	global MenuWindow, SearchEdit
	MenuWindow = None
	SearchEdit = None
	FilterButtons.clear()
	GridViews[:] = []
	_restore_action_bar()


def OpenCustomSpellMenu(pc=None):
	"""Open the spell grid.  Returns True when it handled the cast press."""
	global MenuWindow, SearchEdit, AllSpells, CurrentFilter
	global PanelX, PanelY, PanelW, PanelH, NextGridID, CurrentPC
	global TopView, BaseTopView

	if MenuWindow:
		CloseCustomSpellMenu()

	if pc is None:
		pc = GemRB.GameGetFirstSelectedActor()
	if pc is None:
		return False

	CurrentPC = pc
	CurrentFilter = 'all'
	NextGridID = 100
	TopView = None
	BaseTopView = None

	screen_w = GemRB.GetSystemVariable(SV_WIDTH)
	screen_h = GemRB.GetSystemVariable(SV_HEIGHT)
	PanelW = min(PANEL_WIDTH, screen_w - 60)
	PanelH = min(PANEL_HEIGHT, screen_h - 80)
	panel_w = PanelW
	panel_h = PanelH
	PanelX = (screen_w - panel_w) // 2
	PanelY = 50

	MenuWindow = GemRB.CreateView(WINDOW_ID, IE_GUI_INVALID,
		{'x': 0, 'y': 0, 'w': screen_w, 'h': screen_h})
	# OP_SET *replaces* all flags; OP_OR preserves the ones the Window constructor
	# already set (notably DestroyOnClose, needed so Close() unregisters the id).
	MenuWindow.SetFlags(WF_FLAGS, OP_OR)
	MenuWindow.OnClose(_on_window_closed)

	# Full-screen click catcher: clicking outside the panel closes the menu.
	backdrop = _create_button(ID_BACKDROP, 0, 0, screen_w, screen_h)
	backdrop.SetFlags(IE_GUI_BUTTON_NO_IMAGE, OP_SET)
	backdrop.SetBackground(BACKDROP_COLOR)
	backdrop.SetState(IE_GUI_BUTTON_UNPRESSED)
	backdrop.OnPress(CloseCustomSpellMenu)

	# The visible panel.  Its background also soaks up clicks between icons.
	panel = _create_button(ID_PANEL, PanelX, PanelY, panel_w, panel_h)
	panel.SetFlags(IE_GUI_BUTTON_NO_IMAGE, OP_SET)
	panel.SetBackground(PANEL_COLOR)
	panel.SetState(IE_GUI_BUTTON_UNPRESSED)

	name = GemRB.GetPlayerName(pc, 0)
	title = _create_label(ID_TITLE, PanelX + 12, PanelY + 8,
		panel_w - 24, 28, "REALMS", "", IE_FONT_ALIGN_LEFT | IE_FONT_SINGLE_LINE)
	title.SetText("Spell Menu - " + str(name))

	filter_positions = (12, 98, 196, 312)
	filter_widths = (80, 92, 110, 110)
	for i, (key, label) in enumerate(FILTERS):
		btn = _create_button(ID_FILTER_BASE + i,
			PanelX + filter_positions[i], PanelY + 36, filter_widths[i], ICON_SIZE)
		_style_flat_button(btn, label)
		btn.OnPress(lambda b, k=key: _set_filter(k))
		FilterButtons[key] = btn

	search_label = _create_label(ID_SEARCH_LABEL, PanelX + 428, PanelY + 42,
		64, 26, "NORMAL", "Search:", IE_FONT_ALIGN_LEFT | IE_FONT_ALIGN_MIDDLE)
	search_label.SetColor({'r': 255, 'g': 204, 'b': 102, 'a': 255})

	SearchEdit = _create_search_edit()

	close_btn = _create_button(ID_CLOSE, PanelX + panel_w - 122, PanelY + 36,
		110, ICON_SIZE)
	_style_flat_button(close_btn, "Close")
	close_btn.OnPress(CloseCustomSpellMenu)
	close_btn.MakeEscape()

	footer = _create_label(ID_FOOTER, PanelX + 12, PanelY + panel_h - 34,
		panel_w - 24, 22, "NORMAL",
		"Click to cast  |  Right-click for description  |  Esc or outside to close",
		IE_FONT_ALIGN_LEFT | IE_FONT_SINGLE_LINE)
	footer.SetColor({'r': 180, 'g': 170, 'b': 150, 'a': 255})
	BaseTopView = TopView

	AllSpells = GatherSpells(pc)
	RenderGrid()

	MenuWindow.Focus()
	if SearchEdit:
		SearchEdit.Focus()
	return True
