import asyncio

import unreal

import pie


async def _forget_removed():
    unreal.SystemLibrary.collect_garbage()
    await asyncio.sleep(0.2)


def _owner(widget):
    outer = widget.get_outer()
    while outer and not isinstance(outer, unreal.UserWidget):
        outer = outer.get_outer()
    return outer


def _shown(widget):
    hidden = (unreal.SlateVisibility.COLLAPSED, unreal.SlateVisibility.HIDDEN)
    current = widget
    while current:
        if current.get_visibility() in hidden:
            return None
        parent = current.get_parent()
        if parent:
            current = parent
            continue
        if isinstance(current, unreal.UserWidget) and current.is_in_viewport():
            return current
        owner = _owner(current)
        current = owner if owner != current else None
    return None


def _enabled(widget):
    current = widget
    while current:
        if not current.get_is_enabled():
            return False
        current = current.get_parent() or _owner(current)
    return True


def _inside(widget, kind):
    current = widget.get_parent()
    while current:
        if isinstance(current, kind):
            return current
        current = current.get_parent()
    return None


def _widgets(world, kind):
    target = pie._world(world)
    found = []
    for widget in unreal.ObjectIterator(kind):
        try:
            if widget.get_world() == target:
                root = _shown(widget)
                if root:
                    found.append((root, widget))
        except Exception:
            continue
    return found


def _label(button, texts):
    return " | ".join(str(text.get_text()) for _, text in texts if _inside(text, unreal.Button) == button and str(text.get_text()))


def _buttons(world):
    texts = _widgets(world, unreal.TextBlock)
    return [(root, button, _label(button, texts)) for root, button in _widgets(world, unreal.Button)]


async def tree(world=1):
    await _forget_removed()
    texts = _widgets(world, unreal.TextBlock)
    return {
        "texts": [str(text.get_text()) for _, text in texts if str(text.get_text()) and not _inside(text, unreal.Button)],
        "buttons": [{"label": _label(button, texts), "enabled": _enabled(button)} for _, button in _widgets(world, unreal.Button)],
        "fields": [{"text": str(field.get_text()), "enabled": _enabled(field)} for _, field in _widgets(world, unreal.EditableTextBox)],
        "choices": [{"selected": box.get_selected_option(), "options": [box.get_option_at_index(i) for i in range(box.get_option_count())],
                     "enabled": _enabled(box)} for _, box in _widgets(world, unreal.ComboBoxString)],
    }


async def click(label, world=1, index=0, exact=True):
    await _forget_removed()
    buttons = _buttons(world)
    matches = [button for _, button, text in buttons if (text == label if exact else label in text)]
    if index >= len(matches):
        raise ValueError(f"no visible button {label!r}, visible: {[text for _, _, text in buttons]}")
    button = matches[index]
    if not _enabled(button):
        raise ValueError(f"button {label!r} is disabled")
    button.on_pressed.broadcast()
    button.on_released.broadcast()
    button.on_clicked.broadcast()
    return {"clicked": label}


async def type(text, world=1, index=0, commit=False):
    await _forget_removed()
    fields = [field for _, field in _widgets(world, unreal.EditableTextBox)]
    if index >= len(fields):
        raise ValueError(f"only {len(fields)} visible text fields")
    if not _enabled(fields[index]):
        raise ValueError("the text field is disabled")
    fields[index].set_text(text)
    fields[index].on_text_changed.broadcast(text)
    if commit:
        fields[index].on_text_committed.broadcast(text, unreal.TextCommit.ON_ENTER)
    return {"typed": str(fields[index].get_text())}
