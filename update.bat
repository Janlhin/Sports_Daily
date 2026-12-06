@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
python run.py
if errorlevel 1 (
  echo [WARN] run.py 返回非零，请查看 data\run.log
)
