@echo off
cd /d "%~dp0"
echo Starting Swift MT103 ^> ISO 20022 Transformer...
echo Dashboard: http://localhost:7074
python app.py
pause
