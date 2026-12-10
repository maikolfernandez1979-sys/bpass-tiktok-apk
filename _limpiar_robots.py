import ast
import os
import re
import subprocess

lines = ["=== LIMPIEZA DE ROBOTS.TXT Y ARCHIVO AUXILIAR ==="]

aux_file = "_aplicar_seo_google.py"
if os.path.isfile(aux_file):
    os.remove(aux_file)
    lines.append(f"Eliminado archivo auxiliar: {aux_file}")

app_path = "app.py"
src = open(app_path, encoding="utf-8", errors="replace").read()
ast.parse(src, filename=app_path)

new_fn = (
    '@app.route("/robots.txt", methods=["GET"])\n'
    "def robots_txt():\n"
    '    body = "User-agent: *\\nAllow: /\\n\\nSitemap: https://bpss-tiktoks.onrender.com/sitemap.xml\\n"\n'
    '    return Response(body, mimetype="text/plain; charset=utf-8")'
)

updated, n = re.subn(
    r'@app\.route\("/robots\.txt"[^\n]*\)\s*\ndef robots_txt\(\):[\s\S]*?return Response\([^\n]*\)',
    lambda _: new_fn,
    src,
    count=1,
)

if n > 0:
    ast.parse(updated, filename=app_path)
    open(app_path, "w", encoding="utf-8", newline="\n").write(updated)
    lines.append("robots_txt() normalizado sin duplicados (AST: OK)")
else:
    lines.append("AVISO: no se encontro robots_txt() en app.py")

for cmd in [
    ["git", "add", "-A"],
    ["git", "commit", "-m", "fix(seo): limpiar duplicado en /robots.txt y quitar script temporal"],
    ["git", "push", "origin", "main"],
    ["git", "status", "-s"],
]:
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    lines.append(f"CMD: {' '.join(cmd)} -> rc={r.returncode}")
    if r.stdout.strip():
        lines.append(r.stdout.strip())
    if r.stderr.strip():
        lines.append(r.stderr.strip())

open("_resumen_robots_limpio.txt", "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
