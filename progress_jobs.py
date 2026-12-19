# -*- coding: utf-8 -*-
"""progress_jobs.py - Tareas con progreso REAL (sin estimaciones).

El trabajo pesado corre en segundo plano y la pagina consulta /api/job/<id> para ver el avance medido:
  * descargas con yt-dlp  -> bytes descargados / bytes totales
  * ffmpeg                -> segundos de video ya procesados / segundos totales
  * subida del video      -> la mide el navegador (bytes enviados / bytes totales)
Ademas, como la peticion HTTP termina enseguida, ya no hay cortes por tiempo limite (502) en trabajos largos.
"""
import os
import re
import shutil
import tempfile
import threading
import time
import uuid

from flask import jsonify, request

JOBS = {}
_LOCK = threading.Lock()
_tl = threading.local()
MAX_RUNNING = 4
_ID_RE = re.compile(r"[a-f0-9]{12}")


def _new_job():
    now = time.time()
    with _LOCK:
        for jid in [k for k, v in JOBS.items() if now - v["t0"] > 1200]:
            JOBS.pop(jid, None)
        running = sum(1 for v in JOBS.values() if v["status"] == "running")
        if running >= MAX_RUNNING:
            return None
        jid = uuid.uuid4().hex[:12]
        job = {"id": jid, "status": "running", "pct": None, "stage": "En cola", "detail": "", "eta": None,
               "t0": now, "http": None, "data": None, "files": []}
        JOBS[jid] = job
        return job


def _set(job, pct=None, stage=None, detail=None, eta=None):
    if pct is not None:
        pct = max(0.0, min(100.0, float(pct)))
        if job["pct"] is not None and pct < job["pct"] - 0.01:
            pct = job["pct"]          # el avance nunca retrocede
    job["pct"] = pct if pct is not None else job["pct"]
    if stage is not None:
        job["stage"] = stage
    if detail is not None:
        job["detail"] = detail
    job["eta"] = eta


def _finish(job, http, data, error=None):
    job["http"] = http
    job["data"] = data if data is not None else {"ok": False, "error": error or "Error desconocido"}
    if http < 400:
        job["pct"] = 100.0
    job["stage"] = "Listo" if http < 400 else "Terminado con aviso"
    job["detail"] = ""
    job["eta"] = 0
    job["status"] = "done"


def _mb(n):
    return "%.1f MB" % (float(n) / 1048576.0)


# ---------------------------------------------------------------- yt-dlp con progreso
def _ydl_hook(d):
    job = getattr(_tl, "job", None)
    if not job:
        return
    try:
        info = d.get("info_dict") or {}
        nreq = len(info.get("requested_formats") or []) or 1
        fn = d.get("filename") or d.get("tmpfilename") or ""
        seen = job["files"]
        if fn and fn not in seen:
            seen.append(fn)
        idx = min(seen.index(fn) if fn in seen else 0, nreq - 1)
        is_audio = (info.get("vcodec") in (None, "none")) and (info.get("acodec") not in (None, "none"))
        if nreq > 1:
            label = "Descargando audio" if is_audio else "Descargando video"
            label += " (%d de %d)" % (idx + 1, nreq)
        else:
            label = "Descargando audio" if is_audio else "Descargando"
        st = d.get("status")
        if st == "downloading":
            done = d.get("downloaded_bytes") or 0
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            frac = None
            if tot:
                frac = min(1.0, done / float(tot))
            elif d.get("fragment_count"):
                frac = min(1.0, (d.get("fragment_index") or 0) / float(d["fragment_count"]))
            detail = ""
            if tot:
                detail = "%s de %s" % (_mb(done), _mb(tot))
            elif done:
                detail = _mb(done)
            if d.get("speed"):
                detail += (" - " if detail else "") + "%s/s" % _mb(d["speed"])
            pct = None if frac is None else 4 + 86.0 * ((idx + frac) / float(nreq))
            _set(job, pct, label, detail, d.get("eta"))
        elif st == "finished":
            _set(job, 4 + 86.0 * ((idx + 1) / float(nreq)), label, "", None)
    except Exception:
        pass


def _pp_hook(d):
    job = getattr(_tl, "job", None)
    if not job:
        return
    try:
        name = str(d.get("postprocessor") or "")
        if d.get("status") == "started":
            if "Extract" in name:
                _set(job, 92, "Convirtiendo a MP3 (320 kbps)", "", None)
            elif "Merger" in name or "Merge" in name:
                _set(job, 92, "Uniendo audio y video", "", None)
            else:
                _set(job, None, "Terminando", "", None)
    except Exception:
        pass


def _install_ydl_hooks():
    try:
        import yt_dlp
    except Exception:
        return
    if getattr(yt_dlp.YoutubeDL, "_bpss_hooked", False):
        return
    base = yt_dlp.YoutubeDL

    class _HookedYDL(base):
        _bpss_hooked = True

        def __init__(self, params=None, auto_init=True):
            params = dict(params or {})
            if getattr(_tl, "job", None):
                params["progress_hooks"] = list(params.get("progress_hooks") or []) + [_ydl_hook]
                params["postprocessor_hooks"] = list(params.get("postprocessor_hooks") or []) + [_pp_hook]
            super().__init__(params, auto_init)

    yt_dlp.YoutubeDL = _HookedYDL


# ---------------------------------------------------------------- registro de rutas
def register_jobs(app, motion_core):
    _install_ydl_hooks()

    def _start_view_job(view_name, path, payload, first_stage):
        job = _new_job()
        if job is None:
            return jsonify({"ok": False, "error": "El servidor esta ocupado con otras tareas. Espera un momento."}), 429
        view = app.view_functions[view_name]
        _set(job, None, first_stage, "", None)

        def work():
            _tl.job = job
            try:
                with app.test_request_context(path, method="POST", json=payload):
                    rv = view()
                    if isinstance(rv, tuple):
                        resp, http = rv[0], int(rv[1])
                    else:
                        resp, http = rv, 200
                    data = resp.get_json(silent=True)
                _finish(job, http, data, "Respuesta vacia del servidor")
            except Exception as exc:
                app.logger.exception("Fallo la tarea %s", view_name)
                _finish(job, 500, {"ok": False, "error": "No se pudo completar la tarea."}, str(exc))
            finally:
                _tl.job = None

        threading.Thread(target=work, daemon=True).start()
        return jsonify({"ok": True, "job_id": job["id"]})

    @app.route("/api/job/download", methods=["POST"])
    def job_download():
        data = request.get_json(silent=True) or {}
        return _start_view_job("api_download", "/api/download",
                               {"url": data.get("url"), "format": data.get("format")}, "Leyendo el enlace de TikTok")

    @app.route("/api/job/motion-source", methods=["POST"])
    def job_motion_source():
        data = request.get_json(silent=True) or {}
        return _start_view_job("api_motion_source", "/api/motion-source",
                               {"url": data.get("url")}, "Leyendo el enlace de TikTok")

    @app.route("/api/job/motion-file", methods=["POST"])
    def job_motion_file():
        up = request.files.get("file")
        if not up or not up.filename:
            return jsonify({"ok": False, "error": "Elige un video o una foto en movimiento."}), 400
        job = _new_job()
        if job is None:
            return jsonify({"ok": False, "error": "El servidor esta ocupado con otras tareas. Espera un momento."}), 429
        work_dir = tempfile.mkdtemp(prefix="bpss_motion_")
        try:
            raw_path = os.path.join(work_dir, "upload.bin")
            up.save(raw_path)
            audio_path = None
            audio_up = request.files.get("audio")
            if audio_up and audio_up.filename:
                audio_path = os.path.join(work_dir, "audio.bin")
                audio_up.save(audio_path)
        except Exception:
            shutil.rmtree(work_dir, ignore_errors=True)
            _finish(job, 400, {"ok": False, "error": "No se pudo recibir el archivo."})
            return jsonify({"ok": False, "error": "No se pudo recibir el archivo."}), 400
        args = dict(filename=up.filename, start=request.form.get("start", "0"), seconds=request.form.get("seconds", "3"),
                    loop_mode=request.form.get("loop") or "clip", cover_raw=request.form.get("cover", "0"))
        _set(job, 1, "Archivo recibido", "", None)

        def progress(pct, stage=None, detail=None):
            _set(job, pct, stage, detail if detail is not None else "", None)

        def work():
            try:
                data, http = motion_core(raw_path, audio_path, args["filename"], args["start"], args["seconds"],
                                         args["loop_mode"], args["cover_raw"], work_dir, progress=progress)
                _finish(job, http, data)
            except Exception as exc:
                app.logger.exception("Fallo la tarea motion-file")
                _finish(job, 500, {"ok": False, "error": "No se pudo procesar este archivo. Intenta con otro."}, str(exc))
            finally:
                shutil.rmtree(work_dir, ignore_errors=True)

        threading.Thread(target=work, daemon=True).start()
        return jsonify({"ok": True, "job_id": job["id"]})

    @app.route("/api/job/<job_id>", methods=["GET"])
    def job_status(job_id):
        if not _ID_RE.fullmatch(job_id or ""):
            return jsonify({"ok": False, "error": "ID invalido"}), 400
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"ok": False, "error": "Tarea no encontrada o expirada"}), 404
        out = {"ok": True, "status": job["status"], "pct": job["pct"], "stage": job["stage"],
               "detail": job["detail"], "eta": job["eta"]}
        if job["status"] == "done":
            out["http"] = job["http"]
            out["data"] = job["data"]
        resp = jsonify(out)
        resp.headers["Cache-Control"] = "no-store"
        return resp
