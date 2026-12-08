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
  <title>Bpss TikToks</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #0e0e14; color: #f3f4f6; margin: 0; padding: 24px; }
    .box { max-width: 640px; margin: 40px auto; background: #181824; border: 1px solid #2d2d42; border-radius: 14px; padding: 24px; }
    h1 { margin-top: 0; font-size: 1.5rem; color: #c084fc; }
    input { width: 100%; box-sizing: border-box; padding: 12px 14px; border-radius: 10px; border: 1px solid #3a3a54; background: #0f0f17; color: #fff; margin-bottom: 12px; }
    .row { display: flex; gap: 10px; flex-wrap: wrap; }
    button { padding: 11px 16px; border-radius: 10px; border: 0; background: #9333ea; color: #fff; font-weight: 600; cursor: pointer; }
    button:hover { background: #7e22ce; }
    #estado { margin-top: 16px; padding: 12px; border-radius: 10px; background: #11111a; white-space: pre-wrap; font-size: 0.92rem; }
    a.dl { display: inline-block; margin-top: 10px; padding: 10px 14px; background: #16a34a; color: #fff; text-decoration: none; border-radius: 8px; font-weight: 600; }
  </style>
</head>
<body>
  <div class="box">
    <h1>Bpss TikToks</h1>
    <input id="url" type="url" placeholder="Pega aqui el enlace de TikTok...">
    <div class="row">
      <button onclick="procesar('video')">Descargar Video</button>
      <button onclick="procesar('audio')">Descargar Audio (MP3)</button>
    </div>
    <div id="estado">Listo para procesar.</div>
  </div>
  <script>
    async function procesar(tipo) {
      const url = document.getElementById("url").value.trim();
      const est = document.getElementById("estado");
      if (!url) { est.textContent = "Ingresa un enlace valido."; return; }
      est.textContent = "Procesando enlace...";
      try {
        const res = await fetch("/api/download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: url, mode: tipo })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          est.textContent = "Error: " + (data.error || "No se pudo procesar");
          return;
        }
        est.innerHTML = "Listo: " + data.filename + "<br><a class='dl' href='" + data.download_url + "' download>Guardar archivo</a>";
      } catch (e) {
        est.textContent = "Error de red: " + e.message;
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
    plantilla = os.path.join(out_dir, "%(title).60s-%(id)s.%(ext)s")
    cmd = ["yt-dlp", "--no-playlist", "-o", plantilla]
    if mode == "audio":
        cmd += ["-x", "--audio-format", "mp3"]
    cmd.append(url)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "Error ejecutando yt-dlp").strip().splitlines()[-1]
        return jsonify({"ok": False, "error": msg}), 400
    archivos = [
        os.path.join(out_dir, f) for f in os.listdir(out_dir)
        if os.path.isfile(os.path.join(out_dir, f)) and not f.endswith(".part")
    ]
    if not archivos:
        return jsonify({"ok": False, "error": "No se genero archivo final"}), 500
    archivo_reciente = max(archivos, key=os.path.getmtime)
    nombre_final = os.path.basename(archivo_reciente)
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