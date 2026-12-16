"""Agrega la funcion 'Foto animada' (Motion Photo) a Bpss TikToks.

Que hace:
  1) Respalda app.py, templates/index.html y run_bpss.py en Backups/motion_<fecha>/
  2) app.py: agrega la ruta POST /api/motion
  3) templates/index.html: agrega el boton 'Foto animada' y su codigo JS
  4) run_bpss.py: agrega una prueba de validacion de /api/motion

Requisitos: motion_photo.py debe estar en la misma carpeta que app.py.
Uso:  python aplicar_motion_photo.py
Es seguro correrlo dos veces: si ya esta aplicado, no cambia nada.
"""
import os
import shutil
import sys
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(BASE, "app.py")
HTML = os.path.join(BASE, "templates", "index.html")
RUN = os.path.join(BASE, "run_bpss.py")
MODULE = os.path.join(BASE, "motion_photo.py")

# ---------------------------------------------------------------- app.py
APP_ANCHOR = '@app.route("/api/file/<job_id>/<filename>", methods=["GET"])'

APP_CODE = '''@app.route("/api/motion", methods=["POST"])
def api_motion():
    """Link de TikTok -> Motion Photo (JPG con video dentro) + MP4 corto de respaldo."""
    import tempfile
    from motion_photo import build_motion_photo, make_short_mp4, extract_cover_jpg

    _bpss_cleanup_tmp()
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not is_valid_tiktok_url(url):
        return jsonify({"ok": False, "error": "Pega un enlace valido de TikTok."}), 400

    ffmpeg_bin = _bpss_get_ffmpeg_path()
    if not ffmpeg_bin:
        return jsonify({"ok": False, "error": "ffmpeg no disponible en el servidor."}), 500

    work_dir = tempfile.mkdtemp(prefix="bpss_motion_")
    try:
        import yt_dlp
        out_tmpl = os.path.join(work_dir, "src.%(ext)s")
        ydl_opts = _bpss_build_ydl_opts({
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
        info = info if isinstance(info, dict) else {}
        title = safe_slug(info.get("title") or "", "bpss_tiktok_motion")

        sources = [
            os.path.join(work_dir, fn)
            for fn in os.listdir(work_dir)
            if fn.startswith("src.") and os.path.isfile(os.path.join(work_dir, fn))
        ]
        if not sources:
            return jsonify({"ok": False, "error": "No se pudo descargar el video de este enlace."}), 404
        src = max(sources, key=os.path.getsize)

        short_mp4 = os.path.join(work_dir, "short.mp4")
        cover_jpg = os.path.join(work_dir, "cover.jpg")
        make_short_mp4(ffmpeg_bin, src, short_mp4, seconds=3)
        extract_cover_jpg(ffmpeg_bin, short_mp4, cover_jpg)

        with open(cover_jpg, "rb") as f_jpg:
            jpg_bytes = f_jpg.read()
        with open(short_mp4, "rb") as f_mp4:
            mp4_bytes = f_mp4.read()
        motion_bytes = build_motion_photo(jpg_bytes, mp4_bytes)

        motion_job = uuid.uuid4().hex[:10]
        mp4_job = uuid.uuid4().hex[:10]
        motion_name = title + "_motion.jpg"
        mp4_name = title + "_tiktok.mp4"
        for job, fname, payload in ((motion_job, motion_name, motion_bytes), (mp4_job, mp4_name, mp4_bytes)):
            job_dir = os.path.join(TMP_WORK_DIR, job)
            os.makedirs(job_dir, exist_ok=True)
            with open(os.path.join(job_dir, fname), "wb") as f_out:
                f_out.write(payload)

        return jsonify({
            "ok": True,
            "kind": "motion",
            "title": title,
            "motion_name": motion_name,
            "motion_url": f"/api/file/{motion_job}/{motion_name}",
            "mp4_name": mp4_name,
            "mp4_url": f"/api/file/{mp4_job}/{mp4_name}",
        })
    except ModuleNotFoundError:
        log.exception("Falta una dependencia o motion_photo.py en el servidor")
        return jsonify({"ok": False, "error": "Error de configuracion del servidor."}), 500
    except (ValueError, RuntimeError):
        log.exception("No se pudo armar la foto animada de %s", url)
        return jsonify({"ok": False, "error": "No se pudo armar la foto animada con este video."}), 500
    except Exception:
        log.exception("Error en /api/motion (%s)", url)
        return jsonify({"ok": False, "error": "No se pudo procesar este enlace. Verifica el enlace e intenta de nuevo."}), 400
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


'''

# ---------------------------------------------------------- index.html
HTML_BTN_ANCHOR = '<button type="button" id="bpssMainDownloadBtn" class="main-dl-btn">Descargar</button>'
HTML_BTN_NEW = HTML_BTN_ANCHOR + '\n<button type="button" id="bpssMotionBtn" class="main-dl-btn">Foto animada</button>'

JS_ANCHOR = 'if (mainBtn) mainBtn.addEventListener("click", runMainDownload);'
JS_NEW = JS_ANCHOR + '''

    // ---- Foto animada (Motion Photo) ----
    var motionBtn = document.getElementById("bpssMotionBtn");
    if (motionBtn) {
      motionBtn.addEventListener("click", function () {
        var u = (input && input.value ? input.value : "").trim();
        if (!u) { if (input) input.focus(); return; }
        motionBtn.disabled = true;
        motionBtn.textContent = "Creando foto animada...";
        fetch("/api/motion", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: u })
        })
          .then(parseJsonSafe)
          .then(function (res) {
            var d = res && res.data ? res.data : null;
            if (!d || !d.ok) {
              showMsg((d && d.error) || ("Error HTTP " + (res ? res.status : 0)));
              return;
            }
            var box = document.getElementById("resultBox");
            if (!box) return;
            box.innerHTML = "";
            var card = document.createElement("div");
            card.className = "result-body";
            var t = document.createElement("div");
            t.className = "result-title";
            t.textContent = String(d.title || "Foto animada").slice(0, 95);
            card.appendChild(t);
            [
              [d.motion_url, d.motion_name, "Descargar foto animada (Motion Photo)"],
              [d.mp4_url, d.mp4_name, "Descargar MP4 (para subir a TikTok)"]
            ].forEach(function (it) {
              var a = document.createElement("a");
              a.className = "chip";
              a.href = it[0];
              a.setAttribute("download", it[1]);
              a.textContent = it[2];
              a.style.display = "block";
              a.style.margin = "8px 0";
              card.appendChild(a);
            });
            box.appendChild(card);
          })
          .catch(function (err) {
            showMsg(!navigator.onLine ? "Sin conexion a internet." : ("Fallo al crear la foto animada: " + (err && err.message ? err.message : "conexion interrumpida")));
          })
          .finally(function () {
            motionBtn.disabled = false;
            motionBtn.textContent = "Foto animada";
          });
      });
    }'''

# ---------------------------------------------------------- run_bpss.py
RUN_ANCHOR = 'print("OK")'
RUN_NEW = 'assert client.post("/api/motion", json={"url": ""}).status_code == 400\n' + RUN_ANCHOR


def leer(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def main():
    for p in (APP, HTML, RUN, MODULE):
        if not os.path.isfile(p):
            print("FALTA_ARCHIVO:", p)
            return 1

    app_txt, html_txt, run_txt = leer(APP), leer(HTML), leer(RUN)
    cambios = {}

    # app.py
    if '"/api/motion"' in app_txt:
        print("app.py: ya tenia /api/motion (sin cambios)")
    else:
        if app_txt.count(APP_ANCHOR) != 1:
            print("NO_MATCH_APP: no encontre el punto exacto para insertar la ruta en app.py")
            return 1
        cambios[APP] = app_txt.replace(APP_ANCHOR, APP_CODE + APP_ANCHOR, 1)

    # index.html
    if "bpssMotionBtn" in html_txt:
        print("index.html: ya tenia el boton (sin cambios)")
    else:
        if html_txt.count(HTML_BTN_ANCHOR) != 1:
            print("NO_MATCH_HTML_BOTON: no encontre el boton 'Descargar' en index.html")
            return 1
        if html_txt.count(JS_ANCHOR) != 1:
            print("NO_MATCH_HTML_JS: no encontre el punto del JavaScript en index.html")
            return 1
        nuevo = html_txt.replace(HTML_BTN_ANCHOR, HTML_BTN_NEW, 1)
        nuevo = nuevo.replace(JS_ANCHOR, JS_NEW, 1)
        cambios[HTML] = nuevo

    # run_bpss.py
    if '"/api/motion"' in run_txt:
        print("run_bpss.py: ya tenia la prueba (sin cambios)")
    else:
        if run_txt.count(RUN_ANCHOR) != 1:
            print("NO_MATCH_RUN: no encontre print(\"OK\") en run_bpss.py (se omite esa prueba)")
        else:
            cambios[RUN] = run_txt.replace(RUN_ANCHOR, RUN_NEW, 1)

    if not cambios:
        print("Nada que cambiar.")
        return 0

    # respaldo antes de tocar nada
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    carpeta = os.path.join(BASE, "Backups", "motion_" + sello)
    os.makedirs(carpeta, exist_ok=True)
    for path in cambios:
        shutil.copy2(path, os.path.join(carpeta, os.path.basename(path)))
    print("Respaldo en:", carpeta)

    for path, contenido in cambios.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(contenido)
        print("Actualizado:", os.path.relpath(path, BASE))

    print("LISTO. Ahora corre:  python run_bpss.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
