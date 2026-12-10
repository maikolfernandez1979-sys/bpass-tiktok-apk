import os
import subprocess
import urllib.error
import urllib.request

lines = ["=== ESTADO EN VIVO Y GUIA GOOGLE SEARCH CONSOLE ==="]

aux_file = "_limpiar_robots.py"
if os.path.isfile(aux_file):
    os.remove(aux_file)
    lines.append(f"Borrado archivo auxiliar: {aux_file}")

urls = [
    "https://bpss-tiktoks.onrender.com/",
    "https://bpss-tiktoks.onrender.com/robots.txt",
    "https://bpss-tiktoks.onrender.com/sitemap.xml",
]

for u in urls:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            lines.append(f"OK {resp.status} -> {u} (bytes={len(body)})")
            if u.endswith("/robots.txt"):
                lines.append("--- contenido robots.txt ---")
                lines.append(body.strip())
            elif u.endswith("/sitemap.xml"):
                lines.append("--- contenido sitemap.xml ---")
                lines.append(body.strip())
    except urllib.error.HTTPError as e:
        lines.append(f"HTTP {e.code} -> {u}")
    except Exception as e:
        lines.append(f"ERROR -> {u}: {e}")

for cmd in [
    ["git", "add", "-A"],
    ["git", "commit", "-m", "chore(clean): quitar _limpiar_robots.py de la raiz"],
    ["git", "push", "origin", "main"],
    ["git", "status", "-s"],
]:
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    lines.append(f"CMD: {' '.join(cmd)} -> rc={r.returncode}")
    if r.stdout.strip():
        lines.append(r.stdout.strip())
    if r.stderr.strip():
        lines.append(r.stderr.strip())

lines.extend([
    "",
    "=== QUE HACER EN GOOGLE SEARCH CONSOLE ===",
    "1. Entra a Google Search Console con tu cuenta de Google.",
    "2. Pulsa Anadir propiedad -> elige Prefijo de la URL -> pega: https://bpss-tiktoks.onrender.com/",
    "3. Completa la verificacion de propiedad que te muestre Google.",
    "4. Arriba en Inspeccionar cualquier URL, pega https://bpss-tiktoks.onrender.com/ y pulsa Solicitar indexacion.",
    "5. En el menu izquierdo ve a Sitemaps, escribe sitemap.xml y pulsa Enviar.",
])

open("_resumen_google_sc.txt", "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
