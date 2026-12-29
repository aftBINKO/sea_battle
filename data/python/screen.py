"""Общий каркас экрана: один кадр и всё, что в нём повторялось.

Каждый экран крутил свой `while True` с одинаковым началом и концом:
проверить, не растянули ли окно, разобрать события, отрисоваться, показать
кадр. Одинаковой была и обработка выхода — крестик в углу, Esc и закрытие
окна. Отличается у экранов только середина, её они и доопределяют.
"""
import math
import os

import pygame

from .window import HELP_OPENED, OVERLAY_RETURNED, terminate, present, get_events, design_size, mouse_spot, help_shown, \
    gamepad_connected, help_tab, key_event, mark_help_seen, scroll_rate, set_help_tabs
from .assets import get_sound, play_sound
from .place import MAC_RIGHT_CLICK, key_names, on_mac
from .draw import close_mark, contrast, draw_key_help, put_sprite, Button, Glide, Glow, \
    HIGHLIGHT, HELP_FOOT

CLICK = os.path.join("data", os.path.join("sound", "click.ogg"))

#: Клавиши, закрывающие экран
CLOSE_KEYS = (pygame.K_ESCAPE,)

#: Боковая кнопка мыши «назад». Закрывает экран, который закрывается по Esc,
#: — и только: из игры она не выводит. Главное меню по Esc не закрывается, а
#: выходит из игры, поэтому там она не делает ничего.
#:
#: Нарочно не превращаем её в Esc: меню не отличило бы одно от другого, и
#: игра закрывалась бы боковой кнопкой
BACK_BUTTON = pygame.BUTTON_X1

#: Сколько ждём второго нажатия, когда уход переспрашивают, мс: выход из
#: игры на главном меню и уход из настроек с неприменёнными правками. Число
#: одно на оба, чтобы и привычка была одна
AGAIN_WAIT = 3000

#: Клавиши, которые повторяются, пока их держат: стрелки и листание
#: страницами. Держат их именно ради повтора — листать список по одному
#: нажатию на строку никто не станет.
#:
#: Список закрытый нарочно, а не «повторять всё подряд»: удержанный Enter
#: жал бы кнопку без остановки — а это и «Применить», и «Начать новую игру», —
#: а удержанный Esc закрыл бы разом и экран, и тот, что под ним.
REPEAT_KEYS = (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT,
               pygame.K_PAGEUP, pygame.K_PAGEDOWN)

#: Сколько держать до первого повтора и как часто повторять потом — в
#: миллисекундах. Числа привычные: примерно так ведут себя списки в системе.
#: Пауза перед первым повтором нужна, чтобы одиночное нажатие не превращалось
#: в два.
REPEAT_DELAY = 400
REPEAT_RATE = 55

#: Самый долгий кадр, который засчитывают повтору и правому стику, мс. Часы
#: экрана первым тиком меряют время с их создания, а экран достижений заводят
#: ещё до входа в меню и открывают тем же объектом после титулов: первый кадр
#: «длился» бы всё время, что игрок провёл в другом месте, и наклонённый стик
#: одним махом уносил бы текст в самый конец
LONGEST_FRAME = 100

#: Крестик отмеряется от правого верхнего угла холста и стоит там на всех
#: экранах. Расстановка и бой держали его выше и правее — из экрана в экран
#: он прыгал, и мимо него промахивались.
CLOSE_OFFSET = (100, 50)


def tab_step(event):
    """Куда Tab листает разделы: вперёд, а с Shift — назад, как везде"""
    return -1 if getattr(event, "mod", 0) & pygame.KMOD_SHIFT else 1


#: Клавиши подсказки и кнопки геймпада, которые их жмут, — обратное к
#: window.GAMEPAD. None — у клавиши кнопки нет, и в подсказке для геймпада
#: её нет тоже. Стороны остаются сторонами: их жмут крестовиной
GAMEPAD_WORDS = {"Стрелки": "Крестовина", "Enter": "A", "Esc": "B", "пробел": "X",
                 "Пробел": "X", "Backspace": "Y", "Tab": "RB", "Shift+Tab": "LB",
                 "F1": "Start", "Esc дважды": "B дважды", "PgUp": "LT", "PgDn": "RT"}
DIRECTIONS = ("вверх", "вниз", "влево", "вправо")


#: Нижняя строка подсказки с вкладками: как листать их и что её закрывает —
#: словами той страницы, на которой стоят
#: Насколько проявилась подсказка по клавишам: единица — видна вся, ноль —
#: не видна. Одна на всю игру, как и сама подсказка
HELP_FADE = Glide(0)

HELP_FOOT_PAD = "LB, RB — вкладки, любая другая кнопка — закрыть"
HELP_FOOT_KEYS = "Tab или клик — вкладки, любая другая клавиша — закрыть"


def back_key():
    """Чем уходят назад — для надписей «нажми … ещё раз». С геймпадом это
    и Esc, и B: надпись не знает, чем играют в эту секунду, и назовёт обе"""
    return "Esc или B" if gamepad_connected() else "Esc"


def gamepad_rows(rows):
    """Подсказка по клавишам, переведённая на кнопки геймпада.

    Переводим, а не держим второй список на каждом экране: тогда новая
    клавиша экрана не разойдётся с подсказкой для геймпада. Строка, где ни
    одной клавише нет кнопки, — R, Q, PgUp, F11, правая кнопка мыши, —
    уходит целиком; где есть хоть одна — остаётся с ней одной.
    """
    shown = []
    for keys, what in rows:
        joiner = " или " if " или " in keys else ", "
        words = keys.split(joiner)

        sides = [word.lower() for word in words if word.lower() in DIRECTIONS]
        buttons = [GAMEPAD_WORDS[word] for word in words if word in GAMEPAD_WORDS]
        if sides:
            buttons.insert(0, "Крестовина " + ", ".join(sides))

        if buttons:
            shown.append((joiner.join(buttons), what))

    # Стик — те же стороны, что и крестовина; скажем об этом, где они есть
    if any(keys.startswith("Крестовина") for keys, _what in shown):
        shown.insert(next((index for index, (keys, _what) in enumerate(shown)
                           if not keys.startswith("Крестовина")), len(shown)),
                     ("Левый стик", "то же, что крестовина"))

    return shown


def click_with(sound):
    """Щёлкнуть тем, что дали: готовым звуком или файлом по пути.

    Экраны держат щелчки по-разному — у каркаса это Sound из кэша, у
    расстановки и боя путь к ogg, — а звонить в них приходится из одного
    места. Разбираться, что именно дали, лучше здесь, чем на каждом вызове.

    None — молчим: так говорят «нажатие ни к чему не приведёт».
    """
    if sound is None:
        return

    play_sound(sound) if isinstance(sound, str) else sound.play()


class HeldQuiet:
    """Щелчок, который молчит, пока стрелку держат.

    Первое нажатие слышно, повторы — нет: щелчок на каждый шаг удержания
    складывается сам с собой и превращается в треск. Ровно поэтому молчит и
    колесо мыши, где зубцы идут так же часто.

    Обёртка, а не проверка на местах: щёлкают полтора десятка мест в пяти
    экранах, и каждому пришлось бы объяснять, откуда пришло событие.
    """

    def __init__(self, sound, owner):
        self.sound, self.owner = sound, owner

    def play(self):
        if not self.owner.repeating:
            self.sound.play()

    def __getattr__(self, name):
        return getattr(self.sound, name)


class Screen:
    """Экран с крестиком в углу.

    Наследник задаёт `build` (собрать то, что зависит от размера), `paint`
    (нарисовать кадр) и по надобности `handle` (свои события). Возвращает
    из `menu` то, что положит в `self.outcome`.
    """

    #: Цвет крестика; None — крестика у экрана нет, как на экране завершения
    #: партии. Прежде это была картинка, и под тёмную тему лежала вторая.
    close_colour = (255, 255, 255)

    #: Какие клавиши закрывают экран
    close_keys = CLOSE_KEYS

    #: Откуда отмеряется крестик. Одинаково у всех экранов: прежде
    #: расстановка и бой держали свой, и от экрана к экрану он прыгал
    close_offset = CLOSE_OFFSET

    #: Клавиши экрана для подсказки по F1: пары «клавиши — что делают».
    #: Общее для всех — Esc, F11, F1 — дописывает key_help сам
    KEYS_HELP = ()

    #: Что делает Esc — для той же подсказки. Где он переспрашивает или
    #: сперва кладёт корабль, экран говорит это своими словами
    ESC_HELP = "назад"

    #: Листает ли правый стик этот экран. Только списки: стик шлёт стрелки
    #: вверх и вниз, а на поле боя или в меню они водят прицел и карусель
    STICK_SCROLLS = False

    def __init__(self, screen, fps):
        self.screen = screen
        self.fps = fps
        self.size = design_size()
        self.clock = pygame.time.Clock()

        #: Удерживаемая клавиша прокрутки и сколько её уже держат. Пока
        #: держат — событие повторяется само, как в списках системы.
        self.held = None
        self.held_for = 0

        #: Разбирается ли сейчас повтор удержания. По нему молчит щелчок.
        self.repeating = False

        #: Сколько строк правый стик набрал, но ещё не пролистал, — доля
        #: строки со знаком. None — стик в покое: первая строка тронутого
        #: стика идёт сразу, как у нажатой стрелки
        self.stick_rest = None

        #: Место, на котором сейчас держат мышь. Кнопки срабатывают по
        #: отпусканию, и заряженное нажатием место ждёт здесь, пока мышь не
        #: отпустят: отпустили на нём же — сработало, увели — передумали.
        self.armed = None

        # Звук держим объектом: раньше каждый экран заводил свой, а иные
        # читали ogg заново на каждый клик. Из кэша — там ему заодно ставят
        # общую громкость игры
        self.sound = HeldQuiet(get_sound(CLICK), self)

        self.sprites = pygame.sprite.Group()
        self.close_button = None
        self.close_hover = False

        #: Насколько разгорелась подсветка крестика и каким он нарисован
        #: сейчас. Перерисовываем его только на смену цвета: картинка
        #: собирается заново, а в покое цвет не меняется вовсе
        self.close_glow = Glow()
        self.close_shade = None

        if self.close_colour is not None:
            self.close_button = pygame.sprite.Sprite()
            self.close_button.image = close_mark(self.close_colour)
            self.close_button.rect = self.close_button.image.get_rect()
            self.sprites.add(self.close_button)
            self.place_close()

        #: Что вернуть из menu и пора ли выходить. Имя не result: у
        #: расстановки так называется метод, отдающий поле бою.
        self.outcome = None
        self.done = False

    def key_help(self):
        """Подсказка по F1: клавиши экрана и общие для всей игры.

        Esc пишем только там, где он закрывает экран: на главном меню он
        выходит из игры, и там экран говорит об этом сам
        """
        rows = list(self.KEYS_HELP)
        if any("Стрелки" in keys or "Влево" in keys or "Вверх" in keys
               for keys, _what in rows):
            rows.append(("WASD", "то же, что стрелки"))
        if pygame.K_ESCAPE in self.close_keys:
            rows.append(("Esc, «назад» мыши", self.ESC_HELP))

        return rows + [("F11", "полный экран или окно"),
                       ("F1", "эта подсказка")]

    def help_pages(self):
        """Страницы подсказки: название, строки и чем её закрыть.

        С геймпадом их две — та же подсказка его кнопками и клавиатурой с
        мышью: кто держит геймпад, читает первую, а вторая не пропадает, если
        он лежит рядом, а играют клавиатурой
        """
        named = rows = self.key_help()

        # Геймпаду переводим исходные названия: по ним он ищет свои кнопки
        if on_mac():
            named = [(key_names(keys), key_names(what)) for keys, what in rows]
            last = max((index for index, (keys, _what) in enumerate(rows)
                        if "равая кнопка" in keys), default=None)
            if last is not None:
                named.insert(last + 1, MAC_RIGHT_CLICK)

        if not gamepad_connected():
            return [("Клавиши", named, HELP_FOOT)]

        # Правый стик клавишей не притворяется, и перевод с клавиатуры его не
        # найдёт — строку о нём дописываем геймпаду сами
        # Встаёт последней из строк экрана — перед общими B и Start
        pad = gamepad_rows(rows)
        if self.STICK_SCROLLS:
            common = next((index for index, (keys, _what) in enumerate(pad)
                           if keys in ("B", "Start")), len(pad))
            pad.insert(common, ("Правый стик", "листать плавно"))

        return [("Геймпад", pad, HELP_FOOT_PAD),
                ("Клавиатура и мышь", named, HELP_FOOT_KEYS)]

    def light_close(self, position):
        """Запомнить, стоит ли мышь на крестике"""
        if self.close_button is not None:
            self.close_hover = bool(self.close_button.rect.collidepoint(position))

    def own_buttons(self):
        """Кнопки экрана — все, какие он держит в своих полях.

        Спрашиваем поля, а не список, который экран ведёт руками: кнопок в
        игре полтора десятка, они лежат где придётся — карусель держит их
        списком, титулы ключами словаря, — и забудь кто-то дописать новую
        в такой список, она одна на экране осталась бы мигать.

        Одну и ту же кнопку отдаём один раз: экраны держат их и полем, и
        строкой рядом — «Восстановить настройки» лежит в двух местах сразу,
        — а кнопка, подвинутая дважды за кадр, наливалась бы вдвое быстрее
        соседней.
        """
        seen = {}
        for value in list(vars(self).values()):
            found = ()
            if isinstance(value, Button):
                found = (value,)
            elif isinstance(value, dict):
                found = [item for pair in value.items() for item in pair
                         if isinstance(item, Button)]
            elif isinstance(value, (list, tuple, set)):
                found = [item for item in value if isinstance(item, Button)]

            seen.update((id(button), button) for button in found)

        return seen.values()

    @staticmethod
    def spot_hit(spot, position):
        """Попадает ли точка в место: кнопку, спрайт или прямоугольник.

        Кнопку спрашиваем её же способом: погашенная мышь не ловит. Экран
        может дать вместо кнопки её прямоугольник — тогда попадание считают
        без оглядки на то, зажжена она или нет. Так сделано у «Применить»:
        она гаснет только на вид, а вхолостую нажатие отсекает сам confirm.
        """
        if isinstance(spot, Button):
            return spot.hit(position)

        rect = getattr(spot, "rect", spot)

        return bool(rect.collidepoint(position))

    def clicked(self, event, spot, sound=None, button=1):
        """Сработало ли нажатие на этом месте. Считаем по отпусканию мыши.

        Нажатие только заряжает место и щёлкает — ответ слышен сразу, как и
        раньше, — а само действие проходит, когда мышь отпустят там же, где
        нажали. Уведя её с кнопки, нажатие берут назад: так ведут себя
        кнопки везде, и промах по «Начать новую игру» перестал быть
        приговором.

        Звук даёт зовущий, и даёт его только тогда, когда нажатие правда к
        чему-то приведёт: щелчок означает, что что-то произошло. Тем же
        правилом молчит упор у стрелок и закрытая кнопка карусели.

        Стрелки, которые листают, пока их держат, сюда не идут: они и
        должны работать нажатием, иначе повтор нечему было бы начинать.
        """
        if event.type not in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) \
                or event.button != button:
            return False

        if not self.spot_hit(spot, event.pos):
            return False

        if event.type == pygame.MOUSEBUTTONDOWN:
            self.armed = spot
            click_with(sound)
            return False

        # Сверяем сам объект, а не его вид: экран мог пересобраться прямо
        # под держащей мышью — растянули окно, сменилась вкладка, — и
        # начатое нажатие относится к местам, которых уже нет
        return self.armed is spot

    def follow_pointer(self):
        """Спросить указатель самим — экран только что открыли.

        Пока экран был закрыт, мышь могла уйти, а событий о том никто не
        пришлёт: экран открылся бы с подсветкой там, где указателя давно
        нет. Тем же способом поле расстановки узнаёт свою клетку после
        растягивания окна.

        Событие делаем сами, а не заводим отдельный путь: подсветку каждый
        экран считает по-своему, и второй такой счёт разошёлся бы с первым.
        """
        spot = mouse_spot()
        self.light_close(spot)
        self.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=spot,
                                       rel=(0, 0), buttons=(0, 0, 0)))

    def move_lit(self, passed):
        """Подвинуть за это время всё, что на экране движется само.

        Зовётся раз в кадр после разбора событий и до отрисовки. После, а не
        до: и подсветка, и прокрутка идут за тем, что игрок только что
        сделал, — двигай мы их раньше событий, кадр отставал бы на один.

        Экраны доопределяют её и зовут отсюда своё: списки, переезды
        значений, флот, отметки выстрелов.
        """
        self.move_close(passed)

        # Подсказка по клавишам проявляется и гаснет, а не встаёт разом
        HELP_FADE.step(1 if help_shown() else 0, passed)

        for button in self.own_buttons():
            button.move(passed)

    def move_close(self, passed):
        """Разжечь или погасить крестик за это время — раз в кадр.

        Жёлтый он потому же, почему вкладки и стрелки, и разгорается тем же
        переездом: вспыхивай он разом посреди плавного экрана — было бы
        видно, что подсветка тут двух сортов.
        """
        if self.close_button is None:
            return

        self.close_glow.step({"close"} if self.close_hover else set(), passed)

        # Подложку ведём той же долей, что и сам крестик: считанная по его
        # цвету, она переключалась с белой на чёрную одним кадром
        share = self.close_glow.share("close")
        shade = self.close_glow.colour("close", self.close_colour, HIGHLIGHT)
        plate = tuple(round(was + (up - was) * share) for was, up
                      in zip(contrast(self.close_colour), contrast(HIGHLIGHT)))

        if (shade, plate) != self.close_shade:
            self.close_shade = (shade, plate)
            self.close_button.image = close_mark(shade, plate=plate)

    def place_close(self):
        """Крестик прижат к правому верхнему углу"""
        if self.close_button is not None:
            put_sprite(self.close_button, self.size[0] - self.close_offset[0],
                       self.close_offset[1])

    # --- то, что доопределяют экраны -------------------------------------

    def build(self):
        """Собрать заново всё, что зависит от размера холста"""

    def repeat_spots(self):
        """Что на экране повторяется, пока держат мышью.

        По умолчанию — ничего: повторять всякое нажатие нельзя, под мышью
        может оказаться «Применить» или «Начать новую игру». Экран называет
        сам, какие стрелки для этого годятся.
        """
        return ()

    def hold(self, event):
        """Держат ли стрелку — клавишу или экранную, — или уже отпустили.

        Сам повтор сюда не пускаем: он приходит тем же событием, и отсчёт
        начинался бы заново с каждым разом — стрелка листала бы не раз в
        полсотни миллисекунд, а раз в паузу перед первым повтором.
        """
        if getattr(event, "repeat", False):
            return

        if event.type == pygame.KEYDOWN and event.key in REPEAT_KEYS:
            self.held, self.held_for = event, 0

        elif event.type == pygame.KEYUP and self.held is not None \
                and getattr(self.held, "key", None) == event.key:
            self.held = None

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                and any(spot.collidepoint(event.pos)
                        for spot in self.repeat_spots()):
            self.held, self.held_for = event, 0

        elif event.type == pygame.MOUSEBUTTONUP and self.held is not None \
                and self.held.type == pygame.MOUSEBUTTONDOWN:
            self.held = None

    def repeated(self):
        """События, которые набежали от удержанной клавиши за этот кадр.

        Отдаём то же самое событие, что пришло от нажатия: экраны разбирают
        его как обычно и о повторе ничего не знают.
        """
        if self.held is None:
            return []

        was = self.held_for
        self.held_for += min(self.clock.get_time(), LONGEST_FRAME)
        if self.held_for < REPEAT_DELAY:
            return []

        # Сколько повторов уложилось в этот кадр: при низкой частоте кадров
        # их бывает больше одного, и терять их нельзя — иначе список поедет
        # тем медленнее, чем реже кадры
        since = max(was, REPEAT_DELAY) - REPEAT_DELAY
        now = self.held_for - REPEAT_DELAY

        again = pygame.event.Event(self.held.type,
                                   dict(self.held.dict, repeat=True))

        return [again] * (int(now // REPEAT_RATE) - int(since // REPEAT_RATE))

    def stick_scrolled(self):
        """Стрелки вверх или вниз, которые набежали от правого стика за кадр.

        Приходят повтором: экран листает ими как удержанной стрелкой — молча,
        без щелчка на каждую строку. Экран, который правым стиком не листают,
        не получает ничего
        """
        rate = scroll_rate() if self.STICK_SCROLLS else 0
        if not rate:
            self.stick_rest = None
            return []

        # Стик только тронули — первая строка сразу, как от нажатой стрелки
        if self.stick_rest is None:
            self.stick_rest = math.copysign(1, rate)
        self.stick_rest += rate * min(self.clock.get_time(), LONGEST_FRAME) / 1000

        steps = int(self.stick_rest)
        self.stick_rest -= steps

        key = pygame.K_DOWN if steps > 0 else pygame.K_UP
        again = pygame.event.Event(pygame.KEYDOWN,
                                   dict(key_event(pygame.KEYDOWN, key).dict, repeat=True))
        return [again] * abs(steps)

    def handle(self, event):
        """Разобрать событие, до которого каркасу дела нет"""

    def close(self, outcome=None):
        """Закрыть экран изнутри handle, вернув outcome"""
        self.outcome = outcome
        self.done = True

    def paint(self):
        """Нарисовать кадр.

        Спрайты каркас сам не рисует: у экранов они шли то под текстом, то
        поверх него, и рисуй их каркас в одном месте — где-нибудь порядок
        бы поехал. Экран зовёт `self.sprites.draw(self.screen)` там, где ему
        надо.
        """
        raise NotImplementedError

    # --- каркас ----------------------------------------------------------

    def close_sound(self):
        """Чем крестик отвечает на нажатие; им же выходят с клавиши.

        У расстановки это свой щелчок, у боя и завершения — подтверждение:
        уйти оттуда решают, а не щёлкают мимоходом.
        """
        return self.sound

    def closes(self, event):
        """Закрывает ли экран это событие: крестик, клавиша выхода или «назад»"""
        if self.close_button is not None and self.clicked(
                event, self.close_button, sound=self.close_sound()):
            return True

        if self.backs(event):
            return pygame.K_ESCAPE in self.close_keys

        return event.type == pygame.KEYDOWN and event.key in self.close_keys

    @staticmethod
    def backs(event):
        """Нажата ли боковая кнопка мыши «назад»"""
        return event.type == pygame.MOUSEBUTTONDOWN and event.button == BACK_BUTTON

    def on_close(self, event):
        """Что сделать перед выходом.

        Крестик к этому времени уже прозвучал: щёлкает он на нажатии, а
        закрывает по отпусканию. Здесь остаётся выход с клавиши и боковой
        кнопкой «назад» — они звучат одинаково, — и то, что экраны делают
        уходя: расстановка помечает, что флот бросили.
        """
        if event.type == pygame.KEYDOWN or self.backs(event):
            click_with(self.close_sound())

    def on_quit(self):
        """Что сделать перед закрытием окна."""

    def frame_events(self, events):
        """События одного кадра перед повторами от удержания."""
        return events

    def menu(self):
        """Крутить экран, пока его не закроют; вернуть self.outcome.

        Имя досталось от экранов, которые каркас заменил: их точка входа
        всегда называлась menu(), и зовут её из десятка мест.
        """
        # Экран открывают повторно тем же объектом — настройки живут весь
        # заход в них и открываются после каждого возврата из подменю. Не
        # сбросив исход прошлого закрытия, второй заход возвращал его сразу,
        # не дожидаясь ни одного события: из титров нельзя было выйти назад
        # в настройки, они открывались снова и снова.
        self.outcome = None
        self.done = False

        # Тем же объектом открывают и второй раз: заряженное место с
        # прошлого захода сработало бы от первого же отпускания мыши
        self.armed = None

        # Отпускание стрелки могло прийти на другом экране.
        self.held = None
        self.held_for = 0
        self.stick_rest = None

        self.build()
        self.follow_pointer()

        while True:
            # Под подсказкой по клавишам зажатая стрелка не листает: экран
            # за ней не виден, и уехал бы неизвестно куда
            events = self.frame_events(get_events())
            if help_shown():
                self.held = None
                self.stick_rest = None
            else:
                events = self.stick_scrolled() + self.repeated() + events

            for event in events:
                # Повтор разбираем молча: щелчок на каждый шаг удержания
                # слился бы в треск
                self.repeating = getattr(event, "repeat", False)

                if event.type == HELP_OPENED:
                    # Отпускания нужны кораблю, ползунку и пометкам, но кнопка,
                    # нажатая до подсказки, за ней сработать не должна.
                    self.armed = None
                    continue

                if event.type == OVERLAY_RETURNED:
                    # Стрелку, зажатую до клика по плашке, отпустили уже в
                    # открытом ею списке. Без сброса экран листал бы сам
                    self.held = None
                    self.stick_rest = None
                    self.armed = None

                if event.type == pygame.QUIT:
                    self.on_quit()
                    terminate()

                if event.type == pygame.MOUSEMOTION:
                    self.light_close(event.pos)

                if self.closes(event):
                    self.on_close(event)
                    return self.outcome

                self.hold(event)
                self.handle(event)

                # Отпустили — заряженное место своё отслужило, чем бы дело
                # ни кончилось. Иначе нажатие, которое передумали, осталось
                # бы висеть и сработало от следующего отпускания мыши
                #
                # Прокрутка не в счёт: pygame шлёт её нажатием и отпусканием
                # кнопок 4 и 5. Дрогнувшие на тачпаде пальцы или задетое
                # колесо снимали заряд, и кнопка под мышью молчала
                if event.type == pygame.MOUSEBUTTONUP and event.button not in (4, 5):
                    self.armed = None

                if self.done:
                    return self.outcome

            # Ширина холста идёт за окном — пересобираем привязанное к краям.
            # Проверяем после событий, а не до: окно могло измениться прямо
            # сейчас, и холст с боков чистится чёрным. Собери мы кадр по
            # старой вёрстке — он бы наполовину стёрся.
            if self.size != design_size():
                self.size = design_size()
                self.place_close()
                self.build()

            self.move_lit(self.clock.get_time())

            self.paint()
            # Подсказку рисуем, пока она хоть немного видна: закрытая, она
            # ещё гаснет, хотя экран уже слышит нажатия
            if HELP_FADE.at:
                pages = self.help_pages()
                _plate, tabs = draw_key_help(self.screen, self.size, pages,
                                             min(help_tab(), len(pages) - 1),
                                             mouse_spot(), HELP_FADE.at)

                # Гаснущая подсказка вкладок не держит: клик по ним уже идёт
                # экрану, а не ей.
                #
                # Видели её — отмечаем здесь, где её рисуют, а не на нажатии
                # F1: заставка подсказку не показывает, и F1, нажатый там,
                # навсегда убирал бы из меню строку о ней
                if help_shown():
                    set_help_tabs(tabs)
                    mark_help_seen()

            present()
            self.clock.tick(self.fps)

            # Экран мог решиться и вне разбора событий: бой заканчивается
            # ходом бота, а не кликом игрока
            if self.done:
                return self.outcome
