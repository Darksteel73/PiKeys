"""Test shortcut delivery without reading or changing the clipboard."""
from unittest.mock import patch
from types import SimpleNamespace
import keys
from keys import Gtk, Gdk
from test_ui import wait

Gtk.init([])
w = Gtk.Window(title='Проверка сочетаний')
entry = Gtk.Entry()
w.add(entry)
events = []

def paste(widget):
    widget.stop_emission_by_name('paste-clipboard')
    events.append('paste')

entry.connect('paste-clipboard',paste)
w.show_all()
entry.grab_focus()
with patch.object(keys,'settings') as settings:
    settings.exists.return_value=False
    b=keys.Board(None)
    b.show_all()
    wait(550)
    def point(key):
        x,y,a,h,_=next(r for r in b.boxes if r[-1]==key)
        return SimpleNamespace(x=b.x+x+a/2,y=b.y+y+h/2,type=Gdk.EventType.BUTTON_PRESS,button=1)
    def click(key):
        e=point(key)
        assert w.is_active() and entry.has_focus()
        b.press(b,e)
        b.release(b,e)
        wait(80)
    for lang,key in [('EN','v'),('RU','м')]:
        click(lang)
        click('Ctrl')
        click(key)
        print(lang,len(events))
    assert events==['paste','paste']
    b.press(b,point('Ctrl'))
    b.motion(b,point('м'))
    assert w.is_active() and entry.has_focus()
    b.release(b,point('м'))
    wait(100)
    assert len(events)==3
    def terminal_shortcut(widget,event):
        if event.keyval in (Gdk.KEY_v,Gdk.KEY_V) and event.state & Gdk.ModifierType.CONTROL_MASK and event.state & Gdk.ModifierType.SHIFT_MASK:
            events.append('terminal')
            return True
        return False

    entry.connect('key-press-event',terminal_shortcut)
    click('Ctrl')
    click('Shift')
    click('М')
    assert events == ['paste']*3 + ['terminal']
    assert not b.mods
    print('Ctrl drag and Ctrl+Shift+V OK')
    click('Панель')
    click('Вставить')
    click('terminal')
    click('Вставить')
    assert events[-2:] == ['paste','terminal']
    print('Panel paste actions OK')
    b.destroy()
    w.destroy()
