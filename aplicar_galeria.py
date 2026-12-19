"""Agrega 'Desde mi galeria' a Bpss TikToks (version 2: resolucion original + bucle + audio).

El usuario elige un video (o una foto en movimiento) de su telefono, mueve un
control para escoger el tramo de 2 o 3 segundos, decide cuanto debe durar el
bucle (3, 10, 15, 30 s o hasta que termine un audio que sube) y la web crea:
  - una Motion Photo (JPG con el video dentro), en la resolucion original
  - un MP4 igual, para subirlo a TikTok como video si hace falta

Que hace este script:
  1) Respalda app.py y templates/index.html en Backups/galeria_<fecha>/
  2) app.py: agrega la ruta POST /api/motion-file
  3) templates/index.html: agrega el boton 'Desde mi galeria' y su panel

Requisitos:
  - Haber aplicado antes aplicar_motion_photo.py (ya lo tienes)
  - Tener el motion_photo.py NUEVO (el que trae make_loop_mp4)
Uso:  python aplicar_galeria.py
Es seguro correrlo dos veces.
"""
import os
import shutil
import sys
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(BASE, "app.py")
HTML = os.path.join(BASE, "templates", "index.html")
MODULE = os.path.join(BASE, "motion_photo.py")

# ---------------------------------------------------------------- app.py
APP_ANCHOR = '@app.route("/api/file/<job_id>/<filename>", methods=["GET"])'

APP_CODE = r'''@app.route("/api/motion-file", methods=["POST"])
def api_motion_file():
    """Video (o foto en movimiento) de la galeria -> Motion Photo + MP4, con bucle y audio opcionales."""
    import tempfile
    from motion_photo import (
        make_short_mp4, extract_cover_jpg, extract_embedded_mp4,
        make_loop_mp4, media_duration, write_motion_photo,
    )

    MAX_LOOP = 120.0  # segundos maximos del bucle
    _bpss_cleanup_tmp()
    up = request.files.get("file")
    if not up or not up.filename:
        return jsonify({"ok": False, "error": "Elige un video o una foto en movimiento."}), 400
    try:
        start = min(86400.0, max(0.0, float(request.form.get("start", "0"))))
        seconds = min(3.0, max(1.0, float(request.form.get("seconds", "3"))))
        loop_mode = (request.form.get("loop") or "clip").strip().lower()
        total = None
        if loop_mode not in ("clip", "audio"):
            total = min(MAX_LOOP, max(seconds, float(loop_mode)))
    except ValueError:
        return jsonify({"ok": False, "error": "Valores de inicio, duracion o bucle no validos."}), 400

    ffmpeg_bin = _bpss_get_ffmpeg_path()
    if not ffmpeg_bin:
        return jsonify({"ok": False, "error": "ffmpeg no disponible en el servidor."}), 500

    audio_up = request.files.get("audio")
    work_dir = tempfile.mkdtemp(prefix="bpss_motion_")
    try:
        raw_path = os.path.join(work_dir, "upload.bin")
        up.save(raw_path)
        if os.path.getsize(raw_path) > 200 * 1024 * 1024:
            return jsonify({"ok": False, "error": "El archivo pesa mas de 200 MB."}), 413

        audio_path = None
        if audio_up and audio_up.filename:
            audio_path = os.path.join(work_dir, "audio.bin")
            audio_up.save(audio_path)
            if os.path.getsize(audio_path) > 50 * 1024 * 1024:
                return jsonify({"ok": False, "error": "El audio pesa mas de 50 MB."}), 413

        if loop_mode == "audio":
            if not audio_path:
                return jsonify({"ok": False, "error": "Elige el archivo de audio para usar 'hasta que termine el audio'."}), 400
            audio_len = media_duration(ffmpeg_bin, audio_path)
            if not audio_len:
                return jsonify({"ok": False, "error": "No pude leer la duracion de ese audio. Prueba con otro archivo."}), 400
            total = min(MAX_LOOP, max(seconds, audio_len))
        elif loop_mode == "clip":
            total = seconds

        with open(raw_path, "rb") as f_raw:
            head = f_raw.read(2)
        src = raw_path
        if head == b"\xff\xd8":
            with open(raw_path, "rb") as f_raw:
                embedded = extract_embedded_mp4(f_raw.read())
            if not embedded:
                return jsonify({"ok": False, "error": "Esta foto no trae video dentro. Elige un video o una foto en movimiento."}), 400
            src = os.path.join(work_dir, "embedded.mp4")
            with open(src, "wb") as f_emb:
                f_emb.write(embedded)
            start = 0.0

        title = safe_slug(os.path.splitext(up.filename)[0], "bpss_foto_animada")
        short_mp4 = os.path.join(work_dir, "short.mp4")
        cover_jpg = os.path.join(work_dir, "cover.jpg")
        make_short_mp4(ffmpeg_bin, src, short_mp4, seconds=seconds, start=start)
        if not os.path.isfile(short_mp4) or os.path.getsize(short_mp4) < 1024:
            return jsonify({"ok": False, "error": "El inicio elegido queda fuera del video. Mueve el control hacia la izquierda."}), 400

        final_mp4 = short_mp4
        if total > seconds + 0.05 or audio_path:
            final_mp4 = os.path.join(work_dir, "final.mp4")
            make_loop_mp4(ffmpeg_bin, short_mp4, final_mp4, total, audio_path=audio_path)

        extract_cover_jpg(ffmpeg_bin, short_mp4, cover_jpg)
        with open(cover_jpg, "rb") as f_jpg:
            jpg_bytes = f_jpg.read()

        motion_job = uuid.uuid4().hex[:10]
        mp4_job = uuid.uuid4().hex[:10]
        motion_name = title + "_motion.jpg"
        mp4_name = title + "_tiktok.mp4"
        motion_dir = os.path.join(TMP_WORK_DIR, motion_job)
        mp4_dir = os.path.join(TMP_WORK_DIR, mp4_job)
        os.makedirs(motion_dir, exist_ok=True)
        os.makedirs(mp4_dir, exist_ok=True)
        write_motion_photo(jpg_bytes, final_mp4, os.path.join(motion_dir, motion_name))
        shutil.copy2(final_mp4, os.path.join(mp4_dir, mp4_name))
        mp4_mb = round(os.path.getsize(final_mp4) / (1024 * 1024), 1)

        return jsonify({
            "ok": True,
            "kind": "motion",
            "title": title,
            "seconds_total": round(total, 1),
            "mp4_mb": mp4_mb,
            "motion_name": motion_name,
            "motion_url": f"/api/file/{motion_job}/{motion_name}",
            "mp4_name": mp4_name,
            "mp4_url": f"/api/file/{mp4_job}/{mp4_name}",
        })
    except ModuleNotFoundError:
        log.exception("Falta una dependencia o motion_photo.py en el servidor")
        return jsonify({"ok": False, "error": "Error de configuracion del servidor."}), 500
    except (ValueError, RuntimeError):
        log.exception("No se pudo armar la foto animada desde el archivo subido")
        return jsonify({"ok": False, "error": "No se pudo armar la foto animada con este archivo."}), 500
    except Exception:
        log.exception("Error en /api/motion-file")
        return jsonify({"ok": False, "error": "No se pudo procesar este archivo. Intenta con otro."}), 400
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


'''

# ---------------------------------------------------------- index.html
BTN_ANCHOR = '<button type="button" id="bpssMotionBtn" class="main-dl-btn">Foto animada</button>'
BTN_NEW = BTN_ANCHOR + '\n<button type="button" id="bpssGalleryBtn" class="main-dl-btn">Desde mi galeria</button>'

JS_ANCHOR = '// ---- Foto animada (Motion Photo) ----'
JS_CODE = r'''// ---- Foto animada desde mi galeria ----
    var galBtn = document.getElementById("bpssGalleryBtn");
    if (galBtn) {
      var galInput = document.createElement("input");
      galInput.type = "file";
      galInput.accept = "video/*,image/jpeg";
      galInput.style.display = "none";
      document.body.appendChild(galInput);

      var showGalleryPanel = function (file) {
        var box = document.getElementById("resultBox");
        if (!box) return;
        box.innerHTML = "";
        var card = document.createElement("div");
        card.className = "result-body";
        var t = document.createElement("div");
        t.className = "result-title";
        t.textContent = String(file.name || "Mi archivo").slice(0, 95);
        card.appendChild(t);

        var isVideo = (file.type || "").indexOf("video/") === 0;
        var startVal = 0;
        var secVal = 3;
        var audioFile = null;
        var video = null;
        var slider = null;
        var startLabel = document.createElement("div");
        startLabel.style.margin = "8px 0";

        var fmt = function (n) { return (Math.round(n * 10) / 10).toFixed(1) + " s"; };
        var refreshLabel = function () {
          startLabel.textContent = "Inicio: " + fmt(startVal) + "  |  Tramo: " + secVal + " s";
        };
        var updateMax = function () {
          if (!video || !slider) return;
          var maxStart = Math.max(0, (video.duration || 0) - secVal);
          slider.max = String(maxStart);
          if (startVal > maxStart) { startVal = maxStart; slider.value = String(startVal); }
          refreshLabel();
        };
        var addRow = function (labelText, el) {
          var row = document.createElement("div");
          row.style.margin = "10px 0";
          var lb = document.createElement("div");
          lb.style.fontSize = "12px";
          lb.style.marginBottom = "4px";
          lb.textContent = labelText;
          row.appendChild(lb);
          row.appendChild(el);
          card.appendChild(row);
        };

        if (isVideo) {
          video = document.createElement("video");
          video.src = URL.createObjectURL(file);
          video.controls = true;
          video.muted = true;
          video.setAttribute("playsinline", "");
          video.preload = "metadata";
          video.style.width = "100%";
          video.style.maxHeight = "320px";
          video.style.borderRadius = "10px";
          card.appendChild(video);

          slider = document.createElement("input");
          slider.type = "range";
          slider.min = "0";
          slider.max = "0";
          slider.step = "0.1";
          slider.value = "0";
          slider.style.width = "100%";
          addRow("Mueve el control para elegir donde empieza el tramo:", slider);
          card.appendChild(startLabel);

          video.addEventListener("loadedmetadata", updateMax);
          slider.addEventListener("input", function () {
            startVal = parseFloat(slider.value) || 0;
            try { video.currentTime = startVal; } catch (e1) {}
            refreshLabel();
          });

          var sel = document.createElement("select");
          [["2", "2 segundos"], ["3", "3 segundos"]].forEach(function (o) {
            var op = document.createElement("option");
            op.value = o[0];
            op.textContent = o[1];
            sel.appendChild(op);
          });
          sel.value = "3";
          sel.addEventListener("change", function () {
            secVal = parseInt(sel.value, 10) || 3;
            updateMax();
          });
          addRow("Largo del tramo que se repite:", sel);

          var prev = document.createElement("button");
          prev.type = "button";
          prev.className = "chip";
          prev.textContent = "Ver este tramo";
          prev.addEventListener("click", function () {
            try { video.currentTime = startVal; } catch (e2) {}
            var stopAt = startVal + secVal;
            var onTime = function () {
              if (video.currentTime >= stopAt) {
                video.pause();
                video.removeEventListener("timeupdate", onTime);
              }
            };
            video.addEventListener("timeupdate", onTime);
            video.play();
          });
          card.appendChild(prev);
          refreshLabel();
        } else {
          var note = document.createElement("div");
          note.style.margin = "8px 0";
          note.textContent = "Es una foto: se buscara el video que trae dentro (foto en movimiento).";
          card.appendChild(note);
        }

        // --- duracion total del bucle ---
        var loopSel = document.createElement("select");
        [["clip", "Solo el tramo (2-3 s)"], ["10", "10 segundos"], ["15", "15 segundos"],
         ["30", "30 segundos"], ["audio", "Hasta que termine el audio"]].forEach(function (o) {
          var op = document.createElement("option");
          op.value = o[0];
          op.textContent = o[1];
          loopSel.appendChild(op);
        });
        loopSel.value = "10";
        addRow("Cuanto debe durar la foto animada:", loopSel);

        // --- audio opcional ---
        var audioInput = document.createElement("input");
        audioInput.type = "file";
        audioInput.accept = "audio/*,video/mp4";
        audioInput.style.display = "none";
        document.body.appendChild(audioInput);
        var audioBtn = document.createElement("button");
        audioBtn.type = "button";
        audioBtn.className = "chip";
        audioBtn.textContent = "Elegir audio (opcional)";
        audioBtn.addEventListener("click", function () { audioInput.value = ""; audioInput.click(); });
        audioInput.addEventListener("change", function () {
          audioFile = audioInput.files && audioInput.files[0] ? audioInput.files[0] : null;
          audioBtn.textContent = audioFile ? ("Audio: " + String(audioFile.name).slice(0, 40)) : "Elegir audio (opcional)";
        });
        addRow("Audio (obligatorio solo si eliges 'hasta que termine el audio'):", audioBtn);

        var go = document.createElement("button");
        go.type = "button";
        go.className = "main-dl-btn";
        go.style.display = "block";
        go.style.marginTop = "12px";
        go.textContent = "Crear foto animada";
        card.appendChild(go);

        var out = document.createElement("div");
        card.appendChild(out);

        go.addEventListener("click", function () {
          if (file.size > 200 * 1024 * 1024) { showMsg("El archivo pesa mas de 200 MB."); return; }
          if (loopSel.value === "audio" && !audioFile) { showMsg("Elige un audio, o cambia la duracion."); return; }
          go.disabled = true;
          go.textContent = "Subiendo y creando... puede tardar un minuto";
          out.innerHTML = "";
          var fd = new FormData();
          fd.append("file", file, file.name || "archivo");
          fd.append("start", String(isVideo ? startVal : 0));
          fd.append("seconds", String(secVal));
          fd.append("loop", loopSel.value);
          if (audioFile) fd.append("audio", audioFile, audioFile.name || "audio");
          fetch("/api/motion-file", { method: "POST", body: fd })
            .then(parseJsonSafe)
            .then(function (res) {
              var d = res && res.data ? res.data : null;
              if (!d || !d.ok) {
                showMsg((d && d.error) || ("Error HTTP " + (res ? res.status : 0)));
                return;
              }
              var info = document.createElement("div");
              info.style.margin = "8px 0";
              info.textContent = "Listo: dura " + d.seconds_total + " s y pesa " + d.mp4_mb + " MB";
              out.appendChild(info);
              if (d.mp4_mb > 70) {
                var warn = document.createElement("div");
                warn.style.margin = "8px 0";
                warn.style.color = "#f59e0b";
                warn.textContent = "Pesa mucho: TikTok en Android acepta hasta unos 72 MB. Elige menos segundos.";
                out.appendChild(warn);
              }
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
                out.appendChild(a);
              });
            })
            .catch(function (err) {
              showMsg(!navigator.onLine ? "Sin conexion a internet." : ("Fallo al crear la foto animada: " + (err && err.message ? err.message : "conexion interrumpida")));
            })
            .finally(function () {
              go.disabled = false;
              go.textContent = "Crear foto animada";
            });
        });

        box.appendChild(card);
      };

      galBtn.addEventListener("click", function () {
        galInput.value = "";
        galInput.click();
      });
      galInput.addEventListener("change", function () {
        if (galInput.files && galInput.files[0]) showGalleryPanel(galInput.files[0]);
      });
    }

    '''


def leer(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def main():
    for p in (APP, HTML, MODULE):
        if not os.path.isfile(p):
            print("FALTA_ARCHIVO:", p)
            return 1

    if "def make_loop_mp4" not in leer(MODULE):
        print("FALTA_MODULO_NUEVO: copia el motion_photo.py NUEVO sobre el que tienes (con -Force) y repite")
        return 1

    app_txt, html_txt = leer(APP), leer(HTML)
    cambios = {}

    if '"/api/motion-file"' in app_txt:
        print("app.py: ya tiene /api/motion-file. Si es la version vieja, restaura app.py desde Backups y repite.")
    else:
        if app_txt.count(APP_ANCHOR) != 1:
            print("NO_MATCH_APP: no encontre el punto para insertar la ruta en app.py")
            return 1
        cambios[APP] = app_txt.replace(APP_ANCHOR, APP_CODE + APP_ANCHOR, 1)

    if "bpssGalleryBtn" in html_txt:
        print("index.html: ya tiene el boton de galeria. Si es la version vieja, restaura index.html desde Backups y repite.")
    else:
        if html_txt.count(BTN_ANCHOR) != 1:
            print("NO_MATCH_HTML_BOTON: no encontre el boton 'Foto animada'. Aplica primero aplicar_motion_photo.py")
            return 1
        if html_txt.count(JS_ANCHOR) != 1:
            print("NO_MATCH_HTML_JS: no encontre el punto del JavaScript de 'Foto animada'")
            return 1
        nuevo = html_txt.replace(BTN_ANCHOR, BTN_NEW, 1)
        nuevo = nuevo.replace(JS_ANCHOR, JS_CODE + JS_ANCHOR, 1)
        cambios[HTML] = nuevo

    if not cambios:
        print("Nada que cambiar.")
        return 0

    carpeta = os.path.join(BASE, "Backups", "galeria_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(carpeta, exist_ok=True)
    for path in cambios:
        shutil.copy2(path, os.path.join(carpeta, os.path.basename(path)))
    print("Respaldo en:", carpeta)

    for path, contenido in cambios.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(contenido)
        print("Actualizado:", os.path.relpath(path, BASE))

    print("LISTO. Sube los cambios con git y prueba desde el telefono.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
