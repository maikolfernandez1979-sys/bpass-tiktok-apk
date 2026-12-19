# Genera los iconos del APK (todas las densidades) a partir del logo de la web.
import os, sys
from PIL import Image

src = sys.argv[1] if len(sys.argv) > 1 else "logo.png"
res = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "src", "main", "res")
sizes = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}

img = Image.open(src).convert("RGBA")
lado = max(img.size)
cuadro = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))   # cuadrado, sin deformar el logo
cuadro.paste(img, ((lado - img.width) // 2, (lado - img.height) // 2), img)

for dens, px in sizes.items():
    d = os.path.join(res, "mipmap-" + dens)
    os.makedirs(d, exist_ok=True)
    out = cuadro.resize((px, px), Image.LANCZOS)
    out.save(os.path.join(d, "ic_launcher.png"))
    out.save(os.path.join(d, "ic_launcher_round.png"))
    print("icono", dens, px)
