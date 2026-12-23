import os, json, ctypes, time
from dataclasses import asdict, replace
import controls as ctl
import appearance as ui
from pathlib import Path
import cairo

root = Path(__file__).resolve().parent
for typelib in (root/'deps/usr/lib').glob('*/girepository-1.0'):
    os.environ['GI_TYPELIB_PATH'] = str(typelib)
os.environ['GDK_BACKEND'] = 'wayland'
import gi
gi.require_version('Gtk','3.0')
gi.require_version('GtkLayerShell','0.1')
from gi.repository import Gtk, Gdk, GLib, GtkLayerShell as Layer

settings = root/'position.json'
special = {'←':'Left','→':'Right','↑':'Up','↓':'Down','Esc':'Escape',
           'Enter':'Return','⌫':'BackSpace','Tab':'Tab','Del':'Delete'}

special.update({key:key for key in ctl.FKEYS})
special.update(Home='Home', End='End', PgUp='Page_Up', PgDn='Page_Down',
               Ins='Insert', PrtSc='Print', Super='Super_L')

driver = ctypes.CDLL(str(root/'deps/input.so'))
driver.tap.argtypes = [ctypes.c_uint32,ctypes.c_uint32]
driver.tap.restype = ctypes.c_int


def send(key, mods):
    symbol = Gdk.keyval_from_name(special[key]) if key in special else Gdk.unicode_to_keyval(ord(key))
    masks = {'Shift':Gdk.ModifierType.SHIFT_MASK, 'Ctrl':Gdk.ModifierType.CONTROL_MASK,
             'Alt':Gdk.ModifierType.MOD1_MASK, 'Win':Gdk.ModifierType.MOD4_MASK}
    mask = 0
    for mod in mods:
        mask |= int(masks[mod])
    if driver.tap(symbol, mask) != 0:
        raise OSError('Wayland keyboard unavailable')


def rows(ru,shift):
    top = 'ё1234567890-=' if ru else '`1234567890-='
    if shift:
        top = 'Ё!"№;%:?*()_+' if ru else '~!@#$%^&*()_+'
    letters = ['йцукенгшщзхъ','фывапролджэ','ячсмитьбю.'] if ru else [
        'qwertyuiop[]','asdfghjkl;\'', 'zxcvbnm,./']
    if shift:
        letters = [s.upper().translate(str.maketrans('[];\',./','{}:"<>?')) for s in letters]
        if ru: letters[2]='ЯЧСМИТЬБЮ,'
    return [['Esc',*top,'⌫'],['Tab',*letters[0],'Del'],
            ['Caps',*letters[1],'Enter'],['Shift',*letters[2],'↑','Shift'],
            ['Ctrl','Alt','РУ / EN','Пробел','\\','←','↓','→']]

class Board(Gtk.Window):
    def __init__(self, app):
        super().__init__(application=app)
        self.set_title('PiKeys')
        Layer.init_for_window(self)
        Layer.set_layer(self,Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(self,Layer.KeyboardMode.NONE)
        # A fixed surface makes pointer coordinates independent of pending
        # compositor updates. Only the keyboard rectangle accepts clicks.
        for edge in [Layer.Edge.TOP,Layer.Edge.LEFT,Layer.Edge.BOTTOM,Layer.Edge.RIGHT]:
            Layer.set_anchor(self,edge,True)
        self.set_decorated(False)
        self.set_resizable(False)
        screen=Gdk.Display.get_default().get_monitor(0).get_geometry()
        self.sw,self.sh=screen.width,screen.height
        self.x,self.y,self.w,self.h= (self.sw-900)//2,self.sh-355,900,300
        self.ru=True
        if settings.exists():
            self.x,self.y,self.w,self.h,self.ru=json.loads(settings.read_text())
        self.preferences = settings.with_name('preferences.json')
        self.opts = ctl.Options()
        if self.preferences.exists() is True:
            try:
                self.opts = ctl.Options.load(json.loads(self.preferences.read_text()))
            except (OSError,ValueError,AttributeError):
                pass
        self.panel = ''
        self.mini = False
        self.mini_pos = None
        self.mods = set()
        self.locked = set()
        self.last_mod = self.last_grip = None
        self.focus = driver.focus_generation()
        self.frame = (0,0,1,1)
        self.pad = self.extra = 0
        self.drag=None
        self.timer = None
        self.repeated = False
        self.repeat_key = None
        self.paint_cache = None
        self.paint_state = None
        self.boxes=[]
        self.hover = self.pressed = None
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK|Gdk.EventMask.BUTTON_RELEASE_MASK|
                        Gdk.EventMask.POINTER_MOTION_MASK|Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('draw',self.draw_keys)
        self.connect('size-allocate',self.allocated)
        self.connect('unmap',self.deactivate)
        self.connect('grab-broken-event',self.cancel)
        self.connect('leave-notify-event',self.leave)
        self.connect('button-press-event',self.press)
        self.connect('button-release-event',self.release)
        self.connect('motion-notify-event',self.motion)
        self.place()

    def allocated(self, widget, allocation):
        size = allocation.width, allocation.height
        if size[0] >= 520 and size[1] >= 200 and size != (self.sw, self.sh):
            self.sw, self.sh = size
            self.place()

    def place(self):
        self.w = min(self.sw, max(520, round(self.w)))
        self.h = min(self.sh, max(200, round(self.h)))
        self.x = max(0, min(self.sw-self.w, round(self.x)))
        self.y = max(0, min(self.sh-self.h, round(self.y)))
        self.redraw()
        width,height,self.pad,self.extra = ui.metrics(
            self.w,self.h,self.panel,self.opts,self.sw,self.sh,self.mini)
        x,y = self.mini_pos if self.mini and self.mini_pos else (self.x,self.y)
        x,y = max(0,min(round(x),self.sw-width)), max(0,min(round(y),self.sh-height))
        if self.opts.dock == 'right':
            x = self.sw-width
        if self.opts.dock == 'left':
            x = 0
        if self.opts.dock == 'bottom':
            y = self.sh-height
        if self.opts.dock == 'top':
            y = 0
        self.frame = x,y,width,height
        self.input_shape_combine_region(cairo.Region(cairo.RectangleInt(*self.frame)))
        self.update_layout()
        self.redraw()

    def update_layout(self):
        _,_,w,h = self.frame
        self.boxes, _ = ui.layout(w,h,rows(self.ru,'Shift' in self.mods),
                                  self.panel,self.opts,self.pad,self.extra,self.mini)

    def redraw(self):
        self.queue_draw_area(*self.frame)

    def draw_keys(self, widget, c):
        x,y,w,h = self.frame
        state = (w,h,self.ru,frozenset(self.mods),self.hover,self.pressed,self.opts,
                 self.panel,self.pad,self.extra,self.mini,frozenset(self.locked))
        if state != self.paint_state:
            self.paint_cache = cairo.ImageSurface(cairo.FORMAT_ARGB32, w,h)
            shift = 'Shift' in self.mods
            ui.draw(cairo.Context(self.paint_cache),w,h,rows(self.ru,shift),
                    self.ru,self.mods,self.hover,self.pressed,panel=self.panel,
                    opts=self.opts,pad=self.pad,extra=self.extra,mini=self.mini,
                    locked=self.locked,secondary=rows(not self.ru,shift) if self.opts.secondary else None)
            self.paint_state = state
        c.set_operator(cairo.OPERATOR_CLEAR)
        c.paint()
        c.set_operator(cairo.OPERATOR_OVER)
        c.set_source_surface(self.paint_cache,x,y)
        c.paint_with_alpha(1 if self.mini else self.opts.opacity/100)
        return True

    def hit(self, e):
        px, py = e.x-self.frame[0], e.y-self.frame[1]
        for i,(x,y,w,h,key) in enumerate(self.boxes):
            if x <= px < x+w and y <= py < y+h:
                return i
        return None

    def highlight(self, index):
        if self.hover == index:
            return
        self.hover = index
        name = None
        if index is not None:
            action = self.boxes[index][-1]
            name = {ui.MOVE: 'move', ui.RESIZE: 'se-resize'}.get(action,'pointer')
        cursor = Gdk.Cursor.new_from_name(self.get_display(),name) if name else None
        self.get_window().set_cursor(cursor)
        self.redraw()

    def reset_mods(self):
        self.mods.clear()
        self.locked.clear()
        self.last_mod = None
        self.update_layout()
        self.redraw()

    def deactivate(self,*args):
        self.cancel()
        self.reset_mods()

    def check_focus(self):
        generation = driver.focus_generation()
        if generation != self.focus:
            self.focus = generation
            self.deactivate()
            return False
        return generation >= 0

    def stop_repeat(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None

    def cancel(self, *args):
        self.stop_repeat()
        self.drag = self.pressed = self.repeat_key = None
        self.repeated = False
        self.redraw()
        return False

    def leave(self, widget, e):
        if not self.drag:
            self.cancel()
            self.highlight(None)

    def press(self, widget, e):
        # GTK also reports double/triple-click notifications after a press.
        if e.button != 1 or e.type != Gdk.EventType.BUTTON_PRESS:
            return
        self.check_focus()
        index = self.hit(e)
        if index is None or self.pressed is not None:
            return
        self.pressed = index
        self.highlight(index)
        key = self.boxes[index][-1]
        if key != ui.MOVE:
            self.last_grip = None
        if key in (ui.MOVE, ui.RESIZE,'restore'):
            if not self.opts.fixed:
                self.drag = (key, e.x, e.y, *self.frame[:2], self.w, self.h)
        elif key not in ctl.MODS:
            self.last_mod = None
        if self.can_repeat(key):
            self.repeat_key = self.output(key)
            self.timer = GLib.timeout_add(self.opts.delay, self.repeat)
        self.redraw()

    def can_repeat(self, key):
        if self.mods & {'Ctrl','Alt','Win'}:
            return False
        return len(key) == 1 or key in (ui.SPACE,'Del')

    def repeat(self):
        self.timer = None
        if self.check_focus() and self.pressed is not None and self.repeat_key is not None:
            self.repeated = True
            self.emit_key(*self.repeat_key)
            if self.repeat_key is not None:
                self.timer = GLib.timeout_add(self.opts.interval, self.repeat)
        return GLib.SOURCE_REMOVE

    def output(self, key):
        if key == ui.SPACE:
            key = ' '
        if 'Caps' in self.mods and len(key)==1:
            key = key.upper()
        mods = self.mods & {'Ctrl','Alt','Win'}
        if mods and key.lower() in 'йцукенгшщзхъфывапролджэячсмитьбю':
            key = "qwertyuiop[]asdfghjkl;'zxcvbnm,."['йцукенгшщзхъфывапролджэячсмитьбю'.index(key.lower())]
        if 'Shift' in self.mods and (key in special or mods):
            mods.add('Shift')
        return key, mods

    def emit_key(self, key, mods):
        # Serialize complete taps without queueing input after focus changes.
        try:
            send(key, mods)
        except OSError:
            self.cancel()
            self.get_display().beep()
            return
        self.mods.intersection_update(self.locked | {'Caps'})
        self.update_layout()
        self.redraw()

    def modifier(self, key):
        now = time.monotonic()
        if key in self.locked:
            self.locked.remove(key)
            self.mods.discard(key)
            self.last_mod = None
        elif key in self.mods and self.last_mod and self.last_mod[0]==key and now-self.last_mod[1]<.42:
            self.locked.add(key)
            self.last_mod = None
        else:
            self.mods.symmetric_difference_update([key])
            self.last_mod = (key,now) if key in self.mods else None

    def activate_key(self, key):
        if key in (ui.MOVE,ui.RESIZE):
            return
        if key in (ui.LANG,'RU','EN'):
            self.ru = not self.ru if key == ui.LANG else key == 'RU'
            self.mods.intersection_update(self.locked | {'Caps'})
        elif key in ctl.MODS:
            self.modifier(key)
        elif key == 'Caps':
            self.mods.symmetric_difference_update([key])
        elif key in ctl.LAYERS:
            self.panel = '' if self.panel == key else key
            self.place()
        elif key == 'Super':
            self.reset_mods()
            self.emit_key('Super',set())
        elif key == 'reset':
            self.reset_mods()
        elif key == 'open':
            self.reset_mods()
            GLib.spawn_async(['lxterminal'],flags=GLib.SpawnFlags.SEARCH_PATH)
        elif key in ctl.ACTIONS:
            shortcut = ctl.shortcut(key,self.opts.terminal)
            if shortcut:
                self.emit_key(*shortcut)
        elif key in ('mini','restore'):
            self.reset_mods()
            if key=='mini':
                self.mini_pos = self.frame[:2]
            self.mini = key=='mini'
            self.place()
        elif key == 'standard':
            self.w,self.h = 900,300
            self.place()
        elif key in ctl.captions(self.opts) or key=='pad':
            if key=='free' or self.opts.dock==key:
                self.x,self.y = self.frame[:2]
            self.opts = self.opts.toggle(key)
            self.place()
        elif key == ui.HIDE:
            self.highlight(None)
            self.hide()
        else:
            self.emit_key(*self.output(key))
        self.update_layout()
        self.redraw()

    def drag_to(self, e):
        op, px, py, x, y, w, h = self.drag
        dx, dy = e.x-px, e.y-py
        if op == 'restore':
            self.mini_pos = x+dx,y+dy
        elif op == ui.MOVE:
            self.x,self.y = x+dx,y+dy
        else:
            factor = 1.28 if self.opts.pad else 1
            right = self.sw if self.opts.dock == 'right' else self.sw-x
            below = self.sh if self.opts.dock == 'bottom' else self.sh-y
            self.w = min(w+dx/factor,right/factor)
            self.h = min(h+dy,below-self.extra)
        self.place()

    def motion(self, widget, e):
        if self.drag:
            self.drag_to(e)
            return
        index = self.hit(e)
        if self.pressed is not None and self.boxes[self.pressed][-1] in ctl.MODS:
            self.highlight(index)
            return
        if self.pressed is not None and self.pressed != index:
            self.cancel()
        self.highlight(index)

    def save(self):
        for path, obj in ((settings,[self.x,self.y,self.w,self.h,self.ru]),
                          (self.preferences,asdict(self.opts))):
            data = json.dumps(obj)
            if not path.exists() or path.read_text()!=data:
                temporary = path.with_suffix('.json.tmp')
                temporary.write_text(data)
                temporary.replace(path)

    def release(self, widget, e):
        if e.button != 1 or self.pressed is None:
            return
        index = self.pressed
        source = self.boxes[index][-1]
        if self.drag:
            op,px,py,*_ = self.drag
            if abs(e.x-px)+abs(e.y-py) > 4:
                self.drag_to(e)
                self.last_grip = None
            elif op == 'restore':
                self.activate_key('restore')
            elif op == ui.MOVE:
                now = time.monotonic()
                if self.last_grip and now-self.last_grip < .42:
                    self.activate_key('standard')
                    self.last_grip = None
                else:
                    self.last_grip = now
        elif not self.repeated and self.check_focus():
            target = self.hit(e)
            if target == index:
                self.activate_key(source)
            elif source in ctl.MODS and target is not None:
                key = self.boxes[target][-1]
                if key in special or len(key)==1 or key==ui.SPACE:
                    self.mods.add(source)
                    self.update_layout()
                    self.activate_key(self.boxes[target][-1])
        self.cancel()
        if self.get_visible():
            self.highlight(self.hit(e))
        self.save()


def open_board(app):
    board=app.get_windows()[0] if app.get_windows() else Board(app)
    board.mini = False
    board.place()
    board.show_all()

if __name__=='__main__':
    app=Gtk.Application(application_id='io.github.Darksteel73.PiKeys')
    app.connect('activate',open_board)
    app.run([])
