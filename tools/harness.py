"""Общий стенд для проверок из tools.

Игра запускается без окна и со своим сохранением: папку игрока проверки не
трогают, каждая разворачивает эталонные файлы во временную. Запускать из
корня проекта — `python tools/check_notify.py` и так далее, разом все —
`python tools/run_checks.py`.
"""
import os
import sys
import tempfile
import webbrowser

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

#: Ссылки, которые игра открыла бы в браузере, — вместо самого браузера.
#:
#: Значки в титрах открывают страницы, и проверкам до них дотянуться легко:
#: фаззер за прогон кликает по титрам сотни раз. Заглушку ставили себе лишь
#: две проверки из всех, и у того, кто их гонял, браузер открывал вкладку за
#: вкладкой. Ставим её здесь — стенд импортирует каждая проверка, — а те, кому
#: важно, что ссылку позвали, смотрят в этот список или ставят свою.
opened_links = []


def _no_browser(url, *args, **kwargs):
    opened_links.append(url)
    return True


webbrowser.open = webbrowser.open_new = webbrowser.open_new_tab = _no_browser

import pygame

sys.path.insert(0, os.getcwd())

from data.python import window
from data.python.saves import (extract_files, package, set_values,
                               version as saves_version, SCREEN_SIZES)

#: Ширины холста, на которых проверяем вёрстку: от 4:3 до 32:9.
#:
#: 1280 стоит тут особняком: это не круглая доля от какого-нибудь экрана, а
#: холст самого 1280x720 — разрешения, которое встречается чаще прочих малых.
#: Без него сюда попадала только соседняя 1200, а она шире по отношению
#: сторон и ужимается иначе, так что список достижений на 720p терял карточку
#: незамеченным.
WIDTHS = (1024, 1200, 1280, 1366, 1700, 2048, 2400, 2731)

#: Высоты холста, на которых проверяем вёрстку. Считаются по списку
#: разрешений, а не перечисляются: холст равен высоте экрана, так что каждое
#: разрешение приносит свою.
#:
#: Перечислены руками они и были — 720, 768, 1080 и 1440, — и остальные пять
#: (800, 900, 1024, 1050, 1200) не мерил никто. Заметно это стало, когда в
#: список добавили 1280x1024: высота 1024 появилась сама, а в свод бы не
#: попала. Поломок на них не нашлось, но узнали мы это по случаю.
HEIGHTS = tuple(sorted({window.design_height(int(size.split("x")[1]))
                        for size in SCREEN_SIZES}))

#: Самая высокая проверяемая высота холста
TALLEST = 1440

#: Модули с циклом кадра — в них подменяется источник событий. screen тут
#: потому, что общий каркас экрана крутит цикл у себя, а не в модуле экрана.
SCREENS = ("menu", "settings", "achievements", "play", "custom_map", "screen")


#: Сколько времени в кадре, когда проверка гонит их без задержки: столько,
#: сколько было бы при шестидесяти кадрах в секунду
TICK = 16


class Ticking:
    """Часы, которые всегда отдают один и тот же кадр.

    Ждать по-настоящему им незачем: проверка гонит кадры так быстро, как
    получится, а времени в них должно быть столько, сколько было бы при
    шестидесяти кадрах в секунду.
    """

    def __init__(self, passed=TICK):
        self.passed = passed

    def get_time(self):
        return self.passed

    def tick(self, fps=0):
        return self.passed


class Done(Exception):
    """Кадры кончились — экран пора закрывать"""


class Quit(Exception):
    """terminate() гасит pygame, а стенду он нужен живым"""


#: Перезапуски, которые игра попросила бы, — вместо самого перезапуска.
#:
#: Настоящий restart() гасит pygame и поднимает вторую копию игры. Опасная
#: зона настроек зовёт его правой кнопкой, и проверка, нажавшая её, — или
#: фаззер, ткнувший туда наугад, — открыла бы окно игры посреди прогона.
#: Подменяем здесь, до того как модули игры его импортируют: стенд
#: импортирует каждая проверка, и первой. Настоящий — в real_restart, для
#: той проверки, что меряет сам перезапуск
restarts = []
real_restart = window.restart


def _no_restart(remember=True, launch=None, opening="settings"):
    restarts.append((remember, opening))
    raise Quit


window.restart = _no_restart

#: Проверка обновлений спрашивает GitHub — стенду в сеть ходить незачем: ответ
#: зависел бы от того, что сейчас выложено, и от самой сети. Кому нужен
#: ответ, ставит свой; настоящий запрос — в real_ask_github
from data.python import updates  # noqa: E402

real_ask_github = updates.ask_github
updates.ask_github = lambda: None


def start(statistic=None):
    """Развернуть сохранение, открыть окно; вернуть путь и холст"""
    path = tempfile.mkdtemp(prefix="sea-battle-check-")
    # Пакет спрашиваем здесь, а не при импорте: сборка для GameJolt
    # подменяет его, когда подключается её модуль
    extract_files(package(), path, a=True)

    set_values(os.path.join(path, "config.json"), {"version": saves_version()})
    if statistic:
        set_values(os.path.join(path, "statistic.json"), statistic)

    pygame.init()
    pygame.mixer.init()
    canvas, _ = window.create_window(path)

    # Холст заводим высотой с самый большой экран, какой проверяем. Драйвер
    # без окна сообщает «рабочий стол» 1024x768, и поверхность выходила такой
    # же: виды 1080, 1200 и 1440 на деле рисовались на холсте 768, менялась
    # только ширина. Проверки высоты при этом ничего не проверяли.
    window._canvas = window.solid((round(TALLEST * window.MAX_ASPECT), TALLEST))
    window._view = None
    window._fit_view()

    return path, window._canvas


def switch_monitor():
    """Полный экран переключает монитор на любой системе.

    На Mac игра этого не делает, и выбирать разрешение там не дают. Проверкам
    самого выбора всё равно, где их запустили; Mac — в check_platforms
    """
    from data.python import settings

    window.switches_monitor = settings.switches_monitor = lambda: True


def resize(width, height=768):
    """Растянуть окно — то же, что игрок делает мышью"""
    window._window = pygame.display.set_mode((width, height), pygame.RESIZABLE)
    window._fit_view()


def _quit(remember=True):
    raise Quit


def patch_events(events, keep_terminate=False):
    """Подменить источник событий во всех экранах"""
    for name in SCREENS:
        module = __import__(f"data.python.{name}", fromlist=["x"])
        module.get_events = events
        if not keep_terminate:
            module.terminate = _quit


def set_events(events, *names):
    """Подменить источник событий в названных модулях и обязательно в каркасе.

    Цикл кадра у большинства экранов живёт в screen.py, поэтому подмена в
    одном лишь модуле экрана до него не доходит — проверка тогда не получает
    ни одного события и виснет насмерть. На этом обожглись четыре проверки
    подряд, поэтому каркас добавляется здесь, а не на местах.
    """
    for name in set(names) | {"screen"}:
        __import__(f"data.python.{name}", fromlist=["x"]).get_events = events


def make_menu(canvas, fps, path):
    """Главное меню; ник и метка offline — как в сборке для GameJolt"""
    from data.python.menu import Menu

    return Menu(canvas, fps, path, "Игрок", offline=True)


def click_events(spot, button=1):
    """Нажатие и отпускание на одном месте — как жмут кнопку на самом деле.

    Кнопки срабатывают по отпусканию, а не по нажатию, поэтому одного
    нажатия проверке мало: им кнопка только заряжается и щёлкает.
    """
    # Место дают как придётся: точкой, прямоугольником, кнопкой или спрайтом
    spot = getattr(spot, "rect", spot)
    place = getattr(spot, "center", spot)

    return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=place),
            pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=place)]


def click(page, spot, button=1):
    """Нажать и отпустить мышь на этом месте, отдав события экрану.

    Для проверок, которые зовут handle() сами, без цикла кадра. Заряженное
    место цикл гасит на отпускании — здесь это делаем мы.
    """
    for event in click_events(spot, button):
        page.handle(event)
        if event.type == pygame.MOUSEBUTTONUP:
            page.armed = None


def hottest(before, after, rect):
    """Точка кадра, изменившаяся между двумя снимками сильнее всего.

    Ею меряют подсветку надписей: где лежит пиксель, закрашенный буквой
    целиком, заранее не известно — сглаженные края дают все оттенки между
    фоном и цветом надписи, — зато меняется он сильнее соседей.
    """
    best, spot = -1, None
    for x in range(rect.left, rect.right):
        for y in range(rect.top, rect.bottom):
            change = sum(abs(was - now) for was, now
                         in zip(before.get_at((x, y))[:3], after.get_at((x, y))[:3]))
            if change > best:
                best, spot = change, (x, y)

    return spot


def report(name, problems):
    """Итог проверки; годится как код возврата"""
    if problems:
        print(f"\n{name}: НЕ ПРОЙДЕНО — {'; '.join(str(item) for item in problems)}")
    else:
        print(f"\n{name}: пройдено")

    return 1 if problems else 0
