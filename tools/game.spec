# Описание сборки для PyInstaller. Сам по себе не запускается: папку с
# исходниками и версию передаёт tools/pack.py
import os
import sys

SOURCES = os.environ["GAME_SOURCES"]
VERSION = os.environ["GAME_VERSION"]
NAME = "Sea Battle"
ICON = os.path.join(SOURCES, "data", "img", "SeaBattleIcon.ico")

# Код игры сборщик упакует сам, найдя его по импортам. Остальное в `data` —
# картинки, звуки, тексты — кладём как есть
datas = [(os.path.join(SOURCES, "data", name), os.path.join("data", name))
         for name in sorted(os.listdir(os.path.join(SOURCES, "data")))
         if name != "python" and os.path.isdir(os.path.join(SOURCES, "data", name))]

version_file = None
if sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                     StringTable, VarFileInfo, VarStruct, VSVersionInfo)

    numbers = tuple(([int(part) for part in VERSION.split(".")] + [0, 0, 0])[:4])
    # Свойства файла: по ним Windows называет игру в диспетчере задач и в
    # предупреждениях
    version_file = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[StringFileInfo([StringTable("041904B0", [
                  StringStruct("CompanyName", "zeroFantasy"),
                  StringStruct("FileDescription", NAME),
                  StringStruct("FileVersion", VERSION),
                  StringStruct("ProductName", NAME),
                  StringStruct("ProductVersion", VERSION)])]),
              VarFileInfo([VarStruct("Translation", [0x0419, 1200])])])

parts = Analysis([os.path.join(SOURCES, "run.py")], pathex=[SOURCES], datas=datas,
                 # Их тянет за собой pygame «на всякий случай», игре они не нужны
                 excludes=["numpy", "tkinter", "PIL", "setuptools"])

program = EXE(PYZ(parts.pure), parts.scripts, exclude_binaries=True, name=NAME,
              console=False, upx=False, icon=ICON, version=version_file)

folder = COLLECT(program, parts.binaries, parts.datas, upx=False, name=NAME)

if sys.platform == "darwin":
    BUNDLE(folder, name=f"{NAME}.app", icon=ICON, version=VERSION,
           bundle_identifier="ru.zerofantasy.seabattle",
           info_plist={"NSHighResolutionCapable": True,
                       "LSApplicationCategoryType": "public.app-category.board-games"})
