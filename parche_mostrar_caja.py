# -*- coding: utf-8 -*-
"""Parche: hace visible la caja de resultados (resultBox) para
"Foto animada" y "Desde mi galeria". Idempotente, con copia de seguridad."""
import os, re, shutil, sys, time

RAIZ = os.getcwd()
IDX = os.path.join(RAIZ, "templates", "index.html")
if not os.path.isfile(IDX):
    print("[ERROR] Ejecuta esto dentro de la carpeta del proyecto (no encuentro templates/index.html).")
    sys.exit(1)

txt = open(IDX, encoding="utf-8").read()

# Los dos paneles mios abren con este bloque; tu CSS oculta .result-box hasta que tiene la clase "show"
PAT = re.compile(
    r'(?P<a>if \(!box\) return;\n)(?P<b>\s*)(?P<c>box\.innerHTML = "";\n\s*var card = document\.createElement\("div"\);\n\s*card\.className = "result-body";)'
)

def repl(m):
    ind = m.group("b")
    return (m.group("a") + ind + 'box.classList.add("show");\n' + ind + m.group("c"))

nuevo, n = PAT.subn(repl, txt)
print("Paneles encontrados:", n)

if n == 0:
    if 'box.classList.add("show");' in txt and 'card.className = "result-body"' in txt:
        print("[OK] Ya estaba aplicado. No hay cambios.")
    else:
        print("[ERROR] No encontre los paneles de Foto animada / galeria. No toque nada.")
        sys.exit(1)
    sys.exit(0)

# Evitar doble aplicacion
if 'box.classList.add("show");\n' in txt and txt.count('box.classList.add("show");') >= n + 5:
    pass

ts = time.strftime("%Y%m%d_%H%M%S")
dest = os.path.join(RAIZ, "Backups", "caja_" + ts, "templates")
os.makedirs(dest, exist_ok=True)
shutil.copy2(IDX, dest)
open(IDX, "w", encoding="utf-8", newline="").write(nuevo)
print("[OK] Listo. Copia de seguridad en", os.path.dirname(dest))
