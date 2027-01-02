"""Generador de imágenes propio: se usa cuando se acaba el cupo gratis de Cloudflare y Gemini."""
import json, os, subprocess, sys
from pathlib import Path
from ..util import log

VENV = Path("/tmp/imgvenv")


def pintar(trabajos, carpeta):
    """trabajos: [{prompt, salida, semilla}]. Instala el entorno la primera vez (~3 min) y pinta (~2-4 min por imagen)."""
    py = VENV / "bin" / "python"
    if not py.exists():
        log("🎨 Instalando el generador de imágenes propio…")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q", "torch", "--index-url", "https://download.pytorch.org/whl/cpu"], check=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q", "diffusers<0.37", "transformers<5", "accelerate", "safetensors", "pillow", "numpy"], check=True)
    f = Path(carpeta) / "pintar.json"
    f.write_text(json.dumps([{**t, "salida": str(t["salida"])} for t in trabajos], ensure_ascii=False), encoding="utf-8")
    pr = subprocess.Popen([str(py), str(Path(__file__).parent / "pintar.py"), str(f)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, "HF_HUB_DISABLE_PROGRESS_BARS": "1"})
    cola = []
    import threading
    primera = threading.Event()
    def vigilar():
        if not primera.wait(20 * 60) and pr.poll() is None:
            pr.kill()
    threading.Thread(target=vigilar, daemon=True).start()
    for l in pr.stdout:
        cola = (cola + [l])[-25:]
        if l.startswith("imagen"):
            primera.set()
        if l.startswith(("imagen", "modelo")):
            log("🎨", l.strip())
    if pr.wait() != 0 and not primera.is_set():
        raise RuntimeError("A GitHub le tocó un computador muy lento para pintar; el piloto lo reintenta en otro")
    if pr.returncode != 0:
        raise RuntimeError("El generador propio falló: " + "".join(cola)[-700:])
