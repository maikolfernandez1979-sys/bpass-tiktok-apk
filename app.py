import os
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
  <title>Descargador BPSS-HDY</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #0b0d17; color: #f3f4f6; margin: 0; padding: 20px; }
    .card { max-width: 520px; margin: 24px auto; background: #141829; border: 1px solid #28304d; border-radius: 16px; padding: 22px; }
    .badge { display: inline-block; font-size: 0.75rem; padding: 4px 10px; border-radius: 999px; background: #1e293b; color: #7dd3fc; margin-bottom: 12px; }
    h1 { margin: 0 0 6px; font-size: 1.45rem; }
    p.sub { margin: 0 0 18px; color: #94a3b8; font-size: 0.92rem; }
    label { display: block; font-size: 0.88rem; color: #cbd5e1; margin-bottom: 6px; }
    input, select { width: 100%; box-sizing: border-box; padding: 12px; border-radius: 10px; border: 1px solid #334155; background: #0f1322; color: #fff; margin-bottom: 14px; font-size: 0.95rem; }
    button { width: 100%; padding: 13px; border-radius: 12px; border: 0; background: linear-gradient(90deg, #38bdf8, #a855f7); color: #090d16; font-weight: 700; font-size: 1rem; cursor: pointer; }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    #estado { margin-top: 14px; padding: 12px; border-radius: 10px; background: #0f1322; border: 1px solid #242c47; font-size: 0.9rem; white-space: pre-wrap; word-break: break-word; }
    a.dl { display: inline-block; margin-top: 10px; padding: 10px 14px; border-radius: 10px; background: #22c55e; color: #052e16; text-decoration: none; font-weight: 700; }
  </style>
</head>
<body>
  <div class="card">
    <div class="badge">FFmpeg: LISTO · MAX RES</div>
    <h1>Descargador BPSS-HDY</h1>
    <p class="sub">Maxima resolucion con audio o MP3 directo.</p>

    <label for="url">Enlace</label>
    <input id="url" type="url" placeholder="https://vt.tiktok.com/...">

    <label for="formato">Formato</label>
    <select id="formato">
      <option value="video">Maxima resolucion MP4 con audio</option>
      <option value="audio">Solo audio MP3</option>
    </select>

    <button id="btnDesc" onclick="iniciarDescarga()">Descargar</button>
    <div id="estado">Listo.</div>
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
        ? "Extrayendo audio MP3..."
        : "Descargando en maxima calidad y uniendo audio...";

      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 75000);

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
          btn.disabled = false;
          return;
        }

        est.innerHTML = "Archivo listo: <b>" + data.filename + "</b><br><a class='dl' href='" + data.download_url + "' download>Guardar archivo</a>";
      } catch (err) {
        clearTimeout(timer);
        if (err.name === "AbortError") {
          est.textContent = "Tiempo agotado en el servidor (TikTok tardo demasiado o bloqueo la peticion). Intenta de nuevo o prueba con otro enlace.";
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

@app.route("/api/download", methods=["POST"])
def api_download():
    payload = request.get_json(silent=True) or {}
    url = (payload.get("url") or "").strip()
    mode = (payload.get("mode") or "video").strip().lower()
    if not url:
        return jsonify({"ok": False, "error": "URL requerida"}), 400

    out_dir = os.path.join(BASE_DIR, "downloads")
    os.makedirs(out_dir, exist_ok=True)
    antes = set(os.listdir(out_dir))

    plantilla = os.path.join(out_dir, "%(id)s.%(ext)s")
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--no-warnings",
        "--socket-timeout", "20",
        "--retries", "2",
        "-o", plantilla,
    ]
    if mode == "audio":
        cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
    else:
        cmd += ["-f", "bv*+ba/b", "--merge-output-format", "mp4"]
    cmd.append(url)

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=65)
    except subprocess.TimeoutExpired:
        return jsonify({"ok": False, "error": "yt-dlp excedio el tiempo limite (65s)"}), 504
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    if proc.returncode != 0:
        salida = (proc.stderr or proc.stdout or "Error en yt-dlp").strip().splitlines()
        msg = salida[-1] if salida else "Error en yt-dlp"
        return jsonify({"ok": False, "error": msg}), 400

    candidatos = []
    for f in os.listdir(out_dir):
        full = os.path.join(out_dir, f)
        if not os.path.isfile(full) or f.endswith(".part") or f.endswith(".ytdl"):
            continue
        if f not in antes or os.path.getmtime(full) >= 0:
            candidatos.append(full)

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