import os
import subprocess

lines = ["=== LIMPIEZA FINAL Y ESTADO GIT ==="]
aux = "_paso_google_sc.py"
if os.path.isfile(aux):
    os.remove(aux)
    lines.append(f"Borrado: {aux}")

for cmd in [
    ["git", "add", "-A"],
    ["git", "commit", "-m", "chore(clean): quitar _paso_google_sc.py"],
    ["git", "push", "origin", "main"],
    ["git", "status", "-s"],
]:
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    lines.append(f"CMD: {' '.join(cmd)} -> rc={r.returncode}")
    if r.stdout.strip():
        lines.append(r.stdout.strip())
    if r.stderr.strip():
        lines.append(r.stderr.strip())

open("_resumen_final.txt", "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
