"""PiKeys panel state, persisted options and shortcut mappings."""
from dataclasses import dataclass, fields, replace

LAYERS = ('Панель', 'Fn', '#+=', 'settings')
FKEYS = [f'F{i}' for i in range(1,13)]
NAV = ['Home','End','PgUp','PgDn','Ins','PrtSc']
SYMBOLS = [list('~!@#$%^&*_+=|№'), list('()[]{}<>/\\:;"\'')]
MODS = ('Ctrl','Alt','Shift','Win')
ACTIONS = {'Вставить':'v','Копировать':'c','Вырезать':'x','Выделить всё':'a',
           'Отмена':'z','Повтор':'y'}
PAD = [['/','*','-','⌫'], ['7','8','9','+'], ['4','5','6','='],
       ['1','2','3',','], ['0','.','Enter']]
RATES = (120,75,45)
DELAYS = (350,550,800)
ALPHAS = (100,90,80,70,60)


@dataclass(frozen=True)
class Options:
    language: str = "en"
    opacity: int = 100
    interval: int = 75
    delay: int = 550
    terminal: bool = False
    fixed: bool = False
    secondary: bool = False
    pad: bool = False
    dock: str = ''

    @classmethod
    def load(cls, data):
        values = {}
        choices = dict(language=('en','ru'), opacity=ALPHAS, interval=RATES, delay=DELAYS,
                       dock=('', 'left', 'right', 'top', 'bottom'))
        for field in fields(cls):
            value = data.get(field.name)
            if type(value) is type(field.default) and value in choices.get(field.name,(False,True)):
                values[field.name] = value
        return cls(**values)

    def toggle(self, key):
        if key == 'language':
            return replace(self,language='ru' if self.language=='en' else 'en')
        for name, choices in [('opacity',ALPHAS),('interval',RATES),('delay',DELAYS)]:
            if key == name:
                i = choices.index(getattr(self,name))
                return replace(self,**{name: choices[(i+1)%len(choices)]})
        if key in ('terminal','secondary','fixed','pad'):
            return replace(self,**{key:not getattr(self,key)})
        if key in ('left','right','top','bottom','free'):
            return replace(self,dock='' if key=='free' or self.dock==key else key)
        raise ValueError(key)


def panel_rows(panel):
    if panel == 'Панель':
        return [list(ACTIONS), ['terminal','open','Win','reset']]
    if panel == 'Fn':
        return [FKEYS, ['Win','Super',*NAV,'reset']]
    if panel == '#+=':
        return SYMBOLS
    if panel == 'settings':
        return [['opacity','interval','delay'],['language','secondary','fixed','standard'],
                ['free','left','top','bottom','right']]
    return []


def captions(o):
    if o.language == 'en':
        rate = ('Slow','Normal','Fast')[RATES.index(o.interval)]
        return {
            'Панель':'Tools', 'locked':'Locked', 'language':'Language: English',
            'Вставить':'Paste', 'Копировать':'Copy', 'Вырезать':'Cut',
            'Выделить всё':'Select all', 'Отмена':'Undo', 'Повтор':'Redo',
            'Super':'Start', 'open':'Open terminal', 'terminal':'Terminal mode',
            'reset':'Reset keys', 'opacity':f'Opacity {o.opacity}%',
            'interval':f'Repeat · {rate}', 'delay':f'Delay {o.delay} ms',
            'fixed':'Lock position', 'standard':'Size 900 × 300',
            'secondary':'Dual labels', 'free':'Free', 'top':'Top',
            'bottom':'Bottom', 'left':'Left', 'right':'Right',
        }
    rate = ('медленно','средне','быстро')[RATES.index(o.interval)]
    return {'Панель':'Панель','locked':'Закреплено','language':'Язык: Русский',
            'Super':'Пуск','open':'Открыть терминал', 'terminal':'Режим терминала', 'reset':'Сброс клавиш',
            'opacity':f'Непрозрачность {o.opacity}%', 'interval':f'Повтор · {rate}',
            'delay':f'Задержка {o.delay} мс','fixed':'Блокировка окна',
            'standard':'Размер 900 × 300','secondary':'Второй алфавит',
            'free':'Свободно','top':'Сверху','bottom':'Снизу','left':'Слева','right':'Справа'}


def shortcut(key, terminal):
    if terminal and key in ('Вставить','Копировать'):
        return ACTIONS[key], {'Ctrl','Shift'}
    if terminal and key in ACTIONS:
        return None  # Ctrl+Z, Ctrl+A, etc. have other meanings in a shell.
    return ACTIONS[key], {'Ctrl'}
