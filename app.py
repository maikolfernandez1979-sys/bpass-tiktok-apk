import os
import subprocess
import time
from urllib.parse import quote
from flask import Flask, Response, jsonify, request, send_file

import base64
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

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIRS = [
    os.path.join(BASE_DIR, "downloads"),
    "/tmp/downloads",
    "/tmp",
]

HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>bpss tiktok</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23070b14' stroke='%23ef4444' stroke-width='4'/%3E%3Ccircle cx='32' cy='32' r='16' fill='none' stroke='%233b82f6' stroke-width='4'/%3E%3Cpath d='M22 24h20M32 24v22' stroke='%23ffffff' stroke-width='4' stroke-linecap='round'/%3E%3C/svg%3E" />
  <style>
    * { box-sizing: border-box; }
    @keyframes ttPan {
      0% { transform: scale(1.04) translate3d(0, 0, 0); }
      50% { transform: scale(1.10) translate3d(-14px, -10px, 0); }
      100% { transform: scale(1.04) translate3d(0, 0, 0); }
    }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      color: #f8fafc;
      background: #070b14;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      position: relative;
      overflow-x: hidden;
    }
    .tt-bg {
      position: fixed;
      inset: 0;
      z-index: 0;
      background-image: url("https://encrypted-tbn0.gstatic.com/licensed-image?q=tbn:ANd9GcR-dmf876eLYE8kqVyFFNHPBEW__WFKTCSlr0ZsxgZY-F3T2ZTcNMAm5q_Be_EDDDu4gxz3xYYYjfYFBxs");
      background-size: cover;
      background-position: center 20%;
      opacity: 0.36;
      animation: ttPan 15s ease-in-out infinite;
    }
    .tt-shade {
      position: fixed;
      inset: 0;
      z-index: 0;
      background: linear-gradient(180deg, rgba(7, 11, 20, 0.72) 0%, rgba(7, 11, 20, 0.92) 100%);
    }
    .tt-card {
      position: relative;
      z-index: 1;
      width: 100%;
      max-width: 560px;
      background: rgba(12, 18, 34, 0.90);
      border: 1px solid rgba(59, 130, 246, 0.55);
      border-top: 4px solid #ef4444;
      border-radius: 16px;
      padding: 26px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.72);
    }
    .tt-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
    }
    .tt-thumb {
      width: 64px;
      height: 64px;
      border-radius: 10px;
      object-fit: cover;
      object-position: top center;
      border: 2px solid #ef4444;
      flex-shrink: 0;
    }
    h1 { margin: 0; font-size: 30px; line-height: 1.1; }
    p.sub { margin: 0 0 20px; color: #cbd5e1; font-size: 14px; line-height: 1.5; }
    label { display: block; font-size: 13px; font-weight: 600; color: #93c5fd; margin-bottom: 8px; }
    input[type="url"], select {
      width: 100%;
      padding: 13px 14px;
      border-radius: 10px;
      border: 1px solid rgba(59, 130, 246, 0.45);
      background: rgba(12, 18, 34, 0.94);
      color: #ffffff;
      font-size: 14px;
      margin-bottom: 16px;
    }
    button {
      width: 100%;
      padding: 14px 18px;
      border: none;
      border-radius: 10px;
      font-size: 15px;
      font-weight: 700;
      color: #ffffff;
      cursor: pointer;
      background: linear-gradient(135deg, #2563eb 0%, #ef4444 100%);
    }
    #status { margin-top: 18px; font-size: 14px; line-height: 1.5; min-height: 22px; }
    .download-link {
      display: inline-block;
      margin-top: 10px;
      padding: 10px 14px;
      border-radius: 8px;
      background: rgba(37, 99, 235, 0.28);
      border: 1px solid rgba(147, 197, 253, 0.5);
      color: #ffffff;
      text-decoration: none;
      font-weight: 600;
    }
  </style>
</head>
<body>
  <div class="tt-bg" aria-hidden="true"></div>
  <div class="tt-shade" aria-hidden="true"></div>
  <main class="tt-card">
    <div class="tt-top">
      <div>
          <h1>bpss tiktok</h1>
      </div>
      <img class="tt-thumb" src="https://encrypted-tbn0.gstatic.com/licensed-image?q=tbn:ANd9GcR-dmf876eLYE8kqVyFFNHPBEW__WFKTCSlr0ZsxgZY-F3T2ZTcNMAm5q_Be_EDDDu4gxz3xYYYjfYFBxs" alt="Jovenes Titanes" />
    </div>
    <p class="sub">Enlace y formato.</p>
    <form id="dlForm">
      <label for="url">Enlace de TikTok</label>
      <input id="url" name="url" type="url" placeholder="https://www.tiktok.com/@usuario/video/..." required />
      <label for="formato">Formato de salida</label>
      <select id="formato" name="formato">
        <option value="video">Video HD sin marca de agua (MP4)</option>
        <option value="audio">Solo audio de alta calidad (MP3)</option>
      </select>
      <button type="submit" id="btnSubmit">Iniciar Descarga</button>
    </form>
    <div id="status"></div>
  </main>
  <script>
    const form = document.getElementById("dlForm");
    const statusEl = document.getElementById("status");
    const btnEl = document.getElementById("btnSubmit");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const url = document.getElementById("url").value.trim();
      const formato = document.getElementById("formato").value;
      if (!url) return;
      btnEl.disabled = true;
      statusEl.innerHTML = "Procesando enlace...";
      try {
        const res = await fetch("/api/download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url, formato })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          statusEl.innerHTML = "Error: " + ((data.error || "").includes("10231") ? "TikTok bloqueo la solicitud desde el servidor (codigo 10231). Revisa el enlace o configura TIKTOK_COOKIES_B64." : (data.error || "No se pudo completar la descarga."));
        } else if (data.download_url) {
          statusEl.innerHTML = "Listo: <a class='download-link' href='" + data.download_url + "'>Descargar archivo</a>";
        } else {
          statusEl.innerHTML = "Completado.";
        }
      } catch (err) {
        statusEl.innerHTML = "Error de red al conectar con el servidor.";
      } finally {
        btnEl.disabled = false;
      }
    });
  </script>
</body>
</html>
"""



@app.route("/", methods=["GET"])
def inicio():
    return Response(HTML_PAGE, mimetype="text/html; charset=utf-8")

@app.route("/bpss-hdy", methods=["GET"])
def salud():
    return jsonify({"ok": True, "status": "healthy"}), 200

def _resolver_archivo(filename):
    nombre = os.path.basename(filename or "")
    if not nombre:
        return None, None
    for carpeta in DOWNLOAD_DIRS:
        if not carpeta:
            continue
        ruta = os.path.abspath(os.path.join(carpeta, nombre))
        if os.path.isfile(ruta):
            return ruta, nombre
    for raiz, dirs, archivos in os.walk(BASE_DIR):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", "venv", ".venv")]
        if nombre in archivos:
            return os.path.abspath(os.path.join(raiz, nombre)), nombre
    return None, nombre

def _limpiar_temporales(out_dir):
    for f in os.listdir(out_dir):
        if f.endswith(".part") or f.endswith(".ytdl") or f.endswith(".temp"):
            try:
                os.remove(os.path.join(out_dir, f))
            except OSError:
                pass

def _ejecutar_ytdlp(cmd, timeout_seg=45):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seg)
        if proc.returncode == 0:
            return True, ""
        salida = (proc.stderr or proc.stdout or "Error en yt-dlp").strip().splitlines()
        return False, (salida[-1] if salida else "Error en yt-dlp")
    except subprocess.TimeoutExpired:
        return False, f"Tiempo agotado ({timeout_seg}s)"
    except Exception as exc:
        return False, str(exc)

@app.route("/api/download", methods=["POST"])
def api_download():
    payload = request.get_json(silent=True) or {}
    url = (payload.get("url") or "").strip()
    mode = (payload.get("mode") or "video").strip().lower()
    if not url:
        return jsonify({"ok": False, "error": "URL requerida"}), 400

    out_dir = os.path.join(BASE_DIR, "downloads")
    os.makedirs(out_dir, exist_ok=True)
    _limpiar_temporales(out_dir)

    plantilla = os.path.join(out_dir, "%(id)s-%(height)sp.%(ext)s")
    base_cmd = [
        "yt-dlp",
        "--no-playlist",
        "--no-warnings",
        "--force-overwrites",
        "--socket-timeout", "15",
        "--retries", "2",
        "--fragment-retries", "2",
        "-o", plantilla,
    ]

    if mode == "audio":
        intentos = [
            base_cmd + ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0", url],
            base_cmd + ["-f", "ba/b", "-x", "--audio-format", "mp3", url],
        ]
    else:
        intentos = [
            base_cmd + ["-f", "bestvideo*+bestaudio/best", "--merge-output-format", "mp4", url],
            base_cmd + ["-f", "bv*+ba/b", "--merge-output-format", "mp4", url],
            base_cmd + ["-f", "best[ext=mp4]/best", url],
        ]

    ultimo_error = "No se pudo descargar el archivo"
    ok_descarga = False

    for idx, cmd in enumerate(intentos):
        _limpiar_temporales(out_dir)
        ok_descarga, ultimo_error = _ejecutar_ytdlp(cmd, timeout_seg=45)
        if ok_descarga:
            break
        if idx < len(intentos) - 1:
            time.sleep(1.5)

    if not ok_descarga:
        return jsonify({"ok": False, "error": ultimo_error}), 400

    candidatos = [
        os.path.join(out_dir, f) for f in os.listdir(out_dir)
        if os.path.isfile(os.path.join(out_dir, f))
        and not f.endswith(".part")
        and not f.endswith(".ytdl")
        and not f.endswith(".temp")
    ]

    if not candidatos:
        return jsonify({"ok": False, "error": "No se genero archivo final"}), 500

    archivo_final = max(candidatos, key=os.path.getmtime)
    nombre_final = os.path.basename(archivo_final)
    return jsonify({
        "ok": True,
        "filename": nombre_final,
        "download_url": "/files/" + quote(nombre_final),
    }), 200

@app.route("/files/<path:filename>", methods=["GET"])
def servir_archivo_descarga(filename):
    ruta, nombre = _resolver_archivo(filename)
    if not ruta or not nombre:
        return jsonify({"ok": False, "error": "Archivo no encontrado"}), 404
    resp = send_file(
        ruta,
        as_attachment=True,
        download_name=nombre,
        max_age=0,
    )
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

