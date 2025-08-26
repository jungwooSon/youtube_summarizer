"""
YouTube 텍스트 변환기 실행 파일 빌드 스크립트
PyInstaller를 사용하여 독립 실행 파일(.exe)을 생성합니다.
"""

import sys
import subprocess
import os
from pathlib import Path

def install_pyinstaller():
    """PyInstaller 설치"""
    print("PyInstaller를 설치하는 중...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        print("✅ PyInstaller 설치 완료")
        return True
    except subprocess.CalledProcessError:
        print("❌ PyInstaller 설치 실패")
        return False

def create_spec_file():
    """PyInstaller 설정 파일 생성"""
    spec_content = """
# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('modules', 'modules'),
        ('config.py', '.'),
    ],
    hiddenimports=[
        'streamlit',
        'faster_whisper',
        'yt_dlp',
        'openai',
        'loguru',
        'pydub',
        'tiktoken',
        'tqdm',
        'psutil',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
"""
    
    with open("youtube_converter.spec", "w", encoding="utf-8") as f:
        f.write(spec_content)
    
    print("✅ 설정 파일(youtube_converter.spec) 생성 완료")

def build_exe():
    """실행 파일 빌드"""
    print("실행 파일을 빌드하는 중... (시간이 오래 걸릴 수 있습니다)")
    try:
        subprocess.check_call([
            "pyinstaller", 
            "--onefile",
            "--name=YouTube_텍스트_변환기",
            "--add-data=modules;modules",
            "--add-data=config.py;.",
            "--hidden-import=streamlit",
            "--hidden-import=faster_whisper", 
            "--hidden-import=yt_dlp",
            "--hidden-import=openai",
            "--hidden-import=loguru",
            "--hidden-import=pydub",
            "--hidden-import=tiktoken",
            "--hidden-import=tqdm",
            "--hidden-import=psutil",
            "app.py"
        ])
        print("✅ 실행 파일 빌드 완료!")
        print("📁 dist 폴더에서 'YouTube_텍스트_변환기.exe'를 찾을 수 있습니다.")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ 빌드 실패: {e}")
        return False

def main():
    print("🚀 YouTube 텍스트 변환기 실행 파일 생성")
    print("=" * 50)
    
    # PyInstaller 설치 확인
    try:
        import PyInstaller
        print("✅ PyInstaller가 이미 설치되어 있습니다.")
    except ImportError:
        if not install_pyinstaller():
            return
    
    # 실행 파일 빌드
    if build_exe():
        print("\n" + "=" * 50)
        print("🎉 성공적으로 완료되었습니다!")
        print("📁 dist/YouTube_텍스트_변환기.exe 파일을 실행하세요.")
        print("\n💡 사용법:")
        print("   1. YouTube_텍스트_변환기.exe를 더블클릭")
        print("   2. 브라우저가 자동으로 열립니다")
        print("   3. 유튜브 링크를 입력하고 변환을 시작하세요")

if __name__ == "__main__":
    main() 