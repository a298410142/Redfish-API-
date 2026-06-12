# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec：產生 CLI 與 GUI 兩個單檔執行檔
# 用法: pyinstaller redfish-tester.spec

block_cipher = None

cli_a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=["openpyxl.cell._writer"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter"],
    cipher=block_cipher,
)
cli_pyz = PYZ(cli_a.pure, cli_a.zipped_data, cipher=block_cipher)
cli_exe = EXE(
    cli_pyz, cli_a.scripts, cli_a.binaries, cli_a.zipfiles, cli_a.datas,
    name="redfish-tester",
    console=True,
    upx=False,
)

gui_a = Analysis(
    ["gui_main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=["openpyxl.cell._writer"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
)
gui_pyz = PYZ(gui_a.pure, gui_a.zipped_data, cipher=block_cipher)
gui_exe = EXE(
    gui_pyz, gui_a.scripts, gui_a.binaries, gui_a.zipfiles, gui_a.datas,
    name="redfish-tester-gui",
    console=False,
    upx=False,
)
