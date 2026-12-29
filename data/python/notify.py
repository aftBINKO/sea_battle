"""Плашка с наградой: выезжает сверху, ждёт и уезжает обратно.

Рисуется поверх любого экрана и первой получает клики — за это отвечает
окно, но знать про достижения ему незачем: модуль сам кладёт себя туда
при подключении. Достаточно, чтобы его кто-нибудь импортировал; это делает
экран достижений, который плашку и поднимает.
"""
import os

import pygame

from .draw import moving
from .window import design_size, mouse_spot, on_gamepad, set_overlay
from .assets import custom_font, fit_size, get_font, load_image, play_sound

SIZE = (440, 100)
COLOR = (0, 85, 0)  # тот же зелёный, что у выполненного достижения

#: Плашка под указателем. Светлее того же зелёного, а не жёлтая: жёлтым в
#: игре отмечено нажимаемое размером с кнопку, а плашка в четыреста сорок
#: пикселей поперёк экрана кричала бы им громче всего остального.
LIT_COLOR = (0, 130, 0)
#: Плашка-сообщение — не награда: серая, а не зелёная. Зелёным в игре
#: отмечено выполненное, а подключённый геймпад ничего не выполнил
NOTE_COLOR = (45, 45, 45)

#: Что сообщаем, когда подключили геймпад: иначе о том, что Start
#: показывает его кнопки, узнали бы только из обучения
GAMEPAD_NOTE = "Геймпад подключён — Start покажет кнопки"

RADIUS = 20  # скруглены только нижние углы: плашка висит на верхнем краю
SPEED = 300  # пикселей в секунду
HOLD = 3000  # сколько висит на экране, мс
PAD = 16
ICON = 60  # высота значка достижения

SOUND = os.path.join("data", os.path.join("sound", "achievement.ogg"))
CLICK = os.path.join("data", os.path.join("sound", "click.ogg"))

#: Что пишем, когда за время показа одной плашки накопилось несколько наград.
#: Номер у неё остаётся от первой из накопленных — по клику список
#: открывается на ней, а остальные в нём рядом: выполненные стоят наверху и
#: по дате.
BATCH_NAME = "Получено достижений"
BATCH_SUBTITLE = "Нажмите, чтобы открыть список"

#: Больше 1/20 секунды за кадр не считаем. Между вызовами present бывает
#: пауза — экран собирается, читает файлы, — и без ограничения плашка за
#: один такой кадр перескакивала сразу на место, вместо того чтобы выехать.
MAX_STEP = 0.05

_push = None
_tick = None
_open_achievements = None
_inside_achievements = False

#: Награды, пришедшие, пока плашка на экране. Показывать их поверх неё нельзя:
#: игрок читает первую, а надпись меняется под руками — так и было, стоило
#: зайти в статистику и сразу в обучение.
_waiting = []


def notify(name, image=None, number=None, subtitle="Достижение получено", is_award=True):
    """Показать плашку с наградой поверх текущего экрана.

    Награды, пришедшие одномоментно, сходятся в одну плашку со счётчиком:
    порознь их не прочитать. А те, что пришли, пока плашку уже читают, ждут
    очереди — подменять надпись под читающим нельзя.

    `is_award=False` — не награда, а сообщение: серое, молчит, по клику ничего
    не открывает и с наградами в пачку не сходится
    """
    global _push, _tick

    award = {"name": name, "image": image, "number": number, "subtitle": subtitle,
             "award": is_award}

    # Сообщения не копятся: геймпад, выдернутый и воткнутый пять раз подряд,
    # дал бы пять плашек по три секунды. Важно последнее — им и заменяем:
    # ждущее в очереди выбрасываем, а висящее на экране переписываем на месте
    # и даём ему провисеть заново. Уезжающее не трогаем — новое встанет за ним
    if not is_award:
        _waiting[:] = [one for one in _waiting if one["award"]]
        if _push is not None and not _push["award"] and _push["stage"] != "out":
            _push.update(name=name, subtitle=subtitle)
            if _push["stage"] == "hold":
                _push["until"] = pygame.time.get_ticks() + HOLD
            return

    if _push is not None and _push["stage"] == "in" and _push["award"] and award["award"]:
        # Плашка ещё выезжает — эти награды пришли одномоментно: за первую
        # сюжетную победу разом дают «Пролог», «В путь» и «Время обеда», а за
        # сотую партию — до одиннадцати штук. Показываем их одной плашкой:
        # порознь их и не прочитать, они об одном и том же событии.
        _push["count"] += 1
        _push.update(name=f"{BATCH_NAME}: {_push['count']}", subtitle=BATCH_SUBTITLE,
                     image=None)  # значок одной из них говорил бы не про всю пачку
        return

    if _push is not None:
        # Плашку уже читают — ждём своей очереди
        _waiting.append(award)
        return

    _tick = None  # время меряем с этого кадра, а не с прошлого экрана
    _push = dict(award, count=1, offset=float(-SIZE[1]), stage="in", until=0)


def save_failed(name="Не удалось сохранить"):
    """Сообщение об отказе записи в текущем экране."""
    notify("Файл занят или закрыт для записи", subtitle=name, is_award=False)


def save_change(write, *args, **kwargs):
    """Записать изменение из экрана, сообщив об отказе."""
    try:
        write(*args, **kwargs)
    except OSError:
        save_failed()
        return False
    return True


def _show_waiting():
    """Выпустить на экран то, что накопилось за время показа прошлой плашки.

    Одна награда идёт своим именем и значком, несколько — счётчиком: за
    партию их набегает до одиннадцати, и одиннадцать плашек подряд игрок
    просто пролистает глазами.
    """
    global _push, _tick

    _tick = None
    if not _waiting:
        _push = None
        return

    # Сообщение идёт своей плашкой, в пачку с наградами не сходится
    if not _waiting[0]["award"]:
        _push = dict(_waiting.pop(0), count=1, offset=float(-SIZE[1]), stage="in", until=0)
        return

    awards = [one for one in _waiting if one["award"]]
    _waiting[:] = [one for one in _waiting if not one["award"]]
    first, count = awards[0], len(awards)

    if count == 1:
        _push = dict(first, count=1, offset=float(-SIZE[1]), stage="in", until=0)
        return

    # Значок одной из них говорил бы не про всю пачку, а номер нужен: по
    # клику список открывается на первой накопленной
    _push = {"name": f"{BATCH_NAME}: {count}", "subtitle": BATCH_SUBTITLE,
             "image": None, "number": first["number"], "count": count,
             "offset": float(-SIZE[1]), "stage": "in", "until": 0, "award": True}


def push_rect():
    """Где сейчас лежит плашка; None, если её на экране нет"""
    if _push is None:
        return None

    plate = pygame.Rect(0, 0, *SIZE)
    plate.midtop = (design_size()[0] // 2, round(_push["offset"]))

    return plate


def on_achievements(callback):
    """Кому открывать экран достижений по клику на плашку.

    Экраны эта плашка открывать не умеет — она о них не знает, — поэтому
    открывающего передают снаружи.
    """
    global _open_achievements

    _open_achievements = callback


def click(position):
    """Клик пришёлся на плашку? Тогда открываем достижения на нужном"""
    global _push, _inside_achievements

    plate = push_rect()
    if plate is None or not plate.collidepoint(position) or _inside_achievements:
        return False

    if not _push["award"]:
        return False  # сообщение ничего не открывает — клик идёт экрану

    number = _push["number"]
    _push = None  # плашка своё отслужила
    play_sound(CLICK)

    if _open_achievements is not None:
        _inside_achievements = True
        try:
            _open_achievements(number)
        finally:
            _inside_achievements = False

    # Из списка вернулись — очередь, если она есть, показываем как обычно
    _show_waiting()

    return True


def draw(surface, size):
    """Подвинуть и нарисовать плашку, если она есть"""
    global _push, _tick

    now = pygame.time.get_ticks()
    step = 0 if _tick is None else min((now - _tick) / 1000, MAX_STEP)
    _tick = now

    if _push is None:
        return

    if _push["stage"] == "in":
        # Без анимаций плашка не выезжает, а сразу оказывается на месте:
        # висит она столько же и уходит так же сразу
        _push["offset"] = 0 if not moving() \
            else min(0, _push["offset"] + SPEED * step)
        if _push["offset"] == 0:
            _push["stage"], _push["until"] = "hold", now + HOLD
            if _push["award"]:
                play_sound(SOUND)

    elif _push["stage"] == "hold":
        if now >= _push["until"]:
            if not moving():
                _show_waiting()
                return
            _push["stage"] = "out"

    else:
        _push["offset"] -= SPEED * step
        if not moving() or _push["offset"] <= -SIZE[1]:
            _show_waiting()  # уехала — выпускаем следующую, если она есть
            return

    plate = pygame.Rect(0, 0, *SIZE)
    plate.midtop = (size[0] // 2, round(_push["offset"]))

    # Под указателем плашка светлеет: она нажимается и открывает список на
    # свежей награде, а по виду это обычная всплывающая надпись. Событий
    # мыши сюда не приходит — плашка рисуется поверх любого экрана, своего
    # разбора событий у неё нет, — поэтому спрашиваем указатель сами.
    # Пока список открыт, клик по ней ничего не делает: и не светим.
    lit = _push["award"] and not _inside_achievements and plate.collidepoint(mouse_spot())
    colour = (LIT_COLOR if lit else COLOR) if _push["award"] else NOTE_COLOR

    pygame.draw.rect(surface, colour, plate,
                     border_bottom_left_radius=RADIUS, border_bottom_right_radius=RADIUS)

    text_left = plate.x + PAD
    try:
        icon = load_image(_push["image"]) if _push["image"] else None
    except (pygame.error, TypeError, FileNotFoundError):
        icon = None  # значка нет — покажем одну надпись, а не уроним игру

    if icon is not None:
        width = round(icon.get_width() * ICON / icon.get_height())
        icon = pygame.transform.smoothscale(icon, (width, ICON))
        surface.blit(icon, icon.get_rect(midleft=(text_left, plate.centery)))
        text_left += width + PAD

    room = plate.right - PAD - text_left

    if _push["count"] > 1:
        # У пачки главное — само число, поэтому оно идёт первым, а подсказка
        # под ним. И обе строки по середине: значка рядом нет, и текст,
        # прижатый к левому краю, висел бы на плашке криво.
        lines = ((_push["name"], 30, 34), (_push["subtitle"], 20, 68))
    else:
        lines = ((_push["subtitle"], 20, 32), (_push["name"], 30, 66))

    for line, size_, offset in lines:
        font = get_font(custom_font(2), fit_size(line, custom_font(2), size_, room, minimum=12))
        text = font.render(line, True, (255, 255, 255))

        # Без значка — по середине: у пачки его нет, нет его и у плашки о
        # геймпаде, и текст у левого края висел бы криво. Рядом со значком
        # текст встаёт к нему — так они читаются вместе
        if icon is None:
            surface.blit(text, text.get_rect(center=(plate.centerx, plate.y + offset)))
        else:
            surface.blit(text, text.get_rect(midleft=(text_left, plate.y + offset)))


def gamepad_added(name):
    """Геймпад подключили — сказать, как узнать его кнопки"""
    notify(name or "Геймпад", subtitle=GAMEPAD_NOTE, is_award=False)


set_overlay(draw, click)
on_gamepad(gamepad_added)
