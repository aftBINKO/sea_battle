# v1.4
import ctypes.wintypes

import pygame
import os

import sys

from datetime import datetime
from functools import partial
from sys import exit
import threading
from threading import Event, Thread
import time

#: Сколько ещё ждать входа в GameJolt после заставки. У самого запроса время
#: ожидания своё; это на случай, если он застрял раньше — в разборе имени,
#: например. Не дождались — играем офлайн.
SIGN_IN_WAIT = 6

#: Как часто пробовать войти снова, если не вышло. Сети могло не быть
#: при запуске, а появиться через минуту.
SIGN_IN_RETRY = 60

#: Концовки сюжета — номера «миссий» без боя, одним текстом. С них игрок
#: попадает к разработчикам; в первый раз — даже уходя крестиком
ENDINGS = ("8a", "8b")

#: Ключ в статистике: экран разработчиков после концовки уже показан
ENDING_SHOWN_KEY = "developers_after_end"

from data.python import storage
from data.python.draw import set_motion
from data.python.window import (available_sizes, create_window, current_canvas,
                                current_fps, match_desktop, restart, restarted, set_rumble,
                                set_volume)
from data.python.notify import on_achievements
from data.python.saves import format_xp, extract_files, get_setting, get_values, \
    set_statistic, set_values, repair_saves, sync_achievement_texts, package, SCREEN_SIZES
from data.python.saves import version as saves_version
from data.python.achievements import Achievements, Titles, on_recount, set_player
from data.python.support import open_discord, remember_place, report_crash, thread_crash
from data.python import updates
from data.python.menu import Menu, Statistic, Instruction
from data.python.settings import Settings, About
from data.python.play import Play, PlayWithBot

# Версия для GameJolt — эксклюзив платформы: там есть ник игрока и свои
# достижения. Модуль лежит только в её сборке, поэтому подключаем его
# необязательно, а без него игра просто работает офлайн.
try:
    from data.python import gamejolt
except ImportError:
    gamejolt = None


def count_progress(path, award, trophy=None):
    """Достижения, которые считаются по сохранению.

    Зовётся экраном завершения партии сразу после записи итога — плашка
    тогда выезжает там же, где награду и заработали. Раньше это стояло в
    конце главного цикла, и «Press F» за первое поражение появлялась уже
    в главном меню. Из цикла зовётся и теперь: сохранение меняют не одни
    только партии.

    `trophy` — достижение за саму дошедшую до конца партию: у боя с ботом,
    фермы и сюжета оно своё, а номера знает только этот модуль.
    """
    path_achievements = os.path.join(path, "achievements.sqlite")
    path_statistic = os.path.join(path, "statistic.json")

    if trophy is not None:
        award(1, trophy, True)

    m = get_values(path_statistic, "mission")[0]
    for i, val in enumerate(["2", "3", "4", "5", "6", "7", "8", "8b", "8a"], start=6):
        if m == val:
            award(1, i)

    level = format_xp(path_statistic)[1]
    for i, val in enumerate(["25", "50", "75", "100"], start=2):
        award(level / int(val), i)

    games = get_values(path_statistic, "games")[0]
    for i, val in enumerate(["1", "10", "100", "1000", "10000"], start=15):
        award(int(games) / int(val), i)

    victories = get_values(path_statistic, "victories")[0]
    for i, val in enumerate(["1", "10", "50", "100", "1000"], start=20):
        award(int(victories) / int(val), i)

    defeats = get_values(path_statistic, "defeats")[0]
    for i, val in enumerate(["1", "10", "50", "100", "1000"], start=25):
        award(int(defeats) / int(val), i)

    # я уверен, что это работает, но проверить не могу :)
    if int(get_values(path_statistic, "impossible_levels")[0]) >= 1:
        award(1, 30)

    set_statistic(path_statistic, storage.completed_count(path_achievements),
                  key="completed_achievements", add=False)


def main_loop(screen, fps, path, menu, make_menu, award, recount, nickname, splash=None,
              start=None):
    """Главный цикл: открывает экран по ответу меню и возвращается в меню.

    Вынесен из `run()` отдельной функцией, чтобы стенд мог провести по нему
    подменённые экраны: сам `run()` до цикла заводит окно, звук, сохранения и
    вход в GameJolt, и повторить всё это проверке негде.

    `make_menu` берёт окно с частотой: после «Применить» настройки
    пересоздают окно, и меню надо строить уже на новом.

    `nickname` — не строка, а вопрос: вход в GameJolt может состояться и
    посреди игры, если сети при запуске не было. Спроси мы имя один раз, в
    бою так и осталось бы «Игрок», пока игру не перезапустят.

    `splash` — последний кадр заставки: сквозь него проступает меню первого
    круга. Отдаём его здесь, а не меню, пришедшему из `run()`: цикл каждый
    круг строит меню заново, и кадр, отданный прежнему, пропадал вместе с
    ним — меню вставало разом.

    `start` — что открыть первым, не показывая меню: перезапущенная из
    настроек игра возвращается прямо в них.
    """
    path_config = os.path.join(path, "config.json")
    path_statistic = os.path.join(path, "statistic.json")

    while True:
        x = menu.get_n()  # сохраним значение x в переменную

        # обновляем достижения, меню и настройки
        menu, settings, achievements = make_menu(screen, fps), Settings(
            screen, fps, path), Achievements(screen, fps, path)
        menu.set_n(x)  # и вставим обратно

        menu.show_through(splash)
        splash = None  # заставка одна на запуск

        result = start or menu.menu()  # меню
        start = None

        if result == "Settings":
            while True:  # цикл был создан для того, чтобы выходить из подменю в меню настройки
                about, result_settings = About(screen, fps, path_config, award), settings.menu()
                if result_settings == "restart":
                    # Разрешение в полноэкранном режиме SDL применяет только
                    # при запуске. Настройки уже сохранены — поднимаемся
                    # заново и сразу в настройки; об этом предупредили на
                    # самом экране
                    restart()

                elif result_settings == "apply":
                    screen, fps = create_window(path)  # обновляем экран
                    break
                elif result_settings == "developers":
                    about.menu()  # достижения титры выдают сами, по ходу дела
                else:
                    break

        elif result == "Achievements":
            while True:
                titles, result_achievements = Titles(screen, fps, path), achievements.menu()
                if result_achievements is None:
                    break
                elif result_achievements == "titles":
                    while True:
                        if titles.menu() is None:
                            break

        elif result == "Statistic":
            # Достижение за посещение — сразу, чтобы плашка выехала здесь же,
            # а не по возвращении в меню
            award(1, 34, True)
            Statistic(screen, fps, path).menu()

        elif result == "Instruction":
            award(1, 33, True)
            Instruction(screen, fps, path).menu()

        elif result in ("Play_With_Bot", "Farm"):
            # «Ещё раз» на экране завершения — следующая партия того же режима
            # сразу, без меню. Сложность и тему спрашиваем перед каждой: тема
            # «по времени суток» за долгую серию партий успевает смениться
            while True:
                d = ["easiest", "easy", "normal", "hard", "impossible"].index(
                    get_values(path_config, "difficulty")[0]) + 1  # получаем сложность
                theme_value = get_values(path_config, "theme")[0]

                # Достижение за сыгранную партию, а не за заход в режим. Едет с
                # партией: экран завершения выдаёт его сам, чтобы плашка выехала
                # там, а не по возвращении в главное меню.
                xp = [0, 150, 300, 600, 1200, 10000][d] if result == "Play_With_Bot" else "Farm"
                game = PlayWithBot(screen, fps, path, xp, d,
                                   theme_value == "day" or (
                                       theme_value == "by_time_of_day" and 8 <= int(
                                           datetime.now().time().strftime("%H")) <= 18),
                                   name=nickname() or "Игрок",
                                   trophy=36 if result == "Play_With_Bot" else 37)
                if not (game.finished and game.ending == "again"):
                    break

        elif result == "Play":
            # Экран задания держим одним объектом на весь заход в сюжет:
            # крестик с расстановки и из боя возвращает сюда, и текст должен
            # остаться прокрученным туда же, где его бросили
            play = Play(screen, fps, path)
            while True:
                theme_value = get_values(path_config, "theme")[0]
                result_play = play.menu()

                # Концовка сюжета ведёт к разработчикам: кнопкой — всегда, а
                # уход крестиком или Esc — в первый раз, чтобы прошедший сюжет
                # их увидел. Флажок лежит в статистике: новая игра его сбросит
                ending = get_values(path_statistic, "mission")[0] in ENDINGS
                shown = get_values(path_statistic, a=True, d=True).get(ENDING_SHOWN_KEY)
                if result_play == "developers" or (result_play is None and ending and not shown):
                    set_values(path_statistic, {ENDING_SHOWN_KEY: True})
                    About(screen, fps, path_config, award).menu()
                    break  # после разработчиков — в главное меню

                if result_play is None:
                    break  # крестик на самом задании — в главное меню

                if result_play == "replay":
                    continue  # сдались: задание сменилось, показываем новое

                game = PlayWithBot(screen, fps, path, *result_play,
                                   theme_value == "day" or (
                                           theme_value == "\
by_time_of_day" and 8 <= int(datetime.now().time().strftime("%H")) <= 18),
                                   get_values(path_statistic, "mission")[0], "Андрей")

                # Ушли крестиком или попросили с экрана завершения продолжить —
                # возвращаемся к описанию задания. Иначе в главное меню
                if game.finished and game.ending != "mission":
                    break

        elif result == "Titles":
            titles = Titles(screen, fps, path)
            while True:
                if titles.menu() is None:
                    break

        elif result == "Discord":
            # То же достижение, что за ссылку в «Разработчиках»: ссылка одна
            award(1, 32, True)
            open_discord()

        elif result == "Update":
            updates.open_release()  # страница нового выпуска на GitHub

        recount()


def run():
    """Запуск игры"""
    # получим путь к документам пользователя
    buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)
    path = os.path.join(buf.value, "Sea Battle")

    # Папка у обеих версий называется одинаково, но лежит в разных местах:
    # достижения у них разные, и одно сохранение на двоих не годится
    if gamejolt:
        path = gamejolt.save_directory(path)

    # Упадёт игра — журнал ляжет рядом с сохранением. Упадёт фоновый поток
    # — туда же, но игра продолжит: потоки заводятся ниже, после этого
    remember_place(path)
    threading.excepthook = thread_crash

    """Основные переменные"""
    archive, cfg, ach, stat = package(), \
        "config.json", "achievements.sqlite", "statistic.json"
    path_config, path_achievements = os.path.join(path, cfg), os.path.join(path, ach)

    first_run = not os.path.isdir(path)
    screen_lost = False

    if first_run:
        os.mkdir(path)
        extract_files(archive, path, a=True)
    else:
        # Проверяем не только наличие, но и читаемость: испорченный файл
        # сохранения раньше не давал игре запуститься вовсе.
        _broken, screen_lost = repair_saves(path, archive, (cfg, ach, stat))

        # Названия достижений могли поменяться в новой версии игры
        sync_achievement_texts(path_achievements, archive)

    """Инициализация"""
    pygame.init()


    pygame.mixer.init()
    set_volume(get_setting(path_config, "volume", 100))

    # Анимации спрашиваем один раз за запуск: дальше их держит сам draw, и
    # каждый переезд в каждом кадре не лезет за этим в файл
    set_motion(get_setting(path_config, "animation", True))
    set_rumble(get_setting(path_config, "rumble", True))

    # Открываемся во весь экран под нынешний монитор — при первом запуске и
    # после восстановления настроек: и там и там режим с разрешением взялись
    # бы из эталона, то есть окном 1366x768 на любом мониторе.
    # Разрешения берём те, что монитор правда умеет: чужое система молча
    # подменит ближайшим, и настройка разойдётся с картинкой.
    if first_run or screen_lost:
        match_desktop(path_config, available_sizes(SCREEN_SIZES))

    screen, fps = create_window(path)  # создаём окно

    # Вход ходит в сеть, а сеть умеет молчать: без неё запрос висит до пяти
    # секунд, пока не выйдет время ожидания. Пока он висел в главном потоке,
    # окно было уже открыто и не отвечало — Windows успевала пометить его
    # зависшим, и так десять секунд на пару с синхронизацией.
    #
    # Теперь вход идёт своим потоком, а игра тем временем крутит заставку.
    # Она длиннее ожидания, так что обычно ждать нечего вовсе.
    entered = {}

    def signed_in():
        """Игрок, если вход состоялся. Может появиться и посреди игры"""
        return entered.get("player")

    # В сборке для GameJolt ник в меню есть всегда: пока не вошли — «Игрок»,
    # и заставка идёт именно с ним. В сборке для GitHub игрок игре по имени
    # не известен, и угла с ником нет.
    def nickname():
        player = signed_in()

        return player.username if player else ("Игрок" if gamejolt else None)

    def enter_gamejolt():
        """Войти и подтянуть всё, что копилось. Пробуем, пока не выйдет.

        Сети могло не быть при запуске, а появиться через минуту — раньше
        игра оставалась офлайн до конца сеанса, и ни ник, ни сессия в этот
        раз уже не появлялись. Достижения при этом не терялись: они копятся
        с отметкой sync = 0 и уезжают при следующем запуске.

        Входить не с чем — не повторяем: это не про сеть, а про то, что
        учётных данных рядом с игрой просто нет.
        """
        try:
            while True:
                player = gamejolt.sign_in()
                if player:
                    entered["player"] = player
                    signed.set()  # ник можно показывать, дальше уже не к спеху

                    gamejolt.sync(path_achievements, player)
                    gamejolt.Session(player).open()
                    return

                if not gamejolt.read_credentials()[0]:
                    return

                time.sleep(SIGN_IN_RETRY)
        finally:
            # Взводим на любом исходе, а не только на удачном входе: пока
            # событие не взведено, меню ждёт своё SIGN_IN_WAIT — и без
            # учётных данных, когда ждать заведомо нечего, эти секунды
            # уходили в никуда. Игрок видел их как зависший последний кадр
            # заставки: заставка кончилась, а мышь ещё не показана.
            signed.set()

    #: Взведётся, когда ждать входа больше нечего: он либо состоялся, либо
    #: заведомо не состоится — входить не с чем. Ждём именно его, а не весь
    #: поток: за входом идут сверка достижений и сессия, и они уже не к
    #: спеху — держать ими открытие меню незачем.
    signed = Event()

    if gamejolt:
        # Пометки «есть на GameJolt» — только свои: ник берём из учётных
        # данных рядом с игрой, он известен и без сети
        set_player(gamejolt.read_credentials()[0])
        Thread(target=enter_gamejolt, daemon=True).start()

    def main_menu(screen, fps):
        """Метку offline показываем, только если этой сборке есть куда входить"""
        return Menu(screen, fps, path, nickname(),
                    offline=gamejolt is not None and signed_in() is None)

    # Достижения главный цикл заводит себе заново на каждом круге; этот
    # объект живёт при `award` и нужен ему только путями до сохранений —
    # свой список достижений `set_progress` не трогает, читает базу.
    menu, achievements = main_menu(screen, fps), Achievements(screen, fps, path)

    # Подняли перезапуском — заставку игрок только что видел, и ждать входа
    # незачем: открываем сразу, куда просили, а ник доедет к следующему меню
    reopened = restarted()

    # Вышла ли новая версия — спрашиваем GitHub фоном, пока идёт заставка.
    # Только сборка для GitHub: версию для GameJolt ставят его приложением,
    # и обновляет её оно само
    if gamejolt is None:
        updates.start_check(saves_version())

    pygame.mouse.set_visible(False)  # погашаем мышь

    last_frame = None if reopened else menu.screensaver()

    # На заставке сбросили данные — поднимаемся заново, сразу в главное меню.
    # Сохранение и настройки игра читает при запуске: громкость, анимации,
    # частота кадров и окно остались бы прежними, а меню — на запомненном
    # режиме, который сброс снова закрыл. Эталонные настройки — окно 1366x768,
    # поэтому режим подбираем под монитор, как кнопка «Восстановить
    # настройки»; размер окна не записываем — его только что сбросили
    if menu.wiped:
        match_desktop(path_config, available_sizes(SCREEN_SIZES))
        restart(remember=False, opening="menu")

    # Заставка кончилась — даём входу немного времени доехать, чтобы ник
    # появился сразу. Ждём с запасом: своё время ожидания у запроса уже есть,
    # а это на случай, если он застрял где-то раньше — скажем, в разборе
    # имени. Не дождались — играем офлайн, а поток продолжает пробовать.
    if gamejolt and not reopened:
        signed.wait(SIGN_IN_WAIT)

    pygame.mouse.set_visible(True)  # показываем мышь

    def award(number, i, add=False):
        """Выдать достижение; экраны зовут это в момент события"""
        return achievements.set_progress(number, i, add, user=signed_in())

    recount = partial(count_progress, path, award)
    on_recount(recount)

    def show_achievements(number=None):
        """Открыть достижения поверх текущего экрана — по клику на плашку.

        Список читается заново: свежее достижение уже выполнено, и в старом
        объекте оно висело бы невыполненным да и не наверху списка.

        Окно спрашиваем у модуля, а не держим при себе: эта воронка заведена
        один раз на весь запуск игры, а после «Применить» окно и холст
        создаются заново. Замкнувшись на прежний холст, список рисовался бы
        на поверхности, которой никто уже не показывает: картинка замирала, а
        игра при этом жила и ела нажатия — на вид намертво зависала.
        """
        while True:
            screen, fps = current_canvas(), current_fps()

            page = Achievements(screen, fps, path)
            if page.menu(focus=number) != "titles":
                break

            # С титульной возвращаемся туда же, где стояли. Строку запомнить
            # нельзя — список сейчас перечитают заново, — поэтому запоминаем
            # само достижение
            number = page.top_achievement()

            while Titles(screen, fps, path).menu() is not None:
                pass

    on_achievements(show_achievements)
    award(1, 1, True)  # достижение за вход в игру

    # Меню не встаёт на место заставки разом, а проступает сквозь её кадр
    main_loop(screen, fps, path, menu, main_menu, award, recount, nickname,
              splash=last_frame, start="Settings" if reopened == "settings" else None)


if __name__ == "__main__":
    # Упала — журнал в файл и окно с тем, куда писать. Выход и закрытие
    # окна — SystemExit — не падения: их пропускаем как есть
    try:
        exit(run())
    except Exception:
        report_crash(*sys.exc_info())
        exit(1)
