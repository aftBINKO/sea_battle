"""Вышла ли новая версия игры — только для сборки с GitHub.

Патчи 1.4.x выходят на GitHub, и игрок, однажды скачавший игру, о них не
узнавал: проверки не было вовсе. Теперь игра при запуске тихо спрашивает у
GitHub последний выпуск и, если он новее, говорит об этом в главном меню.

Своим потоком и молча: без сети, при отказе GitHub или непонятном ответе
игра просто ничего не показывает. Сборка для GameJolt не спрашивает: её
ставят приложением GameJolt, а оно обновляет игру само.
"""
import json
import re
import urllib.request
import webbrowser
from threading import Thread

#: Последний выпуск — черновики и пред-выпуски GitHub сюда не отдаёт сам
RELEASES_URL = "https://api.github.com/repos/aftBINKO/sea_battle/releases/latest"

#: Сколько ждать ответа, с. Поток фоновый, но висеть до бесконечности незачем
TIMEOUT = 5

#: GitHub не отвечает на запросы без User-Agent
USER_AGENT = "SeaBattle"

#: Найденный новый выпуск: (версия, адрес его страницы); None — нет нового
_found = [None]


def version_numbers(text):
    """Номер версии числами: "v1.4.1" -> (1, 4, 1). Хвост издания — "_gj" и
    подобное — не считается"""
    return tuple(int(part) for part in re.findall(r"\d+", text.split("_")[0]))


def newer(tag, current):
    """Новее ли выпуск с этим тегом, чем версия игры. 1.4 и 1.4.0 — одно"""
    # Теги резервных копий и предварительных выпусков тоже содержат
    # числа, но сравнивать их с номером выпуска нельзя.
    if not re.fullmatch(r"[vV]?[0-9]+\.[0-9]+(?:\.[0-9]+)?", tag):
        return False
    theirs, ours = version_numbers(tag), version_numbers(current)
    width = max(len(theirs), len(ours))
    return theirs + (0,) * (width - len(theirs)) > ours + (0,) * (width - len(ours))


def ask_github():
    """Последний выпуск на GitHub: (тег, адрес страницы); None — не узнать"""
    request = urllib.request.Request(RELEASES_URL, headers={
        "User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        release = json.load(response)

    tag, page = release.get("tag_name"), release.get("html_url")
    if not isinstance(tag, str) or not isinstance(page, str):
        return None
    return tag, page


def check(current, ask=None):
    """Спросить и запомнить, если вышло новое. Любая беда — молчим"""
    try:
        release = (ask or ask_github)()
    except Exception:
        return

    if release is None:
        return
    tag, page = release

    # Выпуски версии для GameJolt на GitHub не выходят, но если такой тег
    # однажды появится — он не про эту сборку
    if "gj" in tag.lower() or not newer(tag, current):
        return
    _found[0] = (tag.lstrip("vV"), page)


def start_check(current):
    """Спросить GitHub фоном — игра тем временем крутит заставку"""
    Thread(target=check, args=(current,), daemon=True, name="проверка обновлений").start()


def available():
    """Новый выпуск: (версия, адрес); None — нового нет или не узнали"""
    return _found[0]


def open_release():
    """Открыть страницу нового выпуска. Отдельным потоком: запуск браузера
    отдаёт управление не сразу, и игра замирала бы"""
    found = available()
    if found is not None:
        Thread(target=webbrowser.open, args=(found[1],), kwargs={"new": 0},
               daemon=True).start()
