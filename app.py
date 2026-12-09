import requests
import os
import subprocess
import time
from urllib.parse import quote
from flask import Flask, Response, jsonify, request, send_file

import base64
import tempfile

def _prepare_cookie_file():
    b64 = os.environ.get("TIKTOK_COOKIES_B64", "").strip()
    if not b64:
        local_cookies = os.path.join(BASE_DIR, "cookies.txt")
        return local_cookies if os.path.exists(local_cookies) else None
    try:
        raw = base64.b64decode(b64)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".txt", dir="/tmp" if os.path.exists("/tmp") else BASE_DIR)
        tmp.write(raw)
        tmp.close()
        return tmp.name
    except Exception:
        return None

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIRS = [
    os.path.join(BASE_DIR, "downloads"),
    "/tmp/downloads",
    "/tmp",
]

HTML_PAGE = """<!DOCTYPE html>
<html lang="es" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BPSS Descargas</title>
  <link id="favIconLink" rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%231d4ed8'/%3E%3Ctext x='32' y='41' text-anchor='middle' font-family='system-ui,sans-serif' font-size='26' font-weight='800' fill='%23ffffff'%3EBP%3C/text%3E%3C/svg%3E" />
  <style>
    :root[data-theme="dark"] {
      --bg: #090d16;
      --surface: #111827;
      --surface-2: #1f2937;
      --border: #283548;
      --text: #f3f4f6;
      --muted: #9ca3af;
      --accent: #2563eb;
      --accent-hover: #1d4ed8;
      --accent-text: #ffffff;
      --err-bg: rgba(220, 38, 38, 0.14);
      --err-border: rgba(248, 113, 113, 0.45);
      --err-text: #fecaca;
      --ok-bg: rgba(22, 163, 74, 0.14);
      --ok-border: rgba(74, 222, 128, 0.45);
      --ok-text: #bbf7d0;
      --logo-bg: linear-gradient(135deg, #1d4ed8, #0f172a);
      --logo-border: #3b82f6;
      --logo-text: #ffffff;
      --shadow: 0 14px 34px rgba(0, 0, 0, 0.45);
    }

    :root[data-theme="light"] {
      --bg: #f1f5f9;
      --surface: #ffffff;
      --surface-2: #e2e8f0;
      --border: #cbd5e1;
      --text: #0f172a;
      --muted: #475569;
      --accent: #1d4ed8;
      --accent-hover: #1e40af;
      --accent-text: #ffffff;
      --err-bg: rgba(220, 38, 38, 0.10);
      --err-border: rgba(220, 38, 38, 0.35);
      --err-text: #991b1b;
      --ok-bg: rgba(22, 163, 74, 0.10);
      --ok-border: rgba(22, 163, 74, 0.35);
      --ok-text: #166534;
      --logo-bg: linear-gradient(135deg, #1e3a8a, #2563eb);
      --logo-border: #1d4ed8;
      --logo-text: #ffffff;
      --shadow: 0 12px 28px rgba(15, 23, 42, 0.10);
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 18px;
      transition: background-color 0.2s ease, color 0.2s ease;
    }

    .card {
      position: relative;
      width: 100%;
      max-width: 440px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 22px;
      box-shadow: var(--shadow);
      transition: background-color 0.2s ease, border-color 0.2s ease;
    }

    .theme-btn {
      position: absolute;
      top: 16px;
      right: 16px;
      width: 40px;
      height: 40px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--text);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
    }

    .theme-btn svg {
      width: 20px;
      height: 20px;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    .brand-header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding-right: 48px;
      margin-bottom: 16px;
    }

    .bp-logo {
      width: 52px;
      height: 52px;
      border-radius: 14px;
      background: var(--logo-bg);
      border: 1.5px solid var(--logo-border);
      color: var(--logo-text);
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      font-size: 20px;
      letter-spacing: 1px;
      flex-shrink: 0;
      user-select: none;
    }

    .brand-title {
      margin: 0;
      font-size: 20px;
      font-weight: 700;
      letter-spacing: -0.2px;
    }

    .brand-sub {
      margin: 3px 0 0;
      font-size: 13px;
      color: var(--muted);
    }

    label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      color: var(--muted);
      margin-bottom: 6px;
    }

    .field-wrap {
      margin-bottom: 14px;
    }

    .url-row {
      display: flex;
      gap: 8px;
      align-items: stretch;
    }

    input[type="url"],
    select {
      width: 100%;
      padding: 12px 13px;
      border-radius: 11px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-size: 14px;
      outline: none;
    }

    .url-row input[type="url"] {
      flex: 1;
      min-width: 0;
    }

    input[type="url"]:focus,
    select:focus {
      border-color: var(--accent);
    }

    .btn-clip {
      padding: 0 14px;
      border-radius: 11px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      color: var(--text);
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      flex-shrink: 0;
    }

    .btn-primary {
      width: 100%;
      padding: 13px;
      border: 0;
      border-radius: 11px;
      background: var(--accent);
      color: var(--accent-text);
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
      margin-top: 6px;
    }

    .btn-primary:hover {
      background: var(--accent-hover);
    }

    .btn-secondary {
      width: 100%;
      padding: 12px;
      border-radius: 11px;
      border: 1px solid var(--border);
      background: transparent;
      color: var(--text);
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      margin-top: 8px;
    }

    .msg-box {
      margin-top: 12px;
      padding: 11px 13px;
      border-radius: 11px;
      font-size: 13px;
      line-height: 1.4;
      display: none;
    }

    .msg-box.err {
      display: block;
      background: var(--err-bg);
      border: 1px solid var(--err-border);
      color: var(--err-text);
    }

    .msg-box.ok {
      display: block;
      background: var(--ok-bg);
      border: 1px solid var(--ok-border);
      color: var(--ok-text);
    }
  </style>
<style>.url-row,.input-row,.link-row{display:flex;align-items:center;gap:8px;}.url-row input,.input-row input,.link-row input{flex:1;min-width:0;}.btn-inline-action{white-space:nowrap;flex-shrink:0;}</style></head>
<body>
  <main class="card">
    <button
      id="themeToggle"
      type="button"
      class="theme-btn"
      aria-label="Cambiar tema"
      onclick="toggleTheme()"
    ></button>

    <header class="brand-header">
      <div class="bp-logo" aria-label="Logo BP">BP</div>
      <div>
        <h1 class="brand-title">BPSS Descargas</h1>
        <p id="subText" class="brand-sub">Enlace y formato.</p>
      </div>
    </header>

    <form id="dlForm" method="POST" action="/download" onsubmit="return handleSubmit(event)">
      <div class="field-wrap">
        <label for="urlInput">Enlace de TikTok</label>
        <div class="url-row">
          <input
            id="urlInput"
            name="url"
            type="url"
            placeholder="https://www.tiktok.com/@usuario/video/..."
            oninput="syncUrlButton()"
          /><button type="button" id="pasteClearBtn" class="btn-inline-action">Pegar / Borrar</button>
        </div>
      </div>

      <div class="field-wrap">
        <label for="formatSelect">Formato de salida</label>
        <select id="formatSelect" name="format">
          <option value="mp4">Video HD sin marca de agua (MP4)</option>
          <option value="mp3">Audio (MP3)</option>
        </select>
      </div>

      <button id="submitBtn" type="submit" class="btn-primary">Iniciar Descarga</button>
      <button id="retryBtn" type="button" class="btn-secondary" style="display:none;" onclick="reintentarConexion()">Reintentar conexion</button>
    </form>

    <div id="msgBox" class="msg-box"></div>
  </main>

  <script>
    const THEME_KEY = "bpss_theme_mode";
    const MOON_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg>';
    const SUN_SVG  = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"></path></svg>';
    const IS_OFFLINE = window.location.protocol === "file:" || navigator.onLine === false;

    function applyTheme(mode) {
      const cleanMode = mode === "light" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", cleanMode);
      const btn = document.getElementById("themeToggle");
      if (btn) {
        btn.innerHTML = cleanMode === "dark" ? MOON_SVG : SUN_SVG;
        btn.setAttribute("title", cleanMode === "dark" ? "Modo oscuro (cambiar a claro)" : "Modo claro (cambiar a oscuro)");
      }
      try { localStorage.setItem(THEME_KEY, cleanMode); } catch (e) {}
    }

    function toggleTheme() {
      const current = document.documentElement.getAttribute("data-theme") || "dark";
      applyTheme(current === "dark" ? "light" : "dark");
    }

    function syncUrlButton() {
      const input = document.getElementById("urlInput");
      const btn = document.getElementById("clipActionBtn");
      if (!input || !btn) return;
      btn.textContent = input.value.trim().length > 0 ? "Borrar" : "Pegar";
    }

    function handleClipboardButton() {
      const input = document.getElementById("urlInput");
      if (!input) return;

      if (input.value.trim().length > 0) {
        input.value = "";
        syncUrlButton();
        return;
      }

      if (window.AndroidBridge && typeof window.AndroidBridge.getClipboardText === "function") {
        const clipText = window.AndroidBridge.getClipboardText();
        if (clipText && clipText.trim().length > 0) {
          input.value = clipText.trim();
          syncUrlButton();
          return;
        }
      }

      if (navigator.clipboard && typeof navigator.clipboard.readText === "function") {
        navigator.clipboard.readText().then(txt => {
          if (txt && txt.trim().length > 0) {
            input.value = txt.trim();
            syncUrlButton();
          }
        }).catch(() => {});
      }
    }

    function showMsg(type, text) {
      const box = document.getElementById("msgBox");
      if (!box) return;
      box.className = "msg-box " + type;
      box.textContent = text;
    }

    function reintentarConexion() {
      if (window.AndroidBridge && typeof window.AndroidBridge.retryLoad === "function") {
        window.AndroidBridge.retryLoad();
      } else {
        location.reload();
      }
    }

    function handleSubmit(ev) {
      if (IS_OFFLINE || navigator.onLine === false) {
        ev.preventDefault();
        showMsg("err", "No hay conexion a internet.");
        return false;
      }
      const input = document.getElementById("urlInput");
      const val = input ? input.value.trim() : "";
      if (!val) {
        ev.preventDefault();
        showMsg("err", "Pega o escribe un enlace de TikTok antes de descargar.");
        return false;
      }
      showMsg("ok", "Procesando solicitud...");
      return true;
    }

    window.addEventListener("DOMContentLoaded", () => {
      let saved = "dark";
      try { saved = localStorage.getItem(THEME_KEY) || "dark"; } catch (e) {}
      applyTheme(saved);
      syncUrlButton();
      if (IS_OFFLINE) {
        const sub = document.getElementById("subText");
        const retry = document.getElementById("retryBtn");
        if (sub) sub.textContent = "No hay conexion a internet.";
        if (retry) retry.style.display = "block";
        showMsg("err", "No hay conexion a internet.");
      }
    });
  </script>
</body>
</html>"""



@app.route("/", methods=["GET"])
def inicio():
    tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates", "index.html")
    if os.path.exists(tpl_path):
        with open(tpl_path, "r", encoding="utf-8") as tf:
            return Response(tf.read(), mimetype="text/html; charset=utf-8")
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


@app.route("/favicon.ico", methods=["GET"])
def favicon_bp():
    p_ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "favicon.ico")
    if os.path.exists(p_ico):
        with open(p_ico, "rb") as f:
            return Response(f.read(), mimetype="image/x-icon")
    return ("", 204)

@app.route("/logo-bp.png", methods=["GET"])
def logo_bp_png():
    p_png = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "logo-bp.png")
    if os.path.exists(p_png):
        with open(p_png, "rb") as f:
            return Response(f.read(), mimetype="image/png")
    return ("", 404)

@app.route("/api/download", methods=["POST"])
def api_download():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    fmt = (data.get("format") or "video").strip().lower()

    if not url:
        return jsonify({"ok": False, "error": "Pega o escribe un enlace de TikTok."}), 400

    try:
        import yt_dlp
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "format": "bestaudio/best" if fmt == "audio" else "best[ext=mp4]/best",
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            stream_url = info.get("url")
            title = info.get("title") or ("bpss_tiktok_audio" if fmt == "audio" else "bpss_tiktok_video")
            ext = "m4a" if fmt == "audio" else (info.get("ext") or "mp4")

            if not stream_url and info.get("formats"):
                formats = [f for f in info["formats"] if f.get("url")]
                if fmt == "audio":
                    audio_only = [f for f in formats if f.get("acodec") and f.get("acodec") != "none" and (not f.get("vcodec") or f.get("vcodec") == "none")]
                    chosen = audio_only[-1] if audio_only else (formats[-1] if formats else None)
                    if chosen:
                        stream_url = chosen.get("url")
                        ext = chosen.get("ext") or "m4a"
                else:
                    mp4_list = [f for f in formats if f.get("ext") == "mp4"]
                    chosen = mp4_list[-1] if mp4_list else (formats[-1] if formats else None)
                    if chosen:
                        stream_url = chosen.get("url")
                        ext = chosen.get("ext") or "mp4"

            if stream_url:
                return jsonify({
                    "ok": True,
                    "download_url": stream_url,
                    "title": title,
                    "ext": ext,
                    "message": "Enlace listo (" + ("AUDIO" if fmt == "audio" else "VIDEO") + ")"
                })
    except ModuleNotFoundError:
        return jsonify({"ok": False, "error": "Falta yt-dlp en requirements.txt."}), 500
    except Exception as e:
        return jsonify({"ok": False, "error": "No se pudo extraer: " + str(e)}), 400

    return jsonify({"ok": False, "error": "No se encontro enlace para este TikTok."}), 404


@app.route("/api/stream", methods=["GET"])
def api_stream():
    media_url = (request.args.get("url") or "").strip()
    filename = (request.args.get("filename") or "bpss_tiktok.mp4").strip()
    if not media_url.startswith(("http://", "https://")):
        return jsonify({"ok": False, "error": "URL invalida"}), 400
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Referer": "https://www.tiktok.com/"
        }
        upstream = requests.get(media_url, headers=headers, stream=True, timeout=45)
        upstream.raise_for_status()
        content_type = upstream.headers.get("Content-Type") or "application/octet-stream"
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename) or "bpss_tiktok.mp4"

        def generate():
            for chunk in upstream.iter_content(chunk_size=65536):
                if chunk:
                    yield chunk

        return Response(
            generate(),
            content_type=content_type,
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}"',
                "Cache-Control": "no-store"
            }
        )
    except Exception as e:
        return jsonify({"ok": False, "error": "Fallo al enviar archivo: " + str(e)}), 502



if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

