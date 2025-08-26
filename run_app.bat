@echo off
echo ================================
echo   YouTube Text Converter
echo ================================
echo.
echo Starting the program...
echo Browser will open automatically.
echo.
echo To exit, close this window or press Ctrl+C.
echo ================================
echo.

REM Activate virtual environment if exists
if exist "venv\Scripts\activate.bat" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
)

REM Run Streamlit and auto-open browser
echo Starting Streamlit server...
echo Browser will open automatically in a few seconds...

REM Run Streamlit in background
start /b streamlit run app.py --server.headless=false --server.port=8501 --browser.gatherUsageStats=false

REM Wait for server to start (3 seconds)
timeout /t 3 /nobreak >nul

REM Force open browser (backup)
start http://localhost:8501

echo.
echo ================================
echo   Program is running!
echo   Browser should open automatically
echo   If not, go to: http://localhost:8501
echo ================================
echo.
echo Press any key to close this window...

pause 