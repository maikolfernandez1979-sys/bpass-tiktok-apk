import os
import time
import tempfile
import subprocess
from urllib.parse import quote
from flask import Flask, request, jsonify, send_file, Response

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIRS = [
    os.path.join(BASE_DIR, "downloads"),
    os.path.join(BASE_DIR, "tmp"),
    tempfile.gettempdir(),
    "/tmp",
    BASE_DIR,
]

for _d in (os.path.join(BASE_DIR, "downloads"), os.path.join(BASE_DIR, "tmp")):
    os.makedirs(_d, exist_ok=True)

HTML_PAGE = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Descargador BPSS-HDY · Spider-Verse</title>
  <style>
    :root {
      --bg-deep: #070b19;
      --card-bg: #10172f;
      --card-border: #e11d48;
      --accent-red: #e11d48;
      --accent-red-dark: #9f1239;
      --accent-blue: #2563eb;
      --accent-cyan: #38bdf8;
      --text-main: #f8fafc;
      --text-muted: #94a3b8;
    }
    body {
      font-family: system-ui, -apple-system, sans-serif;
      background:
        radial-gradient(circle at top right, rgba(37, 99, 235, 0.22), transparent 45%),
        radial-gradient(circle at bottom left, rgba(225, 29, 72, 0.24), transparent 50%),
        repeating-linear-gradient(45deg, rgba(148, 163, 184, 0.03) 0px, rgba(148, 163, 184, 0.03) 1px, transparent 1px, transparent 18px),
        repeating-linear-gradient(-45deg, rgba(148, 163, 184, 0.03) 0px, rgba(148, 163, 184, 0.03) 1px, transparent 1px, transparent 18px),
        var(--bg-deep);
      color: var(--text-main);
      margin: 0;
      padding: 20px;
      min-height: 100vh;
    }
    .card {
      max-width: 520px;
      margin: 24px auto;
      background: linear-gradient(180deg, rgba(16, 23, 47, 0.96), rgba(11, 16, 34, 0.98));
      border: 2px solid var(--card-border);
      box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.35), 0 18px 40px rgba(0, 0, 0, 0.6);
      border-radius: 18px;
      padding: 22px;
    }
    .badge {
      display: inline-block;
      font-size: 0.75rem;
      font-weight: 700;
      padding: 5px 11px;
      border-radius: 999px;
      background: linear-gradient(90deg, rgba(225, 29, 72, 0.25), rgba(37, 99, 235, 0.3));
      border: 1px solid rgba(244, 63, 94, 0.6);
      color: #fecdd3;
      margin-bottom: 12px;
      letter-spacing: 0.03em;
    }
    h1 {
      margin: 0 0 6px;
      font-size: 1.5rem;
      color: #ffffff;
      text-shadow: 0 2px 12px rgba(225, 29, 72, 0.45);
    }
    p.sub {
      margin: 0 0 18px;
      color: var(--text-muted);
      font-size: 0.92rem;
    }
    label {
      display: block;
      font-size: 0.88rem;
      color: #e2e8f0;
      margin-bottom: 6px;
      font-weight: 600;
    }
    input, select {
      width: 100%;
      box-sizing: border-box;
      padding: 12px;
      border-radius: 10px;
      border: 1px solid #1e3a8a;
      background: #090e1f;
      color: #fff;
      margin-bottom: 14px;
      font-size: 0.95rem;
    }
    input:focus, select:focus {
      outline: none;
      border-color: var(--accent-red);
      box-shadow: 0 0 0 2px rgba(225, 29, 72, 0.25);
    }
    button {
      width: 100%;
      padding: 13px;
      border-radius: 12px;
      border: 1px solid #fb7185;
      background: linear-gradient(90deg, var(--accent-red), var(--accent-blue));
      color: #ffffff;
      font-weight: 800;
      font-size: 1rem;
      cursor: pointer;
      letter-spacing: 0.02em;
    }
    button:hover {
      background: linear-gradient(90deg, var(--accent-red-dark), #1d4ed8);
    }
    button:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }
    #estado {
      margin-top: 14px;
      padding: 12px;
      border-radius: 10px;
      background: #090e1f;
      border: 1px solid #1e293b;
      font-size: 0.9rem;
      white-space: pre-wrap;
      word-break: break-word;
    }
    a.dl {
      display: inline-block;
      margin-top: 10px;
      padding: 10px 14px;
      border-radius: 10px;
      background: linear-gradient(90deg, #e11d48, #be123c);
      color: #ffffff;
      text-decoration: none;
      font-weight: 700;
      border: 1px solid #fda4af;
    }
  </style>
</head>
<body>
  <div class="card">
    <div class="badge">SPIDER-MODE · FFMPEG LISTO · MAX RES</div>
    <h1>Descargador BPSS-HDY</h1>
    <p class="sub">Maxima resolucion con audio o MP3 directo con estilo aracnido.</p>

    <label for="url">Enlace</label>
    <input id="url" type="url" placeholder="https://vt.tiktok.com/...">

    <label for="formato">Formato</label>
    <select id="formato">
      <option value="video">Maxima resolucion MP4 con audio</option>
      <option value="audio">Solo audio MP3</option>
    </select>

    <button id="btnDesc" onclick="iniciarDescarga()">Lanzar Descarga</button>
    <div id="estado">Telaraña lista.</div>
  </div>

  <script>
    async function iniciarDescarga() {
      const url = document.getElementById("url").value.trim();
      const mode = document.getElementById("formato").value;
      const btn = document.getElementById("btnDesc");
      const est = document.getElementById("estado");

      if (!url) {
        est.textContent = "Pega un enlace valido de TikTok.";
        return;
      }

      btn.disabled = true;
      est.textContent = mode === "audio"
        ? "Extrayendo audio MP3 en maxima calidad (con reintento automatico)..."
        : "Descargando en maxima resolucion y uniendo audio (con reintento automatico)...";

      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 105000);

      try {
        const res = await fetch("/api/download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: url, mode: mode }),
          signal: controller.signal
        });
        clearTimeout(timer);

        const text = await res.text();
        let data = {};
        try { data = JSON.parse(text); } catch (_) { data = { ok: false, error: text || "Respuesta invalida del servidor" }; }

        if (!res.ok || !data.ok) {
          est.textContent = "No se pudo completar: " + (data.error || ("HTTP " + res.status));
          return;
        }

        est.innerHTML = "Archivo listo: <b>" + data.filename + "</b><br><a class='dl' href='" + data.download_url + "' download>Guardar archivo</a>";
      } catch (err) {
        clearTimeout(timer);
        if (err.name === "AbortError") {
          est.textContent = "Tiempo agotado en el servidor tras los reintentos. Intenta de nuevo en unos segundos.";
        } else {
          est.textContent = "Error de conexion: " + err.message;
        }
      } finally {
        btn.disabled = false;
      }
    }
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