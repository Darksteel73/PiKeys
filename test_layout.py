"""Off-screen rendering checks. No input is sent to the desktop."""
import unittest
from itertools import product

import cairo

import appearance as ui
import controls as ctl
from keys import rows


class LayoutTest(unittest.TestCase):
    def test_bounds(self):
        for units in ui.UNITS:
            self.assertAlmostEqual(sum(units), ui.PITCH)
        for size, ru, shift in product([(520,200), (680,255), (900,300),
                                       (1165,469), (520,500), (1600,220)],
                                      [False,True], [False,True]):
            with self.subTest(size=size, ru=ru, shift=shift):
                w,h = size
                surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w,h)
                c = cairo.Context(surface)
                boxes = ui.draw(c,w,h,rows(ru,shift),ru,{'Shift'} if shift else set())
                self.assertEqual(len(boxes), ui.HEADER + sum(len(row) for row in rows(ru,shift)))
                for i,(x,y,width,height,key) in enumerate(boxes):
                    self.assertTrue(0 <= x < x+width <= w, key)
                    self.assertTrue(0 <= y < y+height <= h, key)
                    for a,b,u,v,other in boxes[:i]:
                        self.assertTrue(x+width<=a or a+u<=x or y+height<=b or b+v<=y,
                                        (key,other))
                # Nothing from a label may cross the gap between the top two rows.
                stride = surface.get_stride()
                y = boxes[ui.HEADER][1] + boxes[ui.HEADER][3] + 1
                line = bytes(surface.get_data()[y*stride:(y+1)*stride])
                self.assertEqual(len(set(line[i:i+4] for i in range(12*4,(w-12)*4,4))),1)

    def test_panels(self):
        for size, panel, pad in product([(520,200),(780,306),(1165,469),(1920,1044)],
                                        ('',*ctl.LAYERS), (True,False)):
            with self.subTest(size=size,panel=panel,pad=pad):
                opts = ctl.Options(pad=pad, secondary=True, terminal=True)
                w,h,num,extra = ui.metrics(*size,panel,opts,1920,1044)
                surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,w,h)
                c = cairo.Context(surface)
                boxes = ui.draw(c,w,h,rows(True,False),True,{'Ctrl'},panel=panel,
                                opts=opts,pad=num,extra=extra,locked={'Ctrl'},
                                secondary=rows(False,False))
                for i,(x,y,width,height,key) in enumerate(boxes):
                    self.assertTrue(0 <= x < x+width <= w,key)
                    self.assertTrue(0 <= y < y+height <= h,key)
                    for a,b,u,v,other in boxes[:i]:
                        self.assertTrue(x+width<=a or a+u<=x or y+height<=b or b+v<=y,
                                        (key,other))

    def test_english_captions(self):
        for rate in ctl.RATES:
            opts = ctl.Options.load({'interval':rate})
            self.assertEqual(opts.language, 'en')
            titles = ctl.captions(opts)
            self.assertEqual(titles['Панель'], 'Tools')
            for panel in ctl.LAYERS:
                for row in ctl.panel_rows(panel):
                    for key in row:
                        self.assertNotRegex(titles.get(key,key), '[А-Яа-яЁё]')
            self.assertNotRegex(' '.join(titles.values()), '[А-Яа-яЁё]')

    def test_no_path_from_previous_label(self):
        c = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 200,100))
        c.move_to(1,1)
        ui.rounded(c,100,20,50,45,6)
        self.assertEqual(c.path_extents(),(100,20,150,65))


if __name__ == '__main__':
    unittest.main()
