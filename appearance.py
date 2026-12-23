"""Drawing and hit regions for the floating keyboard (logical pixels)."""
import math
from functools import lru_cache

import cairo
import controls as ctl

LANG = 'РУ / EN'
SPACE = 'Пробел'
MOVE, RESIZE, HIDE = 'move', 'resize', 'hide'
ARROWS = {'←': math.pi, '↓': math.pi / 2, '→': 0, '↑': -math.pi / 2}
# One shared key pitch across all rows; align the up and down arrows.
UNITS = (
    (1, *([1] * 13), 1.5),
    (1.5, *([1] * 12), 2),
    (1.75, *([1] * 11), 2.75),
    (2.25, *([1] * 10), 1.5, 1.75),
    (1.5, 1.25, 1.75, 4.75, 1.25, 5/3, 5/3, 5/3),
)
PITCH = 15.5
INK = 'f7f8ff'
MUTED = 'c8cddb'
TINT = 'b3c2ff'
DARK = '172241'


@lru_cache(None)
def rgb(value):
    return tuple(int(value[i:i+2], 16)/255 for i in (0, 2, 4))


def rounded(c, x, y, w, h, r):
    # show_text leaves a current point. Never join it to the next key.
    c.new_path()
    for i, (cx, cy) in enumerate(((x+w-r,y+r), (x+w-r,y+h-r),
                                  (x+r,y+h-r), (x+r,y+r))):
        c.arc(cx, cy, r, (i-1)*math.pi/2, i*math.pi/2)
    c.close_path()


def plate(c, x, y, w, h, r, top, bottom=None, border=None):
    rounded(c, x, y, w, h, r)
    if bottom:
        fill = cairo.LinearGradient(0, y, 0, y+h)
        fill.add_color_stop_rgb(0, *rgb(top))
        fill.add_color_stop_rgb(1, *rgb(bottom))
        c.set_source(fill)
    else:
        c.set_source_rgb(*rgb(top))
    c.fill_preserve()
    if border:
        c.set_source_rgb(*rgb(border))
        c.set_line_width(1)
        c.stroke()
    else:
        c.new_path()


def label(c, text, x, y, size, color, limit, bold=False):
    c.select_font_face('Cantarell', cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(round(size))
    a,b,w,h,*_ = c.text_extents(text)
    if w > limit:
        c.set_font_size(size * limit / w)
        a,b,w,h,*_ = c.text_extents(text)
    c.set_source_rgb(*rgb(color))
    if len(text) == 1 and text.isalpha():
        # Keep a common baseline, including letters with accents or descenders.
        _,b,_,h,*_ = c.text_extents('x' if text.islower() else 'H')
    c.move_to(round(x-a-w/2), round(y-b-h/2))
    c.show_text(text)
    c.new_path()


def icon(c, name, x, y, size, color):
    c.save()
    c.new_path()
    c.translate(x, y)
    c.scale(size/24, size/24)
    c.set_source_rgb(*rgb(color))
    c.set_line_width(1.8)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)

    def line(*points):
        c.move_to(*points[0])
        for point in points[1:]:
            c.line_to(*point)

    if name in ARROWS:
        c.rotate(ARROWS[name])
        line((-8,0),(8,0))
        line((2,-6),(8,0),(2,6))
    elif name == '⌫':
        line((-11,0),(-5,-7),(10,-7),(10,7),(-5,7),(-11,0))
        line((-1,-3),(5,3))
        line((5,-3),(-1,3))
    elif name == 'Enter':
        line((9,-6),(9,2),(-9,2))
        line((-4,-3),(-9,2),(-4,7))
    elif name == 'Shift':
        line((-9,1),(0,-8),(9,1),(4,1),(4,8),(-4,8),(-4,1),(-9,1))
    elif name == LANG:
        c.arc(0,0,9,0,2*math.pi)
        line((-9,0),(9,0))
        c.move_to(0,-9)
        c.curve_to(-6,-3,-6,3,0,9)
        c.curve_to(6,3,6,-3,0,-9)
    elif name == 'settings':
        c.arc(0,0,3,0,2*math.pi)
        c.new_sub_path()
        c.arc(0,0,7,0,2*math.pi)
        for _ in range(8):
            line((0,7),(0,9.5))
            c.rotate(math.pi/4)
    elif name == 'mini':
        line((-6,1),(6,1))
    elif name == 'restore':
        rounded(c,-10,-7,20,14,2)
        for k in (-3,0):
            for i in (-6,-2,2,6):
                line((i,k),(i+.15,k))
        line((-4,4),(4,4))
    elif name == HIDE:
        line((-6,-6),(6,6))
        line((6,-6),(-6,6))
    elif name == SPACE:
        line((-9,-2),(-9,2),(9,2),(9,-2))
    c.stroke()
    c.restore()


def metrics(w,h,panel='',opts=ctl.Options(),sw=10000,sh=10000,mini=False):
    if mini:
        return 64,50,0,0
    scale = min(1.55, max(.68, min(w/950, h/345)))
    pad = round(w*.28) if opts.pad else 0
    extra = len(ctl.panel_rows(panel))*max(34,round(46*scale))
    return min(sw,w+pad), min(sh,h+extra), pad, extra


def layout(w,h,rows,panel='',opts=ctl.Options(),pad=0,extra=0,mini=False):
    if mini:
        return [(0,0,w,h,'restore')],1
    main = w-pad
    scale = min(1.55, max(.68, min(main/950, (h-extra)/345)))
    gap = max(4, round(6*scale))
    side = round(13*scale)
    header = round(42*scale)
    bottom = round(18*scale)
    tab = max(33,round(42*scale))
    left = side+2*tab
    tool = round(tab*1.95)
    right = w-3*header-tab
    start = left+tool+2*tab
    boxes = [(w-header,0,header,header,HIDE),
             (start,0,right-start,header,MOVE),
             (w-2*bottom,h-bottom,2*bottom,bottom,RESIZE),
             (side,0,tab,header,'RU'), (side+tab,0,tab,header,'EN'),
             (left,0,tool,header,'Панель'),(left+tool,0,tab,header,'Fn'),
             (left+tool+tab,0,tab,header,'#+='),
             (right,0,tab,header,'pad'),(w-3*header,0,header,header,'settings'),
             (w-2*header,0,header,header,'mini')]

    def row_at(row,widths,x,y,span,height):
        pos = 0
        pitch = (span+gap)/sum(widths)
        for key,units in zip(row,widths,strict=True):
            left = round(x+pos*pitch)
            pos += units
            boxes.append((left,y,round(x+pos*pitch)-left-gap,height,key))

    tools = ctl.panel_rows(panel)
    for i, row in enumerate(tools):
        step = extra/len(tools)
        row_at(row,[1]*len(row),side,header+round(i*step),w-2*side,round(step)-gap)
    step = (h-header-extra-bottom+gap)/5
    for i,(row,widths) in enumerate(zip(rows,UNITS,strict=True)):
        y = round(header+extra+i*step)
        height = round(header+extra+(i+1)*step)-y-gap
        row_at(row,widths,side,y,main-2*side,height)
    if pad:
        for i,row in enumerate(ctl.PAD):
            y = round(header+extra+i*step)
            height = round(header+extra+(i+1)*step)-y-gap
            row_at(row,[2,1,1] if i==4 else [1]*4,main,y,pad-side,height)
    return boxes, scale


HEADER = 11


def draw(c,w,h,rows,ru,mods,hover=None,pressed=None,*,panel='',opts=ctl.Options(),
         pad=0,extra=0,mini=False,locked=(),secondary=None):
    boxes, scale = layout(w,h,rows,panel,opts,pad,extra,mini)
    c.save()
    c.set_operator(cairo.OPERATOR_CLEAR)
    c.paint()
    c.set_operator(cairo.OPERATOR_OVER)
    plate(c,.5,.5,w-1,h-1,16*scale,'222530','171a23','505462')
    if mini:
        icon(c,'restore',w/2,h/2,36,INK if hover==0 else TINT)
        c.restore()
        return boxes
    captions = ctl.captions(opts)
    bar = boxes[0][2]
    cy = bar/2
    x,_,tab,_,_ = boxes[3]
    plate(c,x,bar*.17,tab*2,bar*.66,bar*.22,'141821')
    for index in (3,4):
        x,_,tab,_,lang = boxes[index]
        selected = lang == ('RU' if ru else 'EN')
        if selected or hover == index:
            plate(c,x+1,bar*.17+1,tab-2,bar*.66-2,bar*.20,
                  TINT if selected else '40495e')
        label(c,lang,x+tab/2,cy,max(11,13*scale),DARK if selected else MUTED,tab-6,True)
    grip = TINT if hover==1 or pressed==1 else '707789'
    mid = boxes[1][0]+boxes[1][2]/2
    if opts.fixed:
        label(c,captions['locked'],mid,cy,12*scale,TINT,boxes[1][2]-4)
    else:
        plate(c,mid-22*scale,cy-2,44*scale,4,2,grip)
    for i in (0, *range(5,HEADER)):
        x,_,width,_,action = boxes[i]
        chosen = action==panel or (action=='pad' and opts.pad)
        cx = x+width/2
        if chosen or i in (hover,pressed):
            plate(c,x+2,bar*.16,width-4,bar*.68,bar*.20,
                  '465580' if chosen else '393f50')
        ink = INK if chosen or hover==i else MUTED
        if action in ('settings',HIDE,'mini'):
            icon(c,action,cx,cy,max(17,21*scale),ink)
        else:
            title = '123' if action=='pad' else action
            if action=='Панель':
                title = captions[action]
                cx -= 5*scale
                c.set_line_width(1.5)
                c.set_source_rgb(*rgb(ink))
                d = -2 if chosen else 2
                c.move_to(x+width-14*scale,cy-d/2)
                c.rel_line_to(3*scale,d)
                c.rel_line_to(3*scale,-d)
                c.stroke()
            label(c,title,cx,cy,max(11,14*scale),ink,width-(21 if action=='Панель' else 6)*scale,True)
        if opts.terminal and action=='Панель':
            c.set_source_rgb(.55,.95,.8)
            c.arc(x+width-5,bar*.20,3,0,2*math.pi)
            c.fill()
    for offset in (0,4*scale,8*scale):
        c.set_source_rgb(*rgb(TINT if hover==2 else '818799'))
        c.set_line_width(1.8*scale)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(w-8*scale-offset,h-13*scale)
        c.line_to(w-15*scale-offset,h-6*scale)
        c.stroke()

    first = HEADER + sum(map(len,ctl.panel_rows(panel)))
    alt = [k for row in secondary for k in row] if secondary else []
    selected = {opts.dock or 'free'} | {k for k in ('fixed','terminal','secondary') if getattr(opts,k)}
    for index,(x,y,kw,kh,key) in enumerate(boxes[HEADER:],HEADER):
        disabled = opts.terminal and key in ctl.ACTIONS and ctl.shortcut(key,True) is None
        down = pressed==index and not disabled
        active = key in mods or key in selected
        if key=='Enter' or active:
            top,base,border,ink = 'b9c9ff','9cb2fa','ced8ff',DARK
        elif key==LANG:
            top,base,border,ink = '364364','2e3958','536388','dae3ff'
        elif key in ARROWS or key=='⌫' or (len(key)>1 and key!=SPACE):
            top,base,border,ink = '313643','2b303c','414754','e0e4ef'
        else:
            top,base,border,ink = '464c5a','3b414f','555c6a',INK
        if down:
            top,base,border,ink = '849cef','8095e8','bccbff',DARK
        elif hover==index:
            top,base,border,ink = ('ccdaff','beceff','e4eaff',DARK) if ink==DARK else (
                '59647d','485571','91a3de',INK)
        r = 8*scale
        depth = round(2*scale)
        plate(c,x,y+depth,kw,kh-depth+1,r,'10121a')
        y += depth if down else 0
        kh -= depth
        plate(c,x+.5,y+.5,kw-1,kh-1,r,top,base,border)
        cx,cy = x+kw/2,y+kh/2
        unit = min(kw,kh,63*scale)
        if key in locked:
            plate(c,x+kw*.34,y+kh-5,kw*.32,2,1,DARK)
        if index < first and len(key)>1:
            label(c,captions.get(key,key),cx,cy,min(max(11,14*scale),kh*.6),ink,kw*.9,True)
        elif key=='Enter' and kw < unit*1.6:
            icon(c,key,cx,cy,unit*.52,ink)
        elif key in ARROWS or key in ('⌫',SPACE):
            icon(c,key,cx,cy,unit*.42,ink if key!=SPACE else MUTED)
        elif key in (LANG,'Enter','Shift'):
            title = ('RU' if ru else 'EN') if key==LANG else key
            icon(c,key,cx-unit*(.39 if key==LANG else .44),cy,unit*.35,ink)
            label(c,title,cx+unit*.21,cy,unit*.29,ink,kw*.56,True)
        elif len(key)>1:
            label(c,key,cx,cy,unit*.30,ink,kw*.8,True)
            if key=='Caps':
                c.set_source_rgb(*rgb(DARK if active else '747b8a'))
                c.arc(x+kw*.15,cy,2.5*scale,0,2*math.pi)
                c.fill()
        else:
            shown = key.upper() if 'Caps' in mods else key
            hint = alt[index-first] if 0 <= index-first < len(alt) else key
            if hint != key and (hint.isalpha() or key.isalpha()):
                label(c,hint,x+kw*.79,y+kh*.24,max(9,unit*.24),TINT,kw*.33,True)
                cx,cy = x+kw*.4,y+kh*.59
            label(c,shown,cx,cy,unit*.42,ink,kw*.8)
    c.restore()
    return boxes
