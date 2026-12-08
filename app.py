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
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23090b10' stroke='%23eab308' stroke-width='4'/%3E%3Cpolygon points='32,16 44,28 32,48 20,28' fill='%23eab308'/%3E%3C/svg%3E" />
  <style>
    :root {
      --bg-base: #07080d;
      --bg-grad-a: rgba(234, 179, 8, 0.22);
      --bg-grad-b: rgba(126, 34, 206, 0.25);
      --panel-bg: rgba(13, 15, 24, 0.90);
      --border-main: rgba(234, 179, 8, 0.50);
      --accent-top: #eab308;
      --btn-grad-a: #7e22ce;
      --btn-grad-b: #ca8a04;
      --text-main: #f8fafc;
      --text-muted: #cbd5e1;
      --label-color: #fde047;
      --badge-bg: rgba(126, 34, 206, 0.25);
      --badge-border: rgba(234, 179, 8, 0.45);
      --badge-color: #fef08a;
      --thumb-border: #eab308;
    }

    body[data-theme="titans"] {
      --bg-base: #070b14;
      --bg-grad-a: rgba(37, 99, 235, 0.26);
      --bg-grad-b: rgba(220, 38, 38, 0.22);
      --panel-bg: rgba(12, 18, 34, 0.90);
      --border-main: rgba(59, 130, 246, 0.55);
      --accent-top: #ef4444;
      --btn-grad-a: #2563eb;
      --btn-grad-b: #dc2626;
      --label-color: #93c5fd;
      --badge-bg: rgba(37, 99, 235, 0.25);
      --badge-border: rgba(147, 197, 253, 0.45);
      --badge-color: #bfdbfe;
      --thumb-border: #ef4444;
    }

    body[data-theme="spider"] {
      --bg-base: #070a12;
      --bg-grad-a: rgba(220, 38, 38, 0.28);
      --bg-grad-b: rgba(29, 78, 216, 0.30);
      --panel-bg: rgba(13, 18, 32, 0.90);
      --border-main: rgba(239, 68, 68, 0.50);
      --accent-top: #dc2626;
      --btn-grad-a: #dc2626;
      --btn-grad-b: #1d4ed8;
      --label-color: #fca5a5;
      --badge-bg: rgba(220, 38, 38, 0.25);
      --badge-border: rgba(248, 113, 113, 0.45);
      --badge-color: #fecaca;
      --thumb-border: #ef4444;
    }

    body[data-theme="sa"] {
      --bg-base: #0b0908;
      --bg-grad-a: rgba(234, 88, 12, 0.25);
      --bg-grad-b: rgba(22, 163, 74, 0.22);
      --panel-bg: rgba(16, 13, 11, 0.91);
      --border-main: rgba(251, 191, 36, 0.55);
      --accent-top: #ea580c;
      --btn-grad-a: #ea580c;
      --btn-grad-b: #15803d;
      --text-main: #fef3c7;
      --text-muted: #d6c7b2;
      --label-color: #fbbf24;
      --badge-bg: rgba(22, 163, 74, 0.24);
      --badge-border: rgba(74, 222, 128, 0.50);
      --badge-color: #86efac;
      --thumb-border: #fbbf24;
    }

    body[data-theme="minimal"] {
      --bg-base: #09090b;
      --bg-grad-a: rgba(255, 255, 255, 0.03);
      --bg-grad-b: rgba(255, 255, 255, 0.02);
      --panel-bg: #111114;
      --border-main: #27272a;
      --accent-top: #71717a;
      --btn-grad-a: #27272a;
      --btn-grad-b: #3f3f46;
      --text-main: #f4f4f5;
      --text-muted: #a1a1aa;
      --label-color: #d4d4d8;
      --badge-bg: #18181b;
      --badge-border: #27272a;
      --badge-color: #d4d4d8;
      --thumb-border: #3f3f46;
    }

    * { box-sizing: border-box; }

    @keyframes bgShift {
      0% { transform: scale(1.04) translate3d(0px, 0px, 0px); }
      50% { transform: scale(1.10) translate3d(-16px, -10px, 0px); }
      100% { transform: scale(1.04) translate3d(0px, 0px, 0px); }
    }

    @keyframes spiderSwing {
      0%, 100% { transform: translate3d(0px, 0px, 0px) rotate(-3deg); }
      50% { transform: translate3d(14px, -12px, 0px) rotate(4deg); }
    }

    @keyframes thumbPulse {
      0%, 100% { transform: translateY(0px); }
      50% { transform: translateY(-3px); }
    }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      color: var(--text-main);
      background: var(--bg-base);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      position: relative;
      overflow-x: hidden;
    }

    .bg-photo {
      position: fixed;
      inset: 0;
      z-index: 0;
      background-size: cover;
      background-position: center 22%;
      opacity: 0.34;
      filter: contrast(1.1) saturate(1.15);
      animation: bgShift 16s ease-in-out infinite;
    }

    body[data-theme="batman"] .bg-photo {
      background-image: url("https://encrypted-tbn3.gstatic.com/licensed-image?q=tbn:ANd9GcSWnIF2wzpxtH6QQIE2nIxpBBr6OZMvadpMCghjLWY0NCLK0v5x7kIZw-zg9-AXn8oCf5d1_SVpWmHDv3w");
    }

    body[data-theme="titans"] .bg-photo {
      background-image: url("https://encrypted-tbn0.gstatic.com/licensed-image?q=tbn:ANd9GcR-dmf876eLYE8kqVyFFNHPBEW__WFKTCSlr0ZsxgZY-F3T2ZTcNMAm5q_Be_EDDDu4gxz3xYYYjfYFBxs");
    }

    body[data-theme="spider"] .bg-photo {
      background-image: url("https://encrypted-tbn2.gstatic.com/licensed-image?q=tbn:ANd9GcSDJv3bCM2o7Ekkb671kFyvUyquA-rjTX7SX6BPrn4Vg9Vjrc4__bTp3ruQZ0znxnCJxaUMBolXP1H1YNA");
      animation: bgShift 12s ease-in-out infinite, spiderSwing 6s ease-in-out infinite;
    }

    body[data-theme="sa"] .bg-photo {
      background-image: url("https://encrypted-tbn1.gstatic.com/licensed-image?q=tbn:ANd9GcQ5091KrFAA7_CmLnouIeqK_cc90e1JukpCQL7nxfNWHvU4rT5-LHOjYTV9IkzmHxDQIuDQhP6hwk7uhXU");
    }

    body[data-theme="minimal"] .bg-photo {
      background-image: none;
      opacity: 0;
      animation: none;
    }

    .bg-overlay {
      position: fixed;
      inset: 0;
      z-index: 0;
      background:
        radial-gradient(circle at 20% 20%, var(--bg-grad-a), transparent 48%),
        radial-gradient(circle at 80% 25%, var(--bg-grad-b), transparent 50%),
        linear-gradient(180deg, rgba(7, 8, 13, 0.72) 0%, rgba(7, 8, 13, 0.92) 100%);
    }

    .card {
      position: relative;
      z-index: 1;
      width: 100%;
      max-width: 560px;
      background: var(--panel-bg);
      border: 1px solid var(--border-main);
      border-top: 4px solid var(--accent-top);
      border-radius: 16px;
      padding: 26px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.72);
    }

    .top-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }

    .theme-badge {
      display: inline-block;
      padding: 5px 11px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 700;
      background: var(--badge-bg);
      border: 1px solid var(--badge-border);
      color: var(--badge-color);
    }

    .theme-select {
      width: auto;
      min-width: 175px;
      margin-bottom: 0;
      padding: 8px 11px;
      border-radius: 8px;
      font-size: 13px;
      border: 1px solid var(--border-main);
      background: rgba(15, 17, 26, 0.95);
      color: var(--text-main);
    }

    .header-main {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 14px;
    }

    .mini-photo {
      width: 64px;
      height: 64px;
      border-radius: 10px;
      object-fit: cover;
      object-position: top center;
      border: 2px solid var(--thumb-border);
      flex-shrink: 0;
      animation: thumbPulse 3.6s ease-in-out infinite;
    }

    body[data-theme="spider"] .mini-photo {
      animation: thumbPulse 2.4s ease-in-out infinite, spiderSwing 4.5s ease-in-out infinite;
    }

    body[data-theme="minimal"] .mini-photo,
    body[data-theme="minimal"] .theme-badge {
      display: none;
    }

    h1 {
      margin: 0;
      font-size: 30px;
      line-height: 1.1;
    }

    p.sub {
      margin: 0 0 20px;
      color: var(--text-muted);
      font-size: 14px;
      line-height: 1.5;
    }

    label.field-label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      color: var(--label-color);
      margin-bottom: 8px;
    }

    input[type="url"], select.field-select {
      width: 100%;
      padding: 13px 14px;
      border-radius: 10px;
      border: 1px solid var(--border-main);
      background: rgba(15, 18, 28, 0.92);
      color: #ffffff;
      font-size: 14px;
      margin-bottom: 16px;
    }

    button.submit-btn {
      width: 100%;
      padding: 14px 18px;
      border: none;
      border-radius: 10px;
      font-size: 15px;
      font-weight: 700;
      color: #ffffff;
      cursor: pointer;
      background: linear-gradient(135deg, var(--btn-grad-a) 0%, var(--btn-grad-b) 100%);
    }

    #status {
      margin-top: 18px;
      font-size: 14px;
      line-height: 1.5;
      min-height: 22px;
    }

    .download-link {
      display: inline-block;
      margin-top: 10px;
      padding: 10px 14px;
      border-radius: 8px;
      background: rgba(37, 99, 235, 0.25);
      border: 1px solid rgba(147, 197, 253, 0.5);
      color: #ffffff;
      text-decoration: none;
      font-weight: 600;
    }
  </style>
</head>
<body data-theme="batman">
  <div class="bg-photo" aria-hidden="true"></div>
  <div class="bg-overlay" aria-hidden="true"></div>

  <main class="card">
    <div class="top-bar">
      <span class="theme-badge" id="themeBadge">Ciudad Gotica + Joker</span>
      <select id="themeSelector" class="theme-select" aria-label="Tema">
        <option value="batman">Batman + Joker</option>
        <option value="titans">Jovenes Titanes</option>
        <option value="spider">Spider-Man</option>
        <option value="sa">GTA San Andreas</option>
        <option value="minimal">Oscuro</option>
      </select>
    </div>

    <div class="header-main">
      <h1>bpss tiktok</h1>
      <img id="miniPhoto" class="mini-photo" src="https://encrypted-tbn3.gstatic.com/licensed-image?q=tbn:ANd9GcSWnIF2wzpxtH6QQIE2nIxpBBr6OZMvadpMCghjLWY0NCLK0v5x7kIZw-zg9-AXn8oCf5d1_SVpWmHDv3w" alt="Miniatura" />
    </div>

    <p class="sub" id="subText">Descarga videos de TikTok en maxima resolucion o extrae el audio en MP3.</p>

    <form id="dlForm">
      <label class="field-label" for="url">Enlace de TikTok</label>
      <input id="url" name="url" type="url" placeholder="https://www.tiktok.com/@usuario/video/..." required />

      <label class="field-label" for="formato">Formato de salida</label>
      <select id="formato" name="formato" class="field-select">
        <option value="video">Video HD sin marca de agua (MP4)</option>
        <option value="audio">Solo audio de alta calidad (MP3)</option>
      </select>

      <button type="submit" id="btnSubmit" class="submit-btn">Iniciar Descarga</button>
    </form>
    <div id="status"></div>
  </main>

  <script>
    const THEMES = {
      batman: {
        badge: "Ciudad Gotica + Joker",
        sub: "Descarga videos de TikTok en maxima resolucion o extrae el audio en MP3.",
        img: "https://encrypted-tbn3.gstatic.com/licensed-image?q=tbn:ANd9GcSWnIF2wzpxtH6QQIE2nIxpBBr6OZMvadpMCghjLWY0NCLK0v5x7kIZw-zg9-AXn8oCf5d1_SVpWmHDv3w"
      },
      titans: {
        badge: "Jovenes Titanes",
        sub: "Descarga videos de TikTok en maxima resolucion o extrae el audio en MP3.",
        img: "https://encrypted-tbn0.gstatic.com/licensed-image?q=tbn:ANd9GcR-dmf876eLYE8kqVyFFNHPBEW__WFKTCSlr0ZsxgZY-F3T2ZTcNMAm5q_Be_EDDDu4gxz3xYYYjfYFBxs"
      },
      spider: {
        badge: "Spider-Man",
        sub: "Descarga videos de TikTok en maxima resolucion o extrae el audio en MP3.",
        img: "https://encrypted-tbn2.gstatic.com/licensed-image?q=tbn:ANd9GcSDJv3bCM2o7Ekkb671kFyvUyquA-rjTX7SX6BPrn4Vg9Vjrc4__bTp3ruQZ0znxnCJxaUMBolXP1H1YNA"
      },
      sa: {
        badge: "Grove Street",
        sub: "Descarga videos de TikTok en maxima resolucion o extrae el audio en MP3.",
        img: "https://encrypted-tbn1.gstatic.com/licensed-image?q=tbn:ANd9GcQ5091KrFAA7_CmLnouIeqK_cc90e1JukpCQL7nxfNWHvU4rT5-LHOjYTV9IkzmHxDQIuDQhP6hwk7uhXU"
      },
      minimal: {
        badge: "",
        sub: "Descarga videos en MP4 o extrae audio en MP3.",
        img: ""
      }
    };

    const bodyEl = document.body;
    const selectorEl = document.getElementById("themeSelector");
    const badgeEl = document.getElementById("themeBadge");
    const subEl = document.getElementById("subText");
    const miniEl = document.getElementById("miniPhoto");

    function applyTheme(key) {
      const cfg = THEMES[key] ? key : "batman";
      const data = THEMES[cfg];
      bodyEl.setAttribute("data-theme", cfg);
      selectorEl.value = cfg;
      badgeEl.textContent = data.badge;
      subEl.textContent = data.sub;
      if (data.img) { miniEl.src = data.img; }
      try { localStorage.setItem("bpss_theme", cfg); } catch (e) {}
    }

    let saved = "batman";
    try { saved = localStorage.getItem("bpss_theme") || "batman"; } catch (e) {}
    applyTheme(saved);

    selectorEl.addEventListener("change", (e) => applyTheme(e.target.value));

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

