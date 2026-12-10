import os
import subprocess

lines = ["=== PREPARACION Y PASOS PARA GOOGLE SEARCH CONSOLE ==="]
aux = "_limpiar_final.py"

if os.path.isfile(aux):
    os.remove(aux)
    lines.append(f"Borrado archivo temporal: {aux}")

for cmd in [
    ["git", "add", "-A"],
    ["git", "commit", "-m", "chore(clean): eliminar _limpiar_final.py"],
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
    "URL a registrar: https://bpss-tiktoks.onrender.com/",
    "Sitemap a enviar: sitemap.xml",
])

open("_resumen_sc_pasos.txt", "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
