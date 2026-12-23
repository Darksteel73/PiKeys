"""Run only on an interactive Wayland desktop. Sends input to our test entries."""
from types import SimpleNamespace
from unittest.mock import patch

import keys
from keys import Gtk, Gdk, GLib, ui


def wait(ms):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


def check():
    Gtk.init([])
    window = Gtk.Window(title='Проверка клавиатуры')
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    window.add(box)
    first, second = Gtk.Entry(), Gtk.Entry()
    for entry in (first, second):
        box.add(entry)
    window.show_all()
    first.grab_focus()
    b = keys.Board(None)
    b.x,b.y,b.w,b.h = 50,50,665,283
    b.ru = True
    b.place()
    b.show_all()
    wait(650)

    def point(key):
        x,y,w,h,_ = next(r for r in b.boxes if r[-1] == key)
        return SimpleNamespace(x=b.x+x+w/2, y=b.y+y+h/2,
                               button=1,type=Gdk.EventType.BUTTON_PRESS)

    def click(key):
        e = point(key)
        b.press(b,e)
        b.release(b,e)

    def focused(entry):
        return window.is_active() and entry.has_focus()

    def guarded_send(key, mods):
        assert focused(first) or focused(second), 'Тестовое поле потеряло фокус'
        send(key, mods)

    send = keys.send
    try:
        assert (b.x,b.y,b.w,b.h)==(50,50,665,283)
        assert not b.is_active()
        for key in [ui.MOVE,ui.RESIZE]:
            e = point(key)
            b.press(b,e)
            e.x += 43
            e.y += 14
            for _ in range(20):
                b.motion(b,e)
            b.release(b,e)
            wait(100)
        assert (b.x,b.y,b.w,b.h)==(93,64,708,297)
        print('Geometry and repeated motion OK')

        with patch.object(keys,'send',guarded_send):
            assert focused(first)
            click("я"); wait(70)
            click('EN')
            click("a"); wait(70)
            click(ui.LANG)
            click("б"); wait(70)
            click('EN')
            click('b')
            wait(180)
            assert first.get_text() == 'яaбb'
            second.grab_focus()
            wait(130)
            assert focused(second)
            for _ in range(2):
                e = point('x')
                b.press(b,e)
                b.press(b,e)
                b.release(b,e)
                wait(40)
                b.release(b,e)
                wait(40)
            wait(150)
            assert second.get_text() == 'xx'
            print('Two fields, RU/EN and one character per click OK')
            e = point('z')
            b.press(b,e)
            wait(830)
            b.release(b,e)
            wait(120)
            count = len(second.get_text())
            assert count >= 5
            wait(250)
            assert len(second.get_text()) == count
            e = point('⌫')
            b.press(b,e)
            wait(850)
            b.release(b,e)
            wait(120)
            assert len(second.get_text()) < count-1
            assert first.get_text() == 'яaбb'
            print('Repeat and stop OK')
            for ru in (False,True):
                click('RU' if ru else 'EN')
                for shift in (False,True):
                    second.set_text('')
                    sample = [key for row in keys.rows(ru,shift) for key in row
                              if len(key)==1 and key not in keys.special]
                    for key in sample:
                        if shift:
                            click('Shift')
                        click(key)
                        wait(15)
                    wait(100)
                    assert second.get_text() == ''.join(sample), (ru, shift)
            print('All printable keys in both languages and both cases OK')
            click('EN')

        with patch.object(keys, 'send') as mock:
            e = point('z')
            b.press(b,e)
            b.motion(b,point('x'))
            b.release(b,e)
            wait(610)
            mock.assert_not_called()
            for key in ('Enter','Esc','Tab','Shift','Ctrl','RU','EN',ui.LANG):
                assert not b.can_repeat(key)
            print('Cancellation OK')
    finally:
        b.destroy()
        window.destroy()


if __name__ == '__main__':
    with patch.object(keys,'settings') as settings:
        settings.exists.return_value = False
        check()
