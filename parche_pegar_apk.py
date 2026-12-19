# -*- coding: utf-8 -*-
"""Parche: el boton "Pegar" usa el portapapeles nativo del APK (AndroidBridge.getClipboardText)
y, si no existe (Chrome), sigue usando navigator.clipboard como antes.
Uso:  python parche_pegar_apk.py   (dentro de la carpeta del proyecto)
Respalda templates/index.html en Backups/pegar_<fecha>/. Es idempotente."""
import os, re, shutil, sys, time

RAIZ = os.getcwd()
IDX = os.path.join(RAIZ, "templates", "index.html")
if not os.path.isfile(IDX):
    print("[ERROR] Ejecuta esto dentro de la carpeta del proyecto."); sys.exit(1)

txt = open(IDX, encoding="utf-8").read()
if "nativeClip" in txt:
    print("[OK] Ya estaba aplicado. Sin cambios."); sys.exit(0)

PAT = re.compile(r'(?P<ind>[ \t]*)if \(navigator\.clipboard && typeof navigator\.clipboard\.readText === "function"\) \{')
m = PAT.findall(txt)
if len(m) != 1:
    print("[ERROR] Esperaba 1 coincidencia del boton Pegar y encontre %d. No toque nada." % len(m)); sys.exit(1)

def repl(mo):
    i = mo.group("ind")
    bloque = (
        i + 'if (window.AndroidBridge && typeof window.AndroidBridge.getClipboardText === "function") {\n'
        + i + '  var nativeClip = window.AndroidBridge.getClipboardText();\n'
        + i + '  if (nativeClip && nativeClip.trim()) { setInputValue(nativeClip.trim()); showMsg("Enlace pegado."); return; }\n'
        + i + '}\n'
    )
    return bloque + mo.group(0)

nuevo = PAT.sub(repl, txt, count=1)
dest = os.path.join(RAIZ, "Backups", "pegar_" + time.strftime("%Y%m%d_%H%M%S"), "templates")
os.makedirs(dest, exist_ok=True)
shutil.copy2(IDX, dest)
open(IDX, "w", encoding="utf-8", newline="").write(nuevo)
print("[OK] Listo. Respaldo en", os.path.dirname(dest))
