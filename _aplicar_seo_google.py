import ast
import os
import re
import subprocess

lines = ["=== CONFIGURACION BASE PARA INDEXACION EN GOOGLE ==="]
base_url = "https://bpss-tiktoks.onrender.com/"

# 1. Borrar script auxiliar anterior si existe en la raiz
aux_file = "_aplicar_thumb_video.py"
if os.path.isfile(aux_file):
    os.remove(aux_file)
    lines.append(f"Eliminado archivo auxiliar: {aux_file}")

# 2. Agregar rutas /robots.txt y /sitemap.xml en app.py si no existen
app_path = "app.py"
asrc = open(app_path, encoding="utf-8", errors="replace").read()
ast.parse(asrc, filename=app_path)

seo_routes = '''

@app.route("/robots.txt", methods=["GET"])
def robots_txt():
    body = "User-agent: *\\nAllow: /\\nSitemap: https://bpss-tiktoks.onrender.com/sitemap.xml\\n"
    return Response(body, mimetype="text/plain; charset=utf-8")


@app.route("/sitemap.xml", methods=["GET"])
def sitemap_xml():
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\\n'
        '  <url>\\n'
        '    <loc>https://bpss-tiktoks.onrender.com/</loc>\\n'
        '    <changefreq>daily</changefreq>\\n'
        '    <priority>1.0</priority>\\n'
        '  </url>\\n'
        '</urlset>\\n'
    )
    return Response(xml, mimetype="application/xml; charset=utf-8")
'''

if 'def robots_txt(' not in asrc and 'def sitemap_xml(' not in asrc:
    marker = "if __name__ =="
    if marker in asrc:
        idx = asrc.index(marker)
        asrc = asrc[:idx] + seo_routes.lstrip("\n") + "\n\n" + asrc[idx:]
    else:
        asrc = asrc + "\n" + seo_routes
    ast.parse(asrc, filename=app_path)
    open(app_path, "w", encoding="utf-8", newline="\n").write(asrc)
    lines.append("Rutas /robots.txt y /sitemap.xml agregadas a app.py (AST: OK)")
else:
    lines.append("Rutas /robots.txt y /sitemap.xml ya presentes en app.py (AST: OK)")

# 3. Asegurar meta description y canonical en templates/index.html
html_path = os.path.join("templates", "index.html")
hsrc = open(html_path, encoding="utf-8", errors="replace").read()

if 'name="description"' not in hsrc.lower():
    meta_desc = '<meta name="description" content="Descarga videos y audios de TikTok sin marca de agua y visualiza portadas o fotos desde Bpss TikToks.">'
    hsrc = re.sub(r"(</head>)", meta_desc + "\n" + r"\1", hsrc, count=1, flags=re.I)

if 'rel="canonical"' not in hsrc.lower():
    canon = f'<link rel="canonical" href="{base_url}">'
    hsrc = re.sub(r"(</head>)", canon + "\n" + r"\1", hsrc, count=1, flags=re.I)

noind = bool(re.search(r'name=["\']robots["\'][^>]*noindex', hsrc, flags=re.I))
open(html_path, "w", encoding="utf-8", newline="\n").write(hsrc)
lines.append(f"templates/index.html actualizado | noindex={noind}")

for cmd in [
    ["git", "add", "-A"],
    ["git", "commit", "-m", "feat(seo): agregar robots.txt, sitemap.xml y meta etiquetas para https://bpss-tiktoks.onrender.com/"],
    ["git", "push", "origin", "main"],
    ["git", "status", "-s"],
]:
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    lines.append(f"CMD: {' '.join(cmd)} -> rc={r.returncode}")
    if r.stdout.strip():
        lines.append(r.stdout.strip())
    if r.stderr.strip():
        lines.append(r.stderr.strip())

open("_resumen_seo_google.txt", "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
