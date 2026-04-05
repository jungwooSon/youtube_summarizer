@echo off
chcp 65001 >nul
echo YouTube 텍스트 변환기 - 설치 마법사(setup.exe) 빌드
echo.
python build_installer.py
pause
