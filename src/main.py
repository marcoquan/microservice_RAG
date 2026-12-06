import sys
import os
import platform
import subprocess
from pathlib import Path



def main():
    current_dir = Path(__file__).resolve().parent
    src_dir = current_dir.parent
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    from src.common import settings

    env = os.environ.copy()
    env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{env.get('PYTHONPATH', '')}"

    app_target = "orchestrator.app:app"

    print(f"Avvio su OS: {platform.system()}")

    if platform.system() == "Windows":
        # --- LOGICA WINDOWS (Uvicorn) ---
        print("Rilevato Windows: Utilizzo Uvicorn diretto.")
        host, port = settings.bind.split(":")

        cmd = [
            "uvicorn",
            app_target,
            "--host", host,
            "--port", port,
            "--reload"  # Utile in dev su Windows
        ]
        cmd.extend(["--log-level", settings.loglevel.lower()])

    else:
        # --- LOGICA LINUX/MAC (Gunicorn) ---
        print("Rilevato Unix-like: Utilizzo Gunicorn.")
        cmd = [
            "gunicorn",
            app_target,
            "-c", "python:common.configs.gunicorn_config"
        ]

    try:
        print(f"Esecuzione comando: {' '.join(cmd)}")
        subprocess.run(cmd, env=env, check=True)
    except KeyboardInterrupt:
        print("\nInterrotto dall'utente.")
    except subprocess.CalledProcessError as e:
        print(f"Errore durante l'esecuzione: {e}")
        sys.exit(e.returncode)
    except Exception as e:
        print(f"Errore imprevisto: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()