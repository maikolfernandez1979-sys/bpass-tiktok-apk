import os
import subprocess
import time
from urllib.parse import quote
from flask import Flask, Response, jsonify, request, send_file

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
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Ccircle cx='32' cy='32' r='30' fill='%23c8102e' stroke='%231d4ed8' stroke-width='4'/%3E%3Ccircle cx='32' cy='32' r='18' fill='none' stroke='%23ffffff' stroke-opacity='0.35' stroke-width='1.5'/%3E%3Ccircle cx='32' cy='32' r='9' fill='none' stroke='%23ffffff' stroke-opacity='0.35' stroke-width='1.5'/%3E%3Cpath d='M32 2v60M2 32h60M11 11l42 42M53 11L11 53' stroke='%23ffffff' stroke-opacity='0.35' stroke-width='1.5'/%3E%3Cpolygon points='12,24 27,29 24,37' fill='%23ffffff' stroke='%23111827' stroke-width='2'/%3E%3Cpolygon points='52,24 37,29 40,37' fill='%23ffffff' stroke='%23111827' stroke-width='2'/%3E%3C/svg%3E" />
  <style>
    :root {
      --spidey-red: #dc2626;
      --spidey-crimson: #991b1b;
      --spidey-blue: #1d4ed8;
      --spidey-navy: #090d16;
      --panel-bg: rgba(13, 18, 32, 0.88);
      --text-main: #f8fafc;
      --text-muted: #cbd5e1;
      --accent-glow: rgba(239, 68, 68, 0.35);
    }

    * { box-sizing: border-box; }

    @keyframes webDrift {
      0% { transform: translate3d(0, 0, 0) scale(1); }
      50% { transform: translate3d(-18px, 14px, 0) scale(1.04); }
      100% { transform: translate3d(0, 0, 0) scale(1); }
    }

    @keyframes cardEnter {
      0% { opacity: 0; transform: translateY(18px) scale(0.985); }
      100% { opacity: 1; transform: translateY(0) scale(1); }
    }

    @keyframes pulseWeb {
      0%, 100% { box-shadow: 0 0 0 0 var(--accent-glow), 0 10px 24px rgba(29, 78, 216, 0.35); }
      50% { box-shadow: 0 0 24px 4px var(--accent-glow), 0 12px 28px rgba(220, 38, 38, 0.45); }
    }

    @keyframes badgeFloat {
      0%, 100% { transform: translateY(0px); }
      50% { transform: translateY(-3px); }
    }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      color: var(--text-main);
      background: radial-gradient(circle at 15% 15%, rgba(220, 38, 38, 0.28), transparent 42%),
                  radial-gradient(circle at 85% 20%, rgba(29, 78, 216, 0.32), transparent 45%),
                  linear-gradient(160deg, #070a12 0%, var(--spidey-navy) 55%, #111827 100%);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      overflow-x: hidden;
      position: relative;
    }

    .web-layer {
      position: fixed;
      inset: -10%;
      pointer-events: none;
      z-index: 0;
      opacity: 0.22;
      background-image:
        repeating-radial-gradient(circle at 50% 50%, transparent 0, transparent 36px, rgba(255,255,255,0.14) 37px, transparent 38px),
        conic-gradient(from 0deg at 50% 50%, rgba(255,255,255,0.18) 0deg 2deg, transparent 2deg 45deg, rgba(255,255,255,0.18) 45deg 47deg, transparent 47deg 90deg, rgba(255,255,255,0.18) 90deg 92deg, transparent 92deg 135deg, rgba(255,255,255,0.18) 135deg 137deg, transparent 137deg 180deg, rgba(255,255,255,0.18) 180deg 182deg, transparent 182deg 225deg, rgba(255,255,255,0.18) 225deg 227deg, transparent 227deg 270deg, rgba(255,255,255,0.18) 270deg 272deg, transparent 272deg 315deg, rgba(255,255,255,0.18) 315deg 317deg, transparent 317deg 360deg);
      animation: webDrift 14s ease-in-out infinite;
    }

    .card {
      position: relative;
      z-index: 1;
      width: 100%;
      max-width: 560px;
      background: var(--panel-bg);
      backdrop-filter: blur(12px);
      border: 1px solid rgba(239, 68, 68, 0.35);
      border-top: 4px solid var(--spidey-red);
      border-radius: 20px;
      padding: 28px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.65);
      animation: cardEnter 0.55s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    .top-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
    }

    .mode-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.06em;
      background: linear-gradient(90deg, rgba(220, 38, 38, 0.25), rgba(29, 78, 216, 0.3));
      border: 1px solid rgba(248, 113, 113, 0.45);
      color: #fecaca;
      animation: badgeFloat 3.2s ease-in-out infinite;
    }

    .web-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #ef4444;
      box-shadow: 0 0 10px #ef4444;
    }

    h1 {
      margin: 0 0 8px;
      font-size: 28px;
      line-height: 1.15;
      background: linear-gradient(90deg, #ffffff 0%, #fca5a5 55%, #93c5fd 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    p.sub {
      margin: 0 0 22px;
      color: var(--text-muted);
      font-size: 14px;
      line-height: 1.5;
    }

    label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      color: #e2e8f0;
      margin-bottom: 8px;
    }

    input[type="url"], select {
      width: 100%;
      padding: 13px 14px;
      border-radius: 12px;
      border: 1px solid rgba(148, 163, 184, 0.28);
      background: rgba(15, 23, 42, 0.85);
      color: #ffffff;
      font-size: 14px;
      margin-bottom: 16px;
      transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
    }

    input[type="url"]:focus, select:focus {
      outline: none;
      border-color: #ef4444;
      box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.25);
      transform: translateY(-1px);
    }

    button {
      width: 100%;
      padding: 14px 18px;
      border: none;
      border-radius: 12px;
      font-size: 15px;
      font-weight: 700;
      color: #ffffff;
      cursor: pointer;
      background: linear-gradient(135deg, var(--spidey-red) 0%, var(--spidey-crimson) 48%, var(--spidey-blue) 100%);
      transition: transform 0.18s ease, filter 0.18s ease;
      animation: pulseWeb 3.5s ease-in-out infinite;
    }

    button:hover {
      transform: translateY(-2px) scale(1.01);
      filter: brightness(1.08);
    }

    button:active {
      transform: translateY(0) scale(0.99);
    }

    #status {
      margin-top: 18px;
      font-size: 14px;
      line-height: 1.5;
      color: #e2e8f0;
      min-height: 22px;
    }

    .download-link {
      display: inline-block;
      margin-top: 10px;
      padding: 10px 14px;
      border-radius: 10px;
      background: rgba(29, 78, 216, 0.28);
      border: 1px solid rgba(147, 197, 253, 0.45);
      color: #bfdbfe;
      text-decoration: none;
      font-weight: 600;
      transition: background 0.2s ease, transform 0.2s ease;
    }

    .download-link:hover {
      background: rgba(220, 38, 38, 0.35);
      transform: translateX(2px);
    }

    @media (prefers-reduced-motion: reduce) {
      .web-layer, .card, button, .mode-badge {
        animation: none !important;
      }
    }
  </style>
</head>
<body>
  <div class="web-layer" aria-hidden="true"></div>
  <main class="card">
    <div class="top-bar">
      <span class="mode-badge"><span class="web-dot"></span>SPIDER-MODE</span>
      <span style="font-size:12px;color:#94a3b8;">Telarana lista</span>
    </div>
    <h1>bpss tiktok</h1>
    <p class="sub">Descarga videos de TikTok en maxima resolucion con audio o extrae el audio en MP3 de forma rapida.</p>
    <form id="dlForm">
      <label for="url">Enlace de TikTok</label>
      <input id="url" name="url" type="url" placeholder="https://www.tiktok.com/@usuario/video/..." required />

      <label for="formato">Formato de salida</label>
      <select id="formato" name="formato">
        <option value="video">Video HD sin marca de agua (MP4)</option>
        <option value="audio">Solo audio de alta calidad (MP3)</option>
      </select>

      <button type="submit" id="btnSubmit">Lanzar Descarga</button>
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
      statusEl.innerHTML = "Lanzando telarana y procesando descarga...";

      try {
        const res = await fetch("/api/download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url, formato })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          statusEl.innerHTML = "Error: " + (data.error || "No se pudo completar la descarga.");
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

