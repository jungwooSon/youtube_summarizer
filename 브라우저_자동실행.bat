@echo off
setlocal enabledelayedexpansion
chcp 949 >nul 2>&1
echo ================================
echo   YouTube Text Converter
echo   [Advanced Browser Auto-Launch]
echo ================================
echo.

REM 가상환경 활성화 (있는 경우)
if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
)

echo [1/4] Checking dependencies...
where streamlit >nul 2>&1
if %errorLevel% neq 0 (
    echo ERROR: Streamlit not found. Please run 설치하기.bat first.
    pause
    exit /b 1
)

REM pydub 만 Python 3.13 호환성 확인
echo Checking Python version compatibility...
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo Python version: %PYTHON_VERSION%

REM Python 3.13에서 pyaudioop 문제 경고
echo %PYTHON_VERSION% | findstr "3.13" >nul
if %errorLevel% == 0 (
    echo.
    echo WARNING: Python 3.13 detected - some audio features may have limitations
    echo This is expected and the application will still work normally.
    echo.
)

echo.
echo Starting YouTube Text Converter...
echo.

REM 포트 충돌 검사 및 해결
echo [2/5] Checking port availability...
call :find_available_port
if %errorLevel% neq 0 exit /b 1

echo [3/5] Starting Streamlit server on port %SERVER_PORT%...

REM Streamlit 서버를 백그라운드에서 시작 (자동 브라우저 실행 비활성화)
start /b streamlit run app.py --server.port=%SERVER_PORT% --server.headless=true --browser.gatherUsageStats=false

echo [4/5] Waiting for server to start...
REM 서버 시작까지 대기 (최대 15초)
set /a count=0
:wait_loop
timeout /t 1 /nobreak >nul
set /a count+=1
netstat -an | find "%SERVER_PORT%" | find "LISTENING" >nul 2>&1
if %errorLevel% == 0 goto server_ready
if %count% geq 15 goto server_timeout
goto wait_loop

:server_ready
echo [5/5] Opening browser...

REM 기본 브라우저로 열기
start http://localhost:%SERVER_PORT%

REM 브라우저가 열렸는지 확인 (3초 대기)
timeout /t 3 /nobreak >nul

echo.
echo ================================
echo      SUCCESS!
echo ================================
echo.
echo ✅ Server is running on: http://localhost:%SERVER_PORT%
echo ✅ Browser should be open now
echo.
echo NOTE: You may see audio processing warnings - this is normal
echo       and doesn't affect the core functionality.
echo.
echo To stop the server: Close this window or press Ctrl+C
echo.
echo Available browsers if auto-open fails:
echo   - Chrome: chrome http://localhost:%SERVER_PORT%
echo   - Edge: msedge http://localhost:%SERVER_PORT%
echo   - Firefox: firefox http://localhost:%SERVER_PORT%
echo.
echo Common startup messages (these are normal):
echo   - "pydub 임포트 실패: No module named 'pyaudioop'"
echo   - "notion-client 라이브러리가 설치되지 않았습니다"
echo   These warnings don't prevent normal operation.
echo.
goto keep_running

:server_timeout
echo.
echo ================================
echo      WARNING
echo ================================
echo.
echo ⚠️  Server startup timed out (15 seconds)
echo ⚠️  Trying to open browser anyway...
echo.
start http://localhost:%SERVER_PORT%
echo.
echo If the page doesn't load:
echo   1. Wait a few more seconds for full startup
echo   2. Refresh the page (F5)
echo   3. Check Windows Firewall settings
echo   4. Check if port %SERVER_PORT% is available
echo   5. Try different browser if Chrome fails
echo.
echo Expected warnings during startup:
echo   - Audio processing module warnings are normal
echo   - Core text conversion features will work fine

:keep_running
echo.
echo Press any key to stop the server and exit...
pause

REM 서버 종료
echo.
echo Stopping server...
taskkill /f /im streamlit.exe >nul 2>&1
echo Server stopped.
timeout /t 2 /nobreak >nul

goto :eof

REM ===============================================
REM 포트 충돌 감지 및 해결 함수
REM ===============================================
:find_available_port
set SERVER_PORT=8501

REM 8501 포트 사용 중인지 확인
netstat -an | find "8501" | find "LISTENING" >nul 2>&1
if %errorLevel% neq 0 (
    echo ✅ Port 8501 is available - using default port
    set SERVER_PORT=8501
    exit /b 0
)

echo.
echo ⚠️  WARNING: Port 8501 is already in use!
echo ⚠️  Another application is running on port 8501
echo.

REM 8501 포트를 사용 중인 프로세스 확인
echo Checking what's using port 8501...
for /f "tokens=5" %%a in ('netstat -aon ^| find "8501" ^| find "LISTENING"') do (
    set PID=%%a
    for /f "tokens=1" %%b in ('tasklist /fi "PID eq %%a" /fo csv /nh ^| findstr /v "INFO:"') do (
        set PROCESS_NAME=%%b
        set PROCESS_NAME=!PROCESS_NAME:"=!
        echo   → Process: !PROCESS_NAME! (PID: %%a^)
    )
)

echo.
echo Please choose an option:
echo   [1] Kill existing process and use port 8501
echo   [2] Use alternative port (8502-8510)
echo   [3] Cancel
echo.
set /p USER_CHOICE="Enter your choice (1-3): "

if "%USER_CHOICE%"=="1" goto kill_and_use_8501
if "%USER_CHOICE%"=="2" goto find_alternative_port
if "%USER_CHOICE%"=="3" goto cancel_startup

echo Invalid choice. Using alternative port...
goto find_alternative_port

:kill_and_use_8501
echo.
echo Attempting to stop processes using port 8501...
for /f "tokens=5" %%a in ('netstat -aon ^| find "8501" ^| find "LISTENING"') do (
    echo Stopping process with PID %%a...
    taskkill /f /pid %%a >nul 2>&1
    if !errorLevel! == 0 (
        echo ✅ Process stopped successfully
    ) else (
        echo ❌ Failed to stop process - you may need to stop it manually
    )
)

timeout /t 2 /nobreak >nul
netstat -an | find "8501" | find "LISTENING" >nul 2>&1
if %errorLevel% == 0 (
    echo ❌ Port 8501 still in use - switching to alternative port
    goto find_alternative_port
) else (
    echo ✅ Port 8501 is now available
    set SERVER_PORT=8501
    exit /b 0
)

:find_alternative_port
echo.
echo 🔍 Finding alternative port...
for /L %%i in (8502,1,8510) do (
    netstat -an | find "%%i" | find "LISTENING" >nul 2>&1
    if !errorLevel! neq 0 (
        echo ✅ Found available port: %%i
        set SERVER_PORT=%%i
        exit /b 0
    )
)

echo ❌ No available ports found in range 8502-8510
echo Please manually stop applications using these ports or try again later.
exit /b 1

:cancel_startup
echo.
echo ❌ Startup cancelled by user
exit /b 1 