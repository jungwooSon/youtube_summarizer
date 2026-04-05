"""
설치 마법사(setup.exe) 생성 스크립트

1. PyInstaller로 PyQt6 데스크톱 앱을 단일 exe로 빌드
2. Inno Setup 6으로 설치 마법사(setup.exe) 생성

사용법:
  python build_installer.py

필요 조건:
  - Python 패키지: pyinstaller, (프로젝트 requirements.txt)
  - 설치 마법사 생성 시: Inno Setup 6 설치
    https://jrsoftware.org/isdl.php
    설치 후 build_installer.py를 다시 실행하면 installer_output 폴더에 setup.exe가 생성됩니다.
"""

import os
import sys
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DIST_EXE = PROJECT_ROOT / "dist" / "YouTube_텍스트_변환기.exe"
SPEC_FILE = PROJECT_ROOT / "pyqt_installer.spec"
INNO_SCRIPT = PROJECT_ROOT / "installer.iss"

# Inno Setup 6 ISCC.exe 검색 경로 (64비트/32비트)
INNO_PATHS = [
    Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
    Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
]


def install_pyinstaller() -> bool:
    """PyInstaller 설치"""
    print("PyInstaller를 설치하는 중...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "pyinstaller"],
            cwd=PROJECT_ROOT,
        )
        print("  PyInstaller 설치 완료")
        return True
    except subprocess.CalledProcessError:
        print("  PyInstaller 설치 실패")
        return False


def ensure_pyinstaller() -> bool:
    """PyInstaller 존재 여부 확인 후 없으면 설치"""
    try:
        import PyInstaller  # noqa: F401
        print("PyInstaller 사용 가능")
        return True
    except ImportError:
        return install_pyinstaller()


def run_pyinstaller() -> bool:
    """PyInstaller로 dist/YouTube_텍스트_변환기.exe 빌드"""
    if not SPEC_FILE.exists():
        print(f"스펙 파일이 없습니다: {SPEC_FILE}")
        return False
    print("PyInstaller로 실행 파일 빌드 중... (수 분 소요될 수 있습니다)")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC_FILE)],
            cwd=PROJECT_ROOT,
        )
        if not DIST_EXE.exists():
            print(f"빌드 완료되었으나 exe를 찾을 수 없습니다: {DIST_EXE}")
            return False
        print(f"  빌드 완료: {DIST_EXE}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"  PyInstaller 빌드 실패: {e}")
        return False


def find_iscc():
    """Inno Setup 컴파일러(iscc) 경로 반환"""
    for p in INNO_PATHS:
        if p.exists():
            return p
    return None


def run_inno_setup() -> bool:
    """Inno Setup으로 installer.iss 컴파일 → setup.exe 생성"""
    iscc = find_iscc()
    if not iscc:
        print("\n[설치 마법사 생성 건너뜀] Inno Setup 6이 설치되어 있지 않습니다.")
        print("  setup.exe를 만들려면:")
        print("  1. https://jrsoftware.org/isdl.php 에서 Inno Setup 6 설치")
        print("  2. 이 스크립트를 다시 실행하거나, 아래 명령을 직접 실행:")
        print(f"     \"C:\\Program Files (x86)\\Inno Setup 6\\ISCC.exe\" \"{INNO_SCRIPT}\"")
        return False
    if not DIST_EXE.exists():
        print("  dist 폴더에 exe가 없어 설치 마법사를 만들 수 없습니다. 위 PyInstaller 빌드를 먼저 완료하세요.")
        return False
    print("Inno Setup으로 설치 마법사 생성 중...")
    try:
        subprocess.check_call([str(iscc), str(INNO_SCRIPT)], cwd=PROJECT_ROOT)
        out_dir = PROJECT_ROOT / "installer_output"
        setup_exe = out_dir / "YouTube_텍스트_변환기_Setup.exe"
        if setup_exe.exists():
            print(f"  설치 파일 생성 완료: {setup_exe}")
        else:
            print(f"  컴파일 완료. 출력 폴더 확인: {out_dir}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"  Inno Setup 컴파일 실패: {e}")
        return False


def main() -> None:
    print("=" * 60)
    print("  YouTube 텍스트 변환기 - 설치 마법사(setup.exe) 빌드")
    print("=" * 60)

    if not ensure_pyinstaller():
        sys.exit(1)

    if not run_pyinstaller():
        sys.exit(1)

    run_inno_setup()

    print()
    print("=" * 60)
    print("  배포용 파일:")
    print(f"    - 단일 실행 파일: {DIST_EXE}")
    out_setup = PROJECT_ROOT / "installer_output" / "YouTube_텍스트_변환기_Setup.exe"
    if out_setup.exists():
        print(f"    - 설치 마법사: {out_setup}")
        print("  위 setup.exe를 다른 PC에 배포하면 설치 마법사 형태로 설치할 수 있습니다.")
    print("=" * 60)


if __name__ == "__main__":
    main()
