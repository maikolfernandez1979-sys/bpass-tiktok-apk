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
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%2312100e' stroke='%23f59e0b' stroke-width='4'/%3E%3Ctext x='32' y='42' text-anchor='middle' font-family='Impact,Arial Black,sans-serif' font-size='26' fill='%23fbbf24'%3ESA%3C/text%3E%3C/svg%3E" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Changa+One:ital@0;1&family=Roboto:wght@400;700;900&display=swap" rel="stylesheet" />
  <style>
    :root {
      --sa-gold: #fbbf24;
      --sa-orange: #ea580c;
      --sa-green: #16a34a;
      --sa-dark: #0b0908;
      --sa-panel: rgba(16, 13, 11, 0.90);
      --sa-text: #fef3c7;
      --sa-muted: #d6c7b2;
    }

    * { box-sizing: border-box; }

    @keyframes saPan {
      0% { transform: scale(1.06) translate3d(0px, 0px, 0px); }
      50% { transform: scale(1.12) translate3d(-20px, -12px, 0px); }
      100% { transform: scale(1.06) translate3d(0px, 0px, 0px); }
    }

    @keyframes saFloat {
      0%, 100% { transform: translateY(0px); }
      50% { transform: translateY(-4px); }
    }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Roboto", system-ui, sans-serif;
      color: var(--sa-text);
      background: var(--sa-dark);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      position: relative;
      overflow-x: hidden;
    }

    .sa-bg-photo {
      position: fixed;
      inset: 0;
      z-index: 0;
      background-image: url("https://static.wikia.nocookie.net/esgta/images/d/d3/Carl_Johnson_SA.png/revision/latest?cb=20260403161811");
      background-size: cover;
      background-position: center 20%;
      filter: contrast(1.15) saturate(1.25) brightness(0.45);
      animation: saPan 18s ease-in-out infinite;
    }

    .sa-vignette {
      position: fixed;
      inset: 0;
      z-index: 0;
      background:
        radial-gradient(circle at 50% 20%, rgba(234, 88, 12, 0.25), transparent 55%),
        linear-gradient(180deg, rgba(11, 9, 8, 0.72) 0%, rgba(11, 9, 8, 0.92) 100%);
    }

    .sa-card {
      position: relative;
      z-index: 1;
      width: 100%;
      max-width: 560px;
      background: var(--sa-panel);
      border: 2px solid rgba(251, 191, 36, 0.55);
      border-top: 5px solid var(--sa-orange);
      border-radius: 14px;
      padding: 28px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.8), 0 0 28px rgba(234, 88, 12, 0.25);
    }

    .sa-header-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 16px;
    }

    .sa-cj-thumb {
      width: 68px;
      height: 68px;
      border-radius: 10px;
      object-fit: cover;
      object-position: top center;
      border: 2px solid var(--sa-gold);
      box-shadow: 0 6px 16px rgba(0, 0, 0, 0.65);
      animation: saFloat 3.4s ease-in-out infinite;
      flex-shrink: 0;
    }

    .sa-tag {
      display: inline-block;
      padding: 4px 10px;
      border-radius: 6px;
      background: rgba(22, 163, 74, 0.22);
      border: 1px solid rgba(74, 222, 128, 0.5);
      color: #86efac;
      font-size: 11px;
      font-weight: 900;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      margin-bottom: 6px;
    }

    h1 {
      margin: 0;
      font-family: "Changa One", Impact, sans-serif;
      font-style: italic;
      font-weight: 400;
      font-size: 38px;
      line-height: 1.05;
      letter-spacing: 0.03em;
      color: var(--sa-gold);
      text-shadow: 3px 3px 0 #000000, -1px -1px 0 #000000, 1px -1px 0 #000000, -1px 1px 0 #000000;
    }

    p.sub {
      margin: 0 0 22px;
      color: var(--sa-muted);
      font-size: 14px;
      line-height: 1.5;
    }

    label {
      display: block;
      font-size: 13px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--sa-gold);
      margin-bottom: 8px;
    }

    input[type="url"], select {
      width: 100%;
      padding: 13px 14px;
      border-radius: 8px;
      border: 1px solid rgba(251, 191, 36, 0.35);
      background: rgba(24, 20, 17, 0.95);
      color: #ffffff;
      font-size: 14px;
      margin-bottom: 16px;
    }

    input[type="url"]:focus, select:focus {
      outline: none;
      border-color: var(--sa-gold);
      box-shadow: 0 0 0 3px rgba(251, 191, 36, 0.22);
    }

    button {
      width: 100%;
      padding: 14px 18px;
      border: 2px solid #facc15;
      border-radius: 8px;
      font-family: "Changa One", Impact, sans-serif;
      font-size: 20px;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      color: #ffffff;
      cursor: pointer;
      background: linear-gradient(180deg, #ea580c 0%, #9a3412 100%);
      text-shadow: 2px 2px 0 rgba(0, 0, 0, 0.75);
      transition: transform 0.15s ease, filter 0.15s ease;
    }

    button:hover {
      transform: translateY(-2px);
      filter: brightness(1.1);
    }

    #status {
      margin-top: 18px;
      font-size: 14px;
      line-height: 1.5;
      color: var(--sa-text);
      min-height: 22px;
    }

    .download-link {
      display: inline-block;
      margin-top: 10px;
      padding: 10px 14px;
      border-radius: 8px;
      background: rgba(22, 163, 74, 0.28);
      border: 1px solid #4ade80;
      color: #dcfce7;
      text-decoration: none;
      font-weight: 700;
    }

    @media (prefers-reduced-motion: reduce) {
      .sa-bg-photo, .sa-cj-thumb { animation: none !important; }
    }
  </style>
</head>
<body>
  <div class="sa-bg-photo" aria-hidden="true"></div>
  <div class="sa-vignette" aria-hidden="true"></div>

  <main class="sa-card">
    <div class="sa-header-row">
      <div>
        <span class="sa-tag">Grove Street // SA</span>
        <h1>bpss tiktok</h1>
      </div>
      <img class="sa-cj-thumb" src="https://static.wikia.nocookie.net/esgta/images/d/d3/Carl_Johnson_SA.png/revision/latest?cb=20260403161811" alt="Carl Johnson GTA San Andreas" />
    </div>
    <p class="sub">Descarga videos de TikTok en maxima resolucion o extrae el audio en MP3 al estilo San Andreas.</p>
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
      statusEl.innerHTML = "Procesando enlace en el servidor...";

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

