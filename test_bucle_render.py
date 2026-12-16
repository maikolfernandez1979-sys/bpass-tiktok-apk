import os
import shutil
import subprocess
import tempfile
from flask import Blueprint, jsonify, render_template_string, request, send_file

bp_prueba_bucle = Blueprint("bp_prueba_bucle", __name__)

HTML_PRUEBA_MOVIL = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Prueba Bucle - Bpss TikToks</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 520px; margin: 24px auto; padding: 16px; background: #111; color: #f4f4f4; }
    .box { background: #1c1c1e; padding: 18px; border-radius: 12px; }
    label { display: block; margin-top: 14px; font-weight: bold; }
    input[type="file"] { width: 100%; margin-top: 6px; color: #fff; }
    button { margin-top: 20px; width: 100%; padding: 12px; border: 0; border-radius: 8px; background: #7c3aed; color: #fff; font-size: 16px; font-weight: bold; cursor: pointer; }
    #estado { margin-top: 14px; font-size: 14px; white-space: pre-wrap; color: #cbd5e1; }
  </style>
</head>
<body>
  <div class="box">
    <h2>Bucle hasta fin de audio</h2>
    <p>Sube archivo base y audio desde el celular.</p>
    <form id="formBucle" action="/api/test-bucle-hd" method="post" enctype="multipart/form-data">
      <label for="archivo">Archivo base (foto animada, imagen o clip)</label>
      <input id="archivo" name="archivo" type="file" accept="video/*,image/*" required>

      <label for="audio">Archivo de audio</label>
      <input id="audio" name="audio" type="file" accept="audio/*" required>

      <button type="submit">Generar MP4 en bucle</button>
    </form>
    <div id="estado">Listo.</div>
  </div>
  <script>
    const form = document.getElementById("formBucle");
    const estado = document.getElementById("estado");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      estado.textContent = "Procesando en el servidor...";
      const data = new FormData(form);
      try {
        const res = await fetch("/api/test-bucle-hd", { method: "POST", body: data });
        if (!res.ok) {
          const txt = await res.text();
          estado.textContent = "Error (" + res.status + "): " + txt;
          return;
        }
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "bucle_audio.mp4";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        estado.textContent = "Descargado: bucle_audio.mp4";
      } catch (err) {
        estado.textContent = "Error de red: " + err.message;
      }
    });
  </script>
</body>
</html>
"""


def _duracion_audio(ruta_audio: str) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        ruta_audio,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    dur = float(res.stdout.strip())
    if dur <= 0:
        raise ValueError("Duracion de audio invalida.")
    return dur


@bp_prueba_bucle.route("/prueba-bucle", methods=["GET"])
def vista_prueba_bucle():
    return render_template_string(HTML_PRUEBA_MOVIL)


@bp_prueba_bucle.route("/api/test-bucle-hd", methods=["POST"])
def test_bucle_hd():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return jsonify({
            "estado": "ERROR",
            "detalle": "Falta ffmpeg o ffprobe en el servidor.",
        }), 500

    archivo_base = request.files.get("archivo")
    archivo_audio = request.files.get("audio")

    if not archivo_base or not archivo_base.filename:
        return jsonify({"estado": "ERROR", "detalle": "Falta archivo base."}), 400
    if not archivo_audio or not archivo_audio.filename:
        return jsonify({"estado": "ERROR", "detalle": "Falta archivo de audio."}), 400

    tmp_dir = tempfile.mkdtemp(prefix="bpss_bucle_")
    try:
        ext_base = os.path.splitext(archivo_base.filename)[1].lower()
        ext_audio = os.path.splitext(archivo_audio.filename)[1].lower() or ".mp3"
        ruta_base = os.path.join(tmp_dir, f"base{ext_base}")
        ruta_audio = os.path.join(tmp_dir, f"audio{ext_audio}")
        ruta_salida = os.path.join(tmp_dir, "salida_bucle.mp4")

        archivo_base.save(ruta_base)
        archivo_audio.save(ruta_audio)
        dur_seg = _duracion_audio(ruta_audio)

        es_imagen = ext_base in {".jpg", ".jpeg", ".png", ".webp"}
        cmd = ["ffmpeg", "-y"]
        if es_imagen:
            cmd += ["-loop", "1", "-framerate", "24"]
        else:
            cmd += ["-stream_loop", "-1"]

        cmd += [
            "-i", ruta_base,
            "-i", ruta_audio,
            "-t", str(dur_seg),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-r", "24",
            "-threads", "1",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-ar", "44100",
            "-movflags", "+faststart",
            "-shortest",
            ruta_salida,
        ]

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not os.path.exists(ruta_salida):
            return jsonify({
                "estado": "ERROR",
                "detalle": f"ffmpeg fallo ({proc.returncode}).",
                "stderr": proc.stderr[-600:],
            }), 500

        return send_file(
            ruta_salida,
            mimetype="video/mp4",
            as_attachment=True,
            download_name="bucle_audio.mp4",
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)