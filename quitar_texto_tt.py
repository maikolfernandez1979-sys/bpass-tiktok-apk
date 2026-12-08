from pathlib import Path

p = Path("app.py")
src = p.read_text(encoding="utf-8")

updated = src.replace('      <span class="tt-tag">Jovenes Titanes</span>\n', '')
updated = updated.replace('      <span class="tt-tag">Jovenes Titanes</span>', '')
updated = updated.replace('    .tt-tag {\n      display: inline-block;\n      padding: 5px 10px;\n      border-radius: 8px;\n      font-size: 12px;\n      font-weight: 700;\n      background: rgba(37, 99, 235, 0.25);\n      border: 1px solid rgba(147, 197, 253, 0.45);\n      color: #bfdbfe;\n      margin-bottom: 8px;\n    }\n', '')

if updated == src:
    raise RuntimeError("No se encontro el texto de Jovenes Titanes en app.py")

p.write_text(updated, encoding="utf-8")
print("OK: Texto Jovenes Titanes eliminado de app.py")