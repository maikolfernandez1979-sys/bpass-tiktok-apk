import os
import subprocess
import time
from urllib.parse import quote
from flask import Flask, Response, jsonify, request, send_file

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIRS = [
    os.path.join(BASE_DIR, "downloads"),
    "/tmp/downloads",
    "/tmp",
]

HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>bpss tiktok</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Ccircle cx='32' cy='32' r='30' fill='%23c8102e' stroke='%231d4ed8' stroke-width='4'/%3E%3Ccircle cx='32' cy='32' r='18' fill='none' stroke='%23ffffff' stroke-opacity='0.35' stroke-width='1.5'/%3E%3Ccircle cx='32' cy='32' r='9' fill='none' stroke='%23ffffff' stroke-opacity='0.35' stroke-width='1.5'/%3E%3Cpath d='M32 2v60M2 32h60M11 11l42 42M53 11L11 53' stroke='%23ffffff' stroke-opacity='0.35' stroke-width='1.5'/%3E%3Cpolygon points='12,24 27,29 24,37' fill='%23ffffff' stroke='%23111827' stroke-width='2'/%3E%3Cpolygon points='52,24 37,29 40,37' fill='%23ffffff' stroke='%23111827' stroke-width='2'/%3E%3C/svg%3E" />
  <style>
    :root {
      --spidey-red: #dc2626;
      --spidey-crimson: #991b1b;
      --spidey-blue: #1d4ed8;
      --spidey-navy: #090d16;
      --panel-bg: rgba(13, 18, 32, 0.88);
      --text-main: #f8fafc;
      --text-muted: #cbd5e1;
      --accent-glow: rgba(239, 68, 68, 0.35);
    }

    * { box-sizing: border-box; }

    @keyframes webDrift {
      0% { transform: translate3d(0, 0, 0) scale(1); }
      50% { transform: translate3d(-18px, 14px, 0) scale(1.04); }
      100% { transform: translate3d(0, 0, 0) scale(1); }
    }

    @keyframes swingPoseA {
      0%, 100% { transform: translate3d(0px, 0px, 0) rotate(-14deg) scale(1); }
      50% { transform: translate3d(28px, -22px, 0) rotate(8deg) scale(1.05); }
    }

    @keyframes leapPoseB {
      0%, 100% { transform: translate3d(0px, 0px, 0) rotate(10deg) scale(1); }
      50% { transform: translate3d(-26px, -28px, 0) rotate(-12deg) scale(1.06); }
    }

    @keyframes crouchPoseC {
      0%, 100% { transform: translate3d(0px, 0px, 0) rotate(4deg) scale(1); }
      50% { transform: translate3d(22px, -16px, 0) rotate(-7deg) scale(1.04); }
    }

    @keyframes flipPoseD {
      0%, 100% { transform: translate3d(0px, 0px, 0) rotate(-8deg) scale(1); }
      50% { transform: translate3d(-24px, 20px, 0) rotate(14deg) scale(1.05); }
    }

    @keyframes cardEnter {
      0% { opacity: 0; transform: translateY(18px) scale(0.985); }
      100% { opacity: 1; transform: translateY(0) scale(1); }
    }

    @keyframes pulseWeb {
      0%, 100% { box-shadow: 0 0 0 0 var(--accent-glow), 0 10px 24px rgba(29, 78, 216, 0.35); }
      50% { box-shadow: 0 0 24px 4px var(--accent-glow), 0 12px 28px rgba(220, 38, 38, 0.45); }
    }

    @keyframes badgeFloat {
      0%, 100% { transform: translateY(0px); }
      50% { transform: translateY(-3px); }
    }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      color: var(--text-main);
      background: radial-gradient(circle at 15% 15%, rgba(220, 38, 38, 0.28), transparent 42%),
                  radial-gradient(circle at 85% 20%, rgba(29, 78, 216, 0.32), transparent 45%),
                  linear-gradient(160deg, #070a12 0%, var(--spidey-navy) 55%, #111827 100%);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      overflow-x: hidden;
      position: relative;
    }

    .web-layer {
      position: fixed;
      inset: -10%;
      pointer-events: none;
      z-index: 0;
      opacity: 0.18;
      background-image:
        repeating-radial-gradient(circle at 50% 50%, transparent 0, transparent 36px, rgba(255,255,255,0.14) 37px, transparent 38px),
        conic-gradient(from 0deg at 50% 50%, rgba(255,255,255,0.18) 0deg 2deg, transparent 2deg 45deg, rgba(255,255,255,0.18) 45deg 47deg, transparent 47deg 90deg, rgba(255,255,255,0.18) 90deg 92deg, transparent 92deg 135deg, rgba(255,255,255,0.18) 135deg 137deg, transparent 137deg 180deg, rgba(255,255,255,0.18) 180deg 182deg, transparent 182deg 225deg, rgba(255,255,255,0.18) 225deg 227deg, transparent 227deg 270deg, rgba(255,255,255,0.18) 270deg 272deg, transparent 272deg 315deg, rgba(255,255,255,0.18) 315deg 317deg, transparent 317deg 360deg);
      animation: webDrift 14s ease-in-out infinite;
    }

    .spidey-bg-stage {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: 0;
      overflow: hidden;
    }

    .spidey-pose {
      position: absolute;
      opacity: 0.24;
      filter: drop-shadow(0 12px 24px rgba(0, 0, 0, 0.55));
    }

    .pose-swing {
      width: 170px;
      height: 170px;
      top: 6%;
      left: 5%;
      animation: swingPoseA 7.5s ease-in-out infinite;
    }

    .pose-leap {
      width: 185px;
      height: 185px;
      top: 10%;
      right: 6%;
      animation: leapPoseB 8.2s ease-in-out infinite;
    }

    .pose-crouch {
      width: 165px;
      height: 165px;
      bottom: 8%;
      left: 8%;
      animation: crouchPoseC 6.8s ease-in-out infinite;
    }

    .pose-flip {
      width: 175px;
      height: 175px;
      bottom: 10%;
      right: 7%;
      animation: flipPoseD 9s ease-in-out infinite;
    }

    .card {
      position: relative;
      z-index: 1;
      width: 100%;
      max-width: 560px;
      background: var(--panel-bg);
      backdrop-filter: blur(12px);
      border: 1px solid rgba(239, 68, 68, 0.35);
      border-top: 4px solid var(--spidey-red);
      border-radius: 20px;
      padding: 28px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.65);
      animation: cardEnter 0.55s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    .top-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
    }

    .mode-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.06em;
      background: linear-gradient(90deg, rgba(220, 38, 38, 0.25), rgba(29, 78, 216, 0.3));
      border: 1px solid rgba(248, 113, 113, 0.45);
      color: #fecaca;
      animation: badgeFloat 3.2s ease-in-out infinite;
    }

    .web-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #ef4444;
      box-shadow: 0 0 10px #ef4444;
    }

    h1 {
      margin: 0 0 8px;
      font-size: 28px;
      line-height: 1.15;
      background: linear-gradient(90deg, #ffffff 0%, #fca5a5 55%, #93c5fd 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    p.sub {
      margin: 0 0 22px;
      color: var(--text-muted);
      font-size: 14px;
      line-height: 1.5;
    }

    label {
      display: block;
      font-size: 13px;
      font-weight: 600;
      color: #e2e8f0;
      margin-bottom: 8px;
    }

    input[type="url"], select {
      width: 100%;
      padding: 13px 14px;
      border-radius: 12px;
      border: 1px solid rgba(148, 163, 184, 0.28);
      background: rgba(15, 23, 42, 0.85);
      color: #ffffff;
      font-size: 14px;
      margin-bottom: 16px;
      transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
    }

    input[type="url"]:focus, select:focus {
      outline: none;
      border-color: #ef4444;
      box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.25);
      transform: translateY(-1px);
    }

    button {
      width: 100%;
      padding: 14px 18px;
      border: none;
      border-radius: 12px;
      font-size: 15px;
      font-weight: 700;
      color: #ffffff;
      cursor: pointer;
      background: linear-gradient(135deg, var(--spidey-red) 0%, var(--spidey-crimson) 48%, var(--spidey-blue) 100%);
      transition: transform 0.18s ease, filter 0.18s ease;
      animation: pulseWeb 3.5s ease-in-out infinite;
    }

    button:hover {
      transform: translateY(-2px) scale(1.01);
      filter: brightness(1.08);
    }

    button:active {
      transform: translateY(0) scale(0.99);
    }

    #status {
      margin-top: 18px;
      font-size: 14px;
      line-height: 1.5;
      color: #e2e8f0;
      min-height: 22px;
    }

    .download-link {
      display: inline-block;
      margin-top: 10px;
      padding: 10px 14px;
      border-radius: 10px;
      background: rgba(29, 78, 216, 0.28);
      border: 1px solid rgba(147, 197, 253, 0.45);
      color: #bfdbfe;
      text-decoration: none;
      font-weight: 600;
      transition: background 0.2s ease, transform 0.2s ease;
    }

    .download-link:hover {
      background: rgba(220, 38, 38, 0.35);
      transform: translateX(2px);
    }

    @media (max-width: 640px) {
      .spidey-pose {
        width: 118px;
        height: 118px;
        opacity: 0.18;
      }
    }

    @media (prefers-reduced-motion: reduce) {
      .web-layer, .spidey-pose, .card, button, .mode-badge {
        animation: none !important;
      }
    }
  </style>
</head>
<body>
  <div class="web-layer" aria-hidden="true"></div>

  <div class="spidey-bg-stage" aria-hidden="true">
    <!-- Pose 1: Balanceo dinamico con telarana -->
    <svg class="spidey-pose pose-swing" viewBox="0 0 220 220" fill="none">
      <defs>
        <linearGradient id="spRed1" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#ef4444" />
          <stop offset="100%" stop-color="#991b1b" />
        </linearGradient>
        <linearGradient id="spBlue1" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#2563eb" />
          <stop offset="100%" stop-color="#1e3a8a" />
        </linearGradient>
      </defs>
      <path d="M165 0 Q145 38 118 66" stroke="#f8fafc" stroke-width="2.4" stroke-linecap="round" opacity="0.7" />
      <path d="M152 0 Q132 34 118 66" stroke="#cbd5e1" stroke-width="1.2" opacity="0.45" />
      <!-- Brazo extendido sujetando telarana -->
      <path d="M116 86 C132 74, 148 68, 165 0" stroke="url(#spRed1)" stroke-width="14" stroke-linecap="round" fill="none" />
      <!-- Torso atlético -->
      <path d="M104 82 C118 82, 130 92, 126 114 L106 122 C96 112, 96 94, 104 82 Z" fill="url(#spRed1)" />
      <!-- Araña en pecho -->
      <ellipse cx="114" cy="100" rx="5" ry="7" fill="#0f172a" />
      <path d="M109 97 L102 92 M109 100 L101 100 M109 103 L103 108 M119 97 L126 92 M119 100 L127 100 M119 103 L125 108" stroke="#0f172a" stroke-width="1.6" stroke-linecap="round" />
      <!-- Cintura y piernas en movimiento -->
      <path d="M106 120 L126 114 L148 156 L168 176 L158 184 L136 164 Z" fill="url(#spBlue1)" />
      <path d="M106 120 L122 128 L92 162 L64 188 L54 180 L80 152 Z" fill="url(#spRed1)" />
      <!-- Brazo trasero -->
      <path d="M102 88 L76 106 L52 96" stroke="url(#spBlue1)" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" />
      <!-- Cabeza y máscara detallada -->
      <path d="M92 66 C92 52, 114 48, 122 62 C128 73, 118 85, 105 84 C96 83, 92 75, 92 66 Z" fill="url(#spRed1)" />
      <path d="M95 66 Q107 62 119 66 M98 75 Q108 72 117 75 M106 53 L106 82" stroke="#111827" stroke-width="1.2" opacity="0.65" />
      <polygon points="96,65 106,68 102,74" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
      <polygon points="120,64 110,68 114,74" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
    </svg>

    <!-- Pose 2: Salto acrobatico en el aire -->
    <svg class="spidey-pose pose-leap" viewBox="0 0 220 220" fill="none">
      <defs>
        <linearGradient id="spRed2" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#ef4444" />
          <stop offset="100%" stop-color="#991b1b" />
        </linearGradient>
        <linearGradient id="spBlue2" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#2563eb" />
          <stop offset="100%" stop-color="#1e3a8a" />
        </linearGradient>
      </defs>
      <!-- Brazos abiertos en impulso -->
      <path d="M118 88 L82 64 L48 46" stroke="url(#spBlue2)" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M132 92 L166 74 L192 54" stroke="url(#spRed2)" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" />
      <!-- Torso -->
      <path d="M114 82 C128 80, 138 92, 132 114 L112 120 C104 108, 106 90, 114 82 Z" fill="url(#spRed2)" />
      <!-- Piernas flexionadas en salto -->
      <path d="M112 118 L128 122 L98 158 L64 152 L60 164 L104 170 Z" fill="url(#spRed2)" />
      <path d="M122 120 L134 124 L148 164 L174 186 L164 194 L136 172 Z" fill="url(#spBlue2)" />
      <!-- Cabeza -->
      <path d="M114 60 C118 46, 138 48, 140 64 C142 76, 130 84, 118 80 C112 77, 112 67, 114 60 Z" fill="url(#spRed2)" />
      <polygon points="118,62 128,65 123,71" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
      <polygon points="138,63 129,66 133,72" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
    </svg>

    <!-- Pose 3: Pose heroica agachada -->
    <svg class="spidey-pose pose-crouch" viewBox="0 0 220 220" fill="none">
      <defs>
        <linearGradient id="spRed3" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#ef4444" />
          <stop offset="100%" stop-color="#991b1b" />
        </linearGradient>
        <linearGradient id="spBlue3" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#2563eb" />
          <stop offset="100%" stop-color="#1e3a8a" />
        </linearGradient>
      </defs>
      <!-- Torso inclinado -->
      <path d="M94 94 C112 90, 124 102, 118 124 L94 128 C86 116, 86 102, 94 94 Z" fill="url(#spRed3)" />
      <!-- Brazo delantero hacia abajo/afuera -->
      <path d="M92 102 L62 126 L44 156" stroke="url(#spBlue3)" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" />
      <!-- Brazo trasero hacia atras -->
      <path d="M116 102 L148 116 L176 104" stroke="url(#spRed3)" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" />
      <!-- Piernas en pose agachada -->
      <path d="M94 126 L112 128 L76 154 L46 156 L44 168 L82 166 Z" fill="url(#spBlue3)" />
      <path d="M106 126 L120 128 L136 162 L162 178 L154 188 L124 170 Z" fill="url(#spRed3)" />
      <!-- Cabeza levantada -->
      <path d="M84 72 C88 58, 110 58, 114 74 C116 86, 104 94, 92 90 C84 87, 82 79, 84 72 Z" fill="url(#spRed3)" />
      <polygon points="88,73 98,76 93,82" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
      <polygon points="110,74 101,77 105,83" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
    </svg>

    <!-- Pose 4: Giro aereo invertido -->
    <svg class="spidey-pose pose-flip" viewBox="0 0 220 220" fill="none">
      <defs>
        <linearGradient id="spRed4" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#ef4444" />
          <stop offset="100%" stop-color="#991b1b" />
        </linearGradient>
        <linearGradient id="spBlue4" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#2563eb" />
          <stop offset="100%" stop-color="#1e3a8a" />
        </linearGradient>
      </defs>
      <!-- Torso en pirueta -->
      <path d="M104 106 L128 92 L142 114 L118 128 Z" fill="url(#spRed4)" />
      <!-- Piernas hacia arriba -->
      <path d="M126 94 L140 86 L158 46 L178 32 L170 22 L146 38 Z" fill="url(#spBlue4)" />
      <path d="M116 98 L128 92 L106 54 L82 34 L74 44 L96 64 Z" fill="url(#spRed4)" />
      <!-- Brazos en giro -->
      <path d="M106 114 L74 128 L46 118" stroke="url(#spBlue4)" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M136 112 L166 134 L188 154" stroke="url(#spRed4)" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" />
      <!-- Cabeza -->
      <path d="M96 124 C104 114, 122 118, 124 132 C126 144, 112 152, 100 146 C94 142, 92 132, 96 124 Z" fill="url(#spRed4)" />
      <polygon points="100,129 109,132 105,138" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
      <polygon points="120,130 111,133 115,139" fill="#ffffff" stroke="#111827" stroke-width="2" stroke-linejoin="round" />
    </svg>
  </div>

  <main class="card">
    <div class="top-bar">
      <span class="mode-badge"><span class="web-dot"></span>SPIDER-MODE</span>
    </div>
    <h1>bpss tiktok</h1>
    <p class="sub">Descarga videos de TikTok en maxima resolucion con audio o extrae el audio en MP3 de forma rapida.</p>
    <form id="dlForm">
      <label for="url">Enlace de TikTok</label>
      <input id="url" name="url" type="url" placeholder="https://www.tiktok.com/@usuario/video/..." required />

      <label for="formato">Formato de salida</label>
      <select id="formato" name="formato">
        <option value="video">Video HD sin marca de agua (MP4)</option>
        <option value="audio">Solo audio de alta calidad (MP3)</option>
      </select>

      <button type="submit" id="btnSubmit">Lanzar Descarga</button>
    </form>
    <div id="status"></div>
  </main>

  <script>
    const form = document.getElementById("dlForm");
    const statusEl = document.getElementById("status");
    const btnEl = document.getElementById("btnSubmit");

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const url = document.getElementById("url").value.trim();
      const formato = document.getElementById("formato").value;
      if (!url) return;

      btnEl.disabled = true;
      statusEl.innerHTML = "Lanzando telarana y procesando descarga...";

      try {
        const res = await fetch("/api/download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url, formato })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          statusEl.innerHTML = "Error: " + (data.error || "No se pudo completar la descarga.");
        } else if (data.download_url) {
          statusEl.innerHTML = "Listo: <a class='download-link' href='" + data.download_url + "'>Descargar archivo</a>";
        } else {
          statusEl.innerHTML = "Completado.";
        }
      } catch (err) {
        statusEl.innerHTML = "Error de red al conectar con el servidor.";
      } finally {
        btnEl.disabled = false;
      }
    });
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

@app.route("/api/download", methods=["POST"])
def api_download():
    payload = request.get_json(silent=True) or {}
    url = (payload.get("url") or "").strip()
    mode = (payload.get("mode") or "video").strip().lower()
    if not url:
        return jsonify({"ok": False, "error": "URL requerida"}), 400

    out_dir = os.path.join(BASE_DIR, "downloads")
    os.makedirs(out_dir, exist_ok=True)
    _limpiar_temporales(out_dir)

    plantilla = os.path.join(out_dir, "%(id)s-%(height)sp.%(ext)s")
    base_cmd = [
        "yt-dlp",
        "--no-playlist",
        "--no-warnings",
        "--force-overwrites",
        "--socket-timeout", "15",
        "--retries", "2",
        "--fragment-retries", "2",
        "-o", plantilla,
    ]

    if mode == "audio":
        intentos = [
            base_cmd + ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0", url],
            base_cmd + ["-f", "ba/b", "-x", "--audio-format", "mp3", url],
        ]
    else:
        intentos = [
            base_cmd + ["-f", "bestvideo*+bestaudio/best", "--merge-output-format", "mp4", url],
            base_cmd + ["-f", "bv*+ba/b", "--merge-output-format", "mp4", url],
            base_cmd + ["-f", "best[ext=mp4]/best", url],
        ]

    ultimo_error = "No se pudo descargar el archivo"
    ok_descarga = False

    for idx, cmd in enumerate(intentos):
        _limpiar_temporales(out_dir)
        ok_descarga, ultimo_error = _ejecutar_ytdlp(cmd, timeout_seg=45)
        if ok_descarga:
            break
        if idx < len(intentos) - 1:
            time.sleep(1.5)

    if not ok_descarga:
        return jsonify({"ok": False, "error": ultimo_error}), 400

    candidatos = [
        os.path.join(out_dir, f) for f in os.listdir(out_dir)
        if os.path.isfile(os.path.join(out_dir, f))
        and not f.endswith(".part")
        and not f.endswith(".ytdl")
        and not f.endswith(".temp")
    ]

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

