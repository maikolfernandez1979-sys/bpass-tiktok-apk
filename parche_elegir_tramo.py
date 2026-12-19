# -*- coding: utf-8 -*-
"""Parche: elegir el tramo exacto del video cuando usas un enlace de TikTok.

El boton "Foto animada" ahora baja el video completo (maxima calidad) y abre el mismo
panel de "Desde mi galeria": vista previa, control de inicio, tramo de 2 o 3 s, bucle
de 10 s o hasta el audio. Requiere que ya este aplicado aplicar_galeria.py (v2.1).

Uso:  python parche_elegir_tramo.py       (dentro de la carpeta del proyecto)
Respalda app.py y templates/index.html en Backups/tramo_<fecha>/. Es idempotente.
"""
import os, shutil, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(BASE, "app.py")
HTML = os.path.join(BASE, "templates", "index.html")

APP_ANCHOR = '@app.route("/api/file/<job_id>/<filename>", methods=["GET"])'
APP_CODE = '''@app.route("/api/motion-source", methods=["POST"])
def api_motion_source():
    """Link de TikTok -> video completo (maxima calidad) para elegir el tramo en pantalla."""
    import tempfile

    _bpss_cleanup_tmp()
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not is_valid_tiktok_url(url):
        return jsonify({"ok": False, "error": "Pega un enlace valido de TikTok."}), 400

    work_dir = tempfile.mkdtemp(prefix="bpss_msrc_")
    try:
        import yt_dlp
        out_tmpl = os.path.join(work_dir, "src.%(ext)s")
        intentos = [
            {"quiet": True, "no_warnings": True, "noplaylist": True,
             "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
             "merge_output_format": "mp4", "outtmpl": out_tmpl},
            {"quiet": True, "no_warnings": True, "noplaylist": True,
             "format": "best[ext=mp4]/best", "outtmpl": out_tmpl},
            _bpss_build_ydl_opts({"format": "best[ext=mp4]/best", "outtmpl": out_tmpl}),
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
        info = info if isinstance(info, dict) else {}
        title = safe_slug(info.get("title") or "", "bpss_tiktok")

        sources = [
            os.path.join(work_dir, fn) for fn in os.listdir(work_dir)
            if fn.startswith("src.") and os.path.isfile(os.path.join(work_dir, fn))
        ]
        if not sources:
            return jsonify({"ok": False, "error": "No se pudo descargar el video de este enlace."}), 404
        src = max(sources, key=os.path.getsize)

        job = uuid.uuid4().hex[:10]
        fname = title + "_fuente.mp4"
        job_dir = os.path.join(TMP_WORK_DIR, job)
        os.makedirs(job_dir, exist_ok=True)
        shutil.copyfile(src, os.path.join(job_dir, fname))
        return jsonify({
            "ok": True, "title": title, "video_name": fname,
            "video_url": f"/api/file/{job}/{fname}",
            "mb": round(os.path.getsize(src) / (1024 * 1024), 1),
        })
    except Exception as exc_src:
        log.exception("Error en /api/motion-source (%s)", url)
        if "Video not available" in str(exc_src):
            msg = "TikTok no dejo descargar este enlace desde el servidor (puede ser una publicacion de fotos o estar restringida)."
        else:
            msg = "No se pudo procesar este enlace. Verifica el enlace e intenta de nuevo."
        return jsonify({"ok": False, "error": msg}), 400
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


'''

JS_ANCHOR = '// ---- Foto animada (Motion Photo) ----'
JS_CODE = r'''// ---- Elegir tramo desde un enlace ----
    window.bpssPickFromLink = function (u, btn) {
      var orig = btn.textContent;
      btn.disabled = true;
      btn.textContent = "Bajando el video...";
      fetch("/api/motion-source", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: u })
      })
        .then(parseJsonSafe)
        .then(function (res) {
          var d = res && res.data ? res.data : null;
          if (!d || !d.ok) {
            showMsg((d && d.error) || ("Error HTTP " + (res ? res.status : 0)));
            return null;
          }
          return fetch(d.video_url).then(function (r) {
            if (!r.ok) throw new Error("No se pudo traer el video (HTTP " + r.status + ")");
            return r.blob();
          }).then(function (blob) {
            var f = new File([blob], d.title + ".mp4", { type: "video/mp4" });
            if (typeof showGalleryPanel === "function") showGalleryPanel(f);
            else showMsg("Falta el panel de galeria (aplica aplicar_galeria.py).");
          });
        })
        .catch(function (err) {
          showMsg(!navigator.onLine ? "Sin conexion a internet." : ("Fallo al bajar el video: " + (err && err.message ? err.message : "conexion interrumpida")));
        })
        .finally(function () {
          btn.disabled = false;
          btn.textContent = orig;
        });
    };

    '''

HOOK_OLD = '''if (!u) { if (input) input.focus(); return; }
        motionBtn.disabled = true;'''
HOOK_NEW = '''if (!u) { if (input) input.focus(); return; }
        if (typeof showGalleryPanel === "function" && window.bpssPickFromLink) { window.bpssPickFromLink(u, motionBtn); return; }
        motionBtn.disabled = true;'''


def main():
    for p in (APP, HTML):
        if not os.path.isfile(p):
            print("FALTA_ARCHIVO:", p); return 1
    app = open(APP, encoding="utf-8").read()
    html = open(HTML, encoding="utf-8").read()
    if "bpssGalleryBtn" not in html or "/api/motion-file" not in app:
        print("Primero aplica aplicar_galeria.py (v2.1).")
        return 1

    cambios = []
    if "/api/motion-source" not in app:
        if app.count(APP_ANCHOR) != 1:
            print("NO_MATCH: no encontre el ancla en app.py"); return 1
        app = app.replace(APP_ANCHOR, APP_CODE + APP_ANCHOR, 1)
        cambios.append("app.py")
    if "bpssPickFromLink" not in html:
        if html.count(JS_ANCHOR) != 1 or html.count(HOOK_OLD) != 1:
            print("NO_MATCH: no encontre el boton Foto animada en index.html"); return 1
        html = html.replace(JS_ANCHOR, JS_CODE + JS_ANCHOR, 1).replace(HOOK_OLD, HOOK_NEW, 1)
        cambios.append("templates/index.html")
    if not cambios:
        print("Ya estaba aplicado. Sin cambios."); return 0

    carpeta = os.path.join(BASE, "Backups", "tramo_" + time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(os.path.join(carpeta, "templates"), exist_ok=True)
    shutil.copy2(APP, carpeta)
    shutil.copy2(HTML, os.path.join(carpeta, "templates"))
    open(APP, "w", encoding="utf-8", newline="").write(app)
    open(HTML, "w", encoding="utf-8", newline="").write(html)
    print("Respaldo en:", carpeta)
    print("Actualizado:", ", ".join(cambios))
    print("LISTO. Sube los cambios con git.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
