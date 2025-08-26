@echo off
chcp 949 >nul 2>&1
echo ================================
echo   YouTube Text Converter Setup
echo ================================
echo.
echo Installing required packages and creating desktop shortcut...
echo.

REM Check admin privileges
net session >nul 2>&1
if %errorLevel% == 0 (
    echo [OK] Running with admin privileges
) else (
    echo [WARNING] Running with user privileges (create shortcut manually if needed)
)

echo.
echo [INFO] Installing required Python packages...
echo.

REM pip 업그레이드
python -m pip install --upgrade pip

REM Install packages from requirements.txt
if exist "requirements.txt" (
    echo Installing packages from requirements.txt...
    pip install -r requirements.txt
) else (
    echo requirements.txt not found. Installing packages manually...
    pip install streamlit yt-dlp faster-whisper openai python-dotenv loguru pydub tiktoken tqdm psutil
)

echo.
echo [OK] Package installation completed!
echo.

REM Create desktop shortcut using PowerShell
echo [INFO] Creating desktop shortcut...

powershell -Command "& {$WshShell = New-Object -comObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut([System.IO.Path]::Combine([Environment]::GetFolderPath('Desktop'), 'YouTube Text Converter.lnk')); $Shortcut.TargetPath = '%~dp0브라우저_자동실행.bat'; $Shortcut.WorkingDirectory = '%~dp0'; $Shortcut.Description = 'Convert YouTube videos to text with auto browser launch'; $Shortcut.Save()}"

if %errorLevel% == 0 (
    echo [OK] Desktop shortcut created successfully!
) else (
    echo [WARNING] Failed to create desktop shortcut. Please create manually.
)

echo.
echo ================================
echo        Installation Complete!
echo ================================
echo.
echo How to use:
echo   1. Double-click 'YouTube Text Converter' icon on desktop
echo   2. Or double-click one of these files in this folder:
echo      - '브라우저_자동실행.bat' (BEST - Advanced auto-launch)
echo      - 'run_app.bat' (English messages)
echo      - '실행하기.bat' (Korean messages)
echo   3. Browser will open automatically
echo   4. Enter YouTube link when webpage loads
echo.
echo Notes:
echo   - Internet connection required
echo   - First run may take time to download AI models
echo   - Longer videos take more processing time
echo.

pause 