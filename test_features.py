"""Integration checks with a temporary settings directory and mock key delivery."""
import tempfile
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

import keys
from keys import Gtk, Gdk, ui, ctl
from test_ui import wait


def check():
    Gtk.init([])
    target = Gtk.Window(title='PiKeys · проверка фокуса')
    other = Gtk.Window(title='PiKeys · второе окно')
    target.show_all()
    b = keys.Board(None)
    b.w,b.h,b.x,b.y = 780,306,95,90
    b.place()
    b.show_all()
    wait(450)

    def point(key):
        x,y,w,h,_ = next(r for r in b.boxes if r[-1] == key)
        return SimpleNamespace(x=b.frame[0]+x+w/2,y=b.frame[1]+y+h/2,
                               type=Gdk.EventType.BUTTON_PRESS,button=1)

    def click(key):
        e = point(key)
        b.press(b,e)
        b.release(b,e)

    def drag(key,dx,dy):
        e = point(key)
        b.press(b,e)
        e.x += dx
        e.y += dy
        b.motion(b,e)
        b.release(b,e)

    try:
        with patch.object(keys,'send') as send:
            click('EN')
            click('Панель')
            click('Вставить')
            send.assert_called_once_with('v',{'Ctrl'})
            click('terminal')
            click('Копировать')
            send.assert_called_with('c',{'Ctrl','Shift'})
            click('Вставить')
            send.assert_called_with('v',{'Ctrl','Shift'})
            send.reset_mock()
            for action in ('Отмена','Вырезать','Повтор','Выделить всё'):
                click(action)
            send.assert_not_called()
            click('terminal')
            for action,key in ctl.ACTIONS.items():
                click(action)
                send.assert_called_with(key,{'Ctrl'})
            click('Ctrl')
            click('Ctrl')
            assert b.locked == {'Ctrl'}
            click('a')
            click('b')
            send.assert_called_with('b',{'Ctrl'})
            click('reset')
            assert not b.locked and not b.mods
            click('Fn')
            click('Win')
            click('Ctrl')
            click('Alt')
            click('F3')
            send.assert_called_with('F3',{'Win','Ctrl','Alt'})
            for key in ctl.FKEYS+ctl.NAV:
                click(key)
                send.assert_called_with(key,set())
            click('#+=')
            click('№')
            send.assert_called_with('№',set())
            click('pad')
            assert b.frame[2]>780
            click('settings')
            assert b.opts.language == 'en'
            click('language')
            assert b.opts.language == 'ru' and not b.ru
            assert ctl.captions(b.opts)['Панель'] == 'Панель'
            click('RU')
            click('language')
            assert b.opts.language == 'en' and b.ru
            click('language')
            click('EN')
            for option in ('secondary','opacity','interval','delay','fixed'):
                click(option)
            assert b.opts.secondary and b.opts.opacity==90 and b.opts.interval==45
            before = b.frame
            drag(ui.MOVE,20,20)
            drag(ui.RESIZE,30,30)
            assert b.frame==before
            click('fixed')
            click('right')
            assert b.frame[0]+b.frame[2]==b.sw
            click('free')
            click('settings')
            previous = b.frame
            click('mini')
            assert b.mini and b.frame[2:]==(64,50)
            old_x, old_y = b.frame[:2]
            drag('restore',-100,10)
            assert b.frame[:2] == (old_x-100, old_y+10)
            click('restore')
            assert not b.mini and b.frame==previous
            click(ui.MOVE)
            click(ui.MOVE)
            assert (b.w,b.h)==(900,300)
            clone = keys.Board(None)
            assert clone.opts==b.opts and clone.ru==b.ru
            clone.destroy()
            click('Ctrl')
            click('Ctrl')
            assert b.locked == {'Ctrl'}
            send.reset_mock()
            e=point('a')
            b.press(b,e)
            other.show_all()
            other.present()
            wait(350)
            assert other.is_active()
            b.release(b,e)
            send.assert_not_called()
            assert not b.mods and not b.locked
            print('Shortcuts, modifier lock, Fn, pad, settings, docking, mini, focus OK')
    finally:
        b.destroy()
        other.destroy()
        target.destroy()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d, patch.object(keys,'settings',Path(d)/'position.json'):
        check()
