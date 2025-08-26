@echo off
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

echo Checking if Streamlit is available...
where streamlit >nul 2>&1
if %errorLevel% neq 0 (
    echo ERROR: Streamlit not found. Please run 설치하기.bat first.
    pause
    exit /b 1
)

echo.
echo Starting YouTube Text Converter...
echo.
echo [1/3] Starting Streamlit server...

REM Streamlit 서버를 백그라운드에서 시작 (자동 브라우저 실행 비활성화)
start /b streamlit run app.py --server.port=8501 --server.headless=true --browser.gatherUsageStats=false

echo [2/3] Waiting for server to start...
REM 서버 시작까지 대기 (최대 10초)
set /a count=0
:wait_loop
timeout /t 1 /nobreak >nul
set /a count+=1
netstat -an | find "8501" | find "LISTENING" >nul 2>&1
if %errorLevel% == 0 goto server_ready
if %count% geq 10 goto server_timeout
goto wait_loop

:server_ready
echo [3/3] Opening browser...

REM 기본 브라우저로 열기
start http://localhost:8501

REM 브라우저가 열렸는지 확인 (3초 대기)
timeout /t 3 /nobreak >nul

echo.
echo ================================
echo      SUCCESS!
echo ================================
echo.
echo ✅ Server is running on: http://localhost:8501
echo ✅ Browser should be open now
echo.
echo To stop the server: Close this window or press Ctrl+C
echo.
echo Available browsers if auto-open fails:
echo   - Chrome: chrome http://localhost:8501
echo   - Edge: msedge http://localhost:8501
echo   - Firefox: firefox http://localhost:8501
echo.
goto keep_running

:server_timeout
echo.
echo ================================
echo      WARNING
echo ================================
echo.
echo ⚠️  Server startup timed out (10 seconds)
echo ⚠️  Trying to open browser anyway...
echo.
start http://localhost:8501
echo.
echo If the page doesn't load:
echo   1. Wait a few more seconds
echo   2. Refresh the page (F5)
echo   3. Check if port 8501 is available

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