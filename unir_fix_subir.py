import re
from pathlib import Path

p = Path("app.py")
src = p.read_text(encoding="utf-8")

helper = """import base64
import tempfile

def _prepare_cookie_file():
    b64 = os.environ.get("TIKTOK_COOKIES_B64", "").strip()
    if not b64:
        local_cookies = os.path.join(BASE_DIR, "cookies.txt")
        return local_cookies if os.path.exists(local_cookies) else None
    try:
        raw = base64.b64decode(b64)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt", dir="/tmp" if os.path.exists("/tmp") else BASE_DIR)
        tmp.write(raw)
        tmp.close()
        return tmp.name
    except Exception:
        return None
"""

if "_prepare_cookie_file" not in src:
    if "app = Flask(__name__)" in src:
        src = src.replace("app = Flask(__name__)", helper + "\napp = Flask(__name__)", 1)
    else:
        src = helper + "\n" + src

# Inyectar cookie_file en llamadas a yt-dlp si hay lista de comandos cmd con yt-dlp
if "cookie_file = _prepare_cookie_file()" not in src:
    target = 'cmd = ["yt-dlp"'
    if target in src:
        inject = 'cookie_file = _prepare_cookie_file()\n        cmd = ["yt-dlp"'
        src = src.replace(target, inject, 1)

if "--cookies" not in src and "cookie_file" in src:
    src = re.sub(
        r'(cmd\.extend\(\[[^\]]*\]\))',
        r'\1\n        if cookie_file:\n            cmd.extend(["--cookies", cookie_file])',
        src,
        count=1
    )

# Limpiar texto de descripcion largo y mejorar mensaje de error 10231 en frontend
src = src.replace(
    "Descarga videos de TikTok en maxima resolucion o extrae el audio en MP3.",
    "Enlace y formato."
)
src = src.replace(
    '(data.error || "No se pudo completar la descarga.")',
    '((data.error || "").includes("10231") ? "TikTok bloqueo la solicitud desde el servidor (codigo 10231). Revisa el enlace o configura TIKTOK_COOKIES_B64." : (data.error || "No se pudo completar la descarga."))'
)

p.write_text(src, encoding="utf-8")
print("OK: app.py actualizado con soporte de cookies y manejo de 10231")