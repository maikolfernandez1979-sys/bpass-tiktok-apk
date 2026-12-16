"""Parche 2 para /api/motion (Foto animada).

Arregla que la descarga fallaba con "Video not available" aunque el boton normal
'Descargar' si funcionaba con el mismo enlace.

Cambios en app.py (solo dentro de api_motion):
  1) Intento 1: opciones simples de yt-dlp (las mismas del respaldo de /api/download).
     Intento 2: las opciones de la app (con sus cabeceras propias).
  2) Mensaje de error mas claro cuando TikTok responde "Video not available".

Uso:  python parche_motion_2.py
Respalda app.py en Backups/motion2_<fecha>/ antes de tocar nada.
Es seguro correrlo dos veces.
"""
import os
import shutil
import sys
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(BASE, "app.py")

OLD_DL = '''        ydl_opts = _bpss_build_ydl_opts({
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "merge_output_format": "mp4",
            "outtmpl": out_tmpl,
        })
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
        except Exception:
            fallback_opts = _bpss_build_ydl_opts({"format": "best[ext=mp4]/best", "outtmpl": out_tmpl})
            with yt_dlp.YoutubeDL(fallback_opts) as ydl:
                info = ydl.extract_info(url, download=True)
'''

NEW_DL = '''        # Intento 1: opciones simples de yt-dlp (las mismas del respaldo de /api/download).
        # Intento 2: opciones de la app (con sus cabeceras propias).
        intentos = [
            {
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "format": "best[ext=mp4]/best",
                "outtmpl": out_tmpl,
            },
            _bpss_build_ydl_opts({
                "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "merge_output_format": "mp4",
                "outtmpl": out_tmpl,
            }),
        ]
        info = None
        ultimo_error = None
        for opts in intentos:
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                ultimo_error = None
                break
            except Exception as exc_dl:
                ultimo_error = exc_dl
                for fn in os.listdir(work_dir):
                    if fn.startswith("src."):
                        try:
                            os.remove(os.path.join(work_dir, fn))
                        except OSError:
                            pass
        if ultimo_error is not None:
            raise ultimo_error
'''

OLD_EXC = '''    except Exception:
        log.exception("Error en /api/motion (%s)", url)
        return jsonify({"ok": False, "error": "No se pudo procesar este enlace. Verifica el enlace e intenta de nuevo."}), 400
'''

NEW_EXC = '''    except Exception as exc_motion:
        log.exception("Error en /api/motion (%s)", url)
        if "Video not available" in str(exc_motion):
            msg = "TikTok no dejo descargar este enlace desde el servidor (puede ser una publicacion de fotos o estar restringida)."
        else:
            msg = "No se pudo procesar este enlace. Verifica el enlace e intenta de nuevo."
        return jsonify({"ok": False, "error": msg}), 400
'''


def main():
    if not os.path.isfile(APP):
        print("FALTA_ARCHIVO:", APP)
        return 1
    with open(APP, "r", encoding="utf-8") as f:
        txt = f.read()

    if "Intento 1: opciones simples" in txt:
        print("app.py: el parche 2 ya estaba aplicado (sin cambios)")
        return 0
    if '"/api/motion"' not in txt:
        print("NO_MATCH: app.py no tiene /api/motion. Aplica primero aplicar_motion_photo.py")
        return 1
    if txt.count(OLD_DL) != 1:
        print("NO_MATCH_DESCARGA: no encontre el bloque de descarga de /api/motion (quizas lo editaste a mano)")
        return 1
    if txt.count(OLD_EXC) != 1:
        print("NO_MATCH_ERROR: no encontre el bloque de error de /api/motion")
        return 1

    carpeta = os.path.join(BASE, "Backups", "motion2_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(carpeta, exist_ok=True)
    shutil.copy2(APP, os.path.join(carpeta, "app.py"))
    print("Respaldo en:", carpeta)

    txt = txt.replace(OLD_DL, NEW_DL, 1).replace(OLD_EXC, NEW_EXC, 1)
    with open(APP, "w", encoding="utf-8") as f:
        f.write(txt)
    print("Actualizado: app.py")
    print("LISTO. Sube los cambios con git y prueba de nuevo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
