import os
import shutil
import subprocess
import tempfile
from flask import Blueprint, jsonify, request, send_file

bp_prueba_bucle = Blueprint("bp_prueba_bucle", __name__)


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


@bp_prueba_bucle.route("/api/test-bucle-hd", methods=["POST"])
def test_bucle_hd():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return jsonify({
            "estado": "ERROR",
            "detalle": "ffmpeg o ffprobe no estan disponibles en el entorno.",
        }), 500

    archivo_base = request.files.get("archivo")
    archivo_audio = request.files.get("audio")

    if not archivo_base or not archivo_base.filename:
        return jsonify({
            "estado": "ERROR",
            "detalle": "Falta el archivo base (foto, imagen o clip).",
        }), 400

    if not archivo_audio or not archivo_audio.filename:
        return jsonify({
            "estado": "ERROR",
            "detalle": "Falta el archivo de audio.",
        }), 400

    tmp_dir = tempfile.mkdtemp(prefix="bpss_render_bucle_")
    try:
        ext_base = os.path.splitext(archivo_base.filename)[1].lower()
        ext_audio = os.path.splitext(archivo_audio.filename)[1].lower() or ".mp3"

        ruta_base = os.path.join(tmp_dir, f"base{ext_base}")
        ruta_audio = os.path.join(tmp_dir, f"audio{ext_audio}")
        ruta_salida = os.path.join(tmp_dir, "salida_bucle_audio_HD.mp4")

        archivo_base.save(ruta_base)
        archivo_audio.save(ruta_audio)

        dur_seg = _duracion_audio(ruta_audio)

        if ext_base in {".jpg", ".jpeg", ".png", ".webp"}:
            cmd = [
                "ffmpeg", "-y", "-loop", "1", "-framerate", "30",
                "-i", ruta_base, "-i", ruta_audio,
                "-t", str(dur_seg),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "256k",
                "-shortest", ruta_salida,
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-stream_loop", "-1",
                "-i", ruta_base, "-i", ruta_audio,
                "-t", str(dur_seg),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "256k",
                "-shortest", ruta_salida,
            ]

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not os.path.exists(ruta_salida):
            return jsonify({
                "estado": "ERROR",
                "detalle": f"ffmpeg fallo con codigo {proc.returncode}.",
                "stderr": proc.stderr[-800:],
            }), 500

        return send_file(
            ruta_salida,
            mimetype="video/mp4",
            as_attachment=True,
            download_name="bucle_audio_HD.mp4",
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)