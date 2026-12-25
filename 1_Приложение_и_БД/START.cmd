@echo off
cd /d "%~dp0PCBuilderApp"
python app.py
if errorlevel 1 (
    py -3 app.py
)
if errorlevel 1 (
    echo Error starting PCBuilderApp. Run: pip install -r requirements.txt
    pause
)
