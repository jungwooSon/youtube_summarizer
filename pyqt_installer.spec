# -*- mode: python ; coding: utf-8 -*-
# PyQt6 데스크톱 앱용 PyInstaller 스펙 (설치 마법사용 빌드)

block_cipher = None

a = Analysis(
    ['pyqt_main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('modules', 'modules'),
        ('config.py', '.'),
    ],
    hiddenimports=[
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'PyQt6.QtWidgets',
        'faster_whisper',
        'yt_dlp',
        'loguru',
        'pydub',
        'tqdm',
        'psutil',
        'dotenv',
        'python-dotenv',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['streamlit'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='YouTube_텍스트_변환기',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
