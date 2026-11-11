@echo off
cd /d "%~dp0"
python -m uv run streamlit run src/linesim/app.py
