"""Ejecución local: python run_local.py  (abre la aplicación en http://localhost:8501)."""
import subprocess
import sys

subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", "8501"], check=False)
