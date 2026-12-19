# -*- coding: utf-8 -*-
"""Resumen de diagnostico del proyecto BPSS (web + APK).
NO modifica ni borra nada. Genera un resumen, lo copia al portapapeles y lo guarda
en el Escritorio como resumen_bpss.txt. Oculta claves/tokens/contrasenas.
Uso (dentro de la carpeta del proyecto):  python resumen_bpss.py
"""
import os, re, subprocess, sys, time

RAIZ = os.getcwd()
SALIDA = []
SKIP_DIRS = {".git", "Backups", "__pycache__", "node_modules", "tmp_work", "_bpss_work",
             "build", ".gradle", "ui_v2_sandbox"}
SECRETO = re.compile(r'(?i)((?:api[_-]?key|secret|token|passw(?:or)?d|client_secret|authorization)["\']?\s*[:=]\s*["\']?)[^\s"\',;]{6,}')


def p(texto=""):
    SALIDA.append(texto)


def limpio(linea):
    return SECRETO.sub(r"\1***", linea.rstrip("\n"))


def leer(ruta):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read().split("\n")
    except OSError:
        return None


def sec(titulo):
    p("")
    p("=" * 70)
    p(titulo)
    p("=" * 70)


def cmd(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=20, cwd=RAIZ)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return "(no se pudo ejecutar: %s)" % e


def mostrar_archivo(ruta, max_lineas=400):
    lineas = leer(ruta)
    if lineas is None:
        p("[NO EXISTE] " + os.path.relpath(ruta, RAIZ))
        return
    p("--- %s (%d lineas) ---" % (os.path.relpath(ruta, RAIZ), len(lineas)))
    for i, l in enumerate(lineas[:max_lineas], 1):
        p("%d: %s" % (i, limpio(l)))
    if len(lineas) > max_lineas:
        p("... (cortado, %d lineas mas)" % (len(lineas) - max_lineas))


def grep(ruta, patron, ctx=0, tope=60):
    lineas = leer(ruta)
    if lineas is None:
        p("[NO EXISTE] " + ruta)
        return
    rx = re.compile(patron, re.I)
    n = 0
    for i, l in enumerate(lineas):
        if rx.search(l):
            n += 1
            if n > tope:
                p("... (mas coincidencias omitidas)")
                break
            for j in range(max(0, i - ctx), min(len(lineas), i + ctx + 1)):
                marca = ">>" if j == i else "  "
                p("%s %d: %s" % (marca, j + 1, limpio(lineas[j])[:220]))
            if ctx:
                p("   ---")
    if n == 0:
        p("(sin coincidencias para: %s)" % patron)


def main():
    p("RESUMEN BPSS  %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    p("Carpeta: " + RAIZ)

    # 1. Git
    sec("1. GIT")
    p(cmd(["git", "log", "-8", "--oneline"]))
    p(cmd(["git", "status", "-sb"]))

    # 2. Mapa de archivos y que sirve / que sobra
    sec("2. ARCHIVOS DE LA RAIZ (clasificacion, no se borra nada)")
    vivos = {"app.py", "wsgi.py", "requirements.txt", "render.yaml", "motion_photo.py",
             "test_bucle_render.py", "templates", "static", "android", ".github", ".gitignore",
             "INSTRUCCIONES_PROYECTO.md", "logo.png"}
    for nombre in sorted(os.listdir(RAIZ)):
        ruta = os.path.join(RAIZ, nombre)
        if nombre in vivos:
            clase = "SIRVE"
        elif nombre in SKIP_DIRS or nombre.lower().startswith(("respaldo", "backups")):
            clase = "RESPALDO/BASURA (candidato a archivar)"
        elif re.match(r"(aplicar_|parche_|fix_|_preparar)", nombre):
            clase = "SCRIPT DE PARCHE (ya aplicado -> candidato a archivar)"
        elif nombre.lower().endswith((".bat", ".ps1")):
            clase = "ATAJO LOCAL (opcional)"
        elif nombre in (".git",):
            clase = "GIT"
        elif nombre == "run_bpss.py":
            clase = "PRUEBAS (algunas fallan por etiquetas viejas)"
        else:
            clase = "REVISAR"
        if os.path.isdir(ruta):
            tam = "carpeta"
        else:
            tam = "%d KB" % (os.path.getsize(ruta) // 1024)
        p("%-52s %-10s %s" % (nombre, tam, clase))

    sec("2b. STATIC (APK publicados)")
    st = os.path.join(RAIZ, "static")
    if os.path.isdir(st):
        for n in sorted(os.listdir(st)):
            f = os.path.join(st, n)
            if os.path.isfile(f):
                p("%-45s %6.1f MB  %s" % (n, os.path.getsize(f) / 1048576.0,
                                         time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(f)))))
    else:
        p("(no hay carpeta static)")

    # 3. Servidor
    sec("3. SERVIDOR (app.py)")
    app = os.path.join(RAIZ, "app.py")
    grep(app, r'^@app\.route|^@bp_|register_blueprint', tope=80)
    p("")
    p("Funciones clave presentes:")
    txt = "\n".join(leer(app) or [])
    for clave in ("api_motion", "api_motion_file", "api_motion_source", "make_loop_mp4", "_bpss_build_ydl_opts"):
        p("  %-24s %s" % (clave, "SI" if clave in txt else "NO"))
    mot = os.path.join(RAIZ, "motion_photo.py")
    mtxt = "\n".join(leer(mot) or [])
    for clave in ("def make_loop_mp4", "def extract_embedded_mp4", "def write_motion_photo"):
        p("  motion_photo.py %-26s %s" % (clave, "SI" if clave in mtxt else "NO"))

    # 4. Pagina web
    sec("4. PAGINA WEB (templates/index.html)")
    idx = os.path.join(RAIZ, "templates", "index.html")
    h = leer(idx)
    if h is None:
        p("[NO EXISTE] templates/index.html")
    else:
        t = "\n".join(h)
        p("Lineas: %d   Tamano: %d KB" % (len(h), len(t) // 1024))
        p("Veces que aparece id=\"bpssGalleryBtn\" (debe ser 1): %d" % len(re.findall(r'id="bpssGalleryBtn"', t)))
        p("Veces que aparece getElementById(\"bpssGalleryBtn\"): %d" % len(re.findall(r'getElementById\("bpssGalleryBtn"\)', t)))
        p("Etiquetas <script>: %d   </script>: %d" % (len(re.findall(r'<script', t)), len(re.findall(r'</script>', t))))
        p("Parche mostrar caja aplicado: %s" % ("SI" if 'box.classList.add("show");' in t and 'card.className = "result-body"' in t else "NO"))
        p("Parche elegir tramo aplicado: %s" % ("SI" if "bpssPickFromLink" in t else "NO"))
        p("")
        p("-- Contexto HTML del boton de galeria (12 lineas antes) --")
        grep(idx, r'id="bpssGalleryBtn"', ctx=12, tope=3)
        p("")
        p("-- Referencias a Android / WebView / userAgent --")
        grep(idx, r'AndroidBridge|navigator\.userAgent|\bwv\b|isApp|webview|android', tope=40)
        p("")
        p("-- Campos de archivo (input type=file) --")
        grep(idx, r'type\s*=\s*["\']?file|\.type\s*=\s*"file"|\.accept\s*=', tope=20)
        p("")
        p("-- Clicks, toques y bloqueos de eventos que podrian tapar el boton --")
        grep(idx, r'preventDefault|stopPropagation|touchstart|touchend|pointer-events|stopImmediate|serviceWorker', tope=40)
        p("")
        p("-- CSS que oculta pantallas/capas --")
        grep(idx, r'\.screen|overlay|z-index|position:\s*fixed', tope=30)

    # 5. APK
    sec("5. APK (carpeta android)")
    base = os.path.join(RAIZ, "android", "app", "src", "main")
    mostrar_archivo(os.path.join(base, "java", "com", "bpss", "tiktoks", "MainActivity.java"), 400)
    p("")
    mostrar_archivo(os.path.join(base, "AndroidManifest.xml"), 80)
    p("")
    mostrar_archivo(os.path.join(RAIZ, "android", "app", "build.gradle"), 60)
    p("")
    mostrar_archivo(os.path.join(RAIZ, ".github", "workflows", "build-apk.yml"), 60)

    # 6. Otros
    sec("6. OTROS ARCHIVOS")
    mostrar_archivo(os.path.join(RAIZ, "requirements.txt"), 40)
    mostrar_archivo(os.path.join(RAIZ, "render.yaml"), 40)
    mostrar_archivo(os.path.join(RAIZ, "wsgi.py"), 40)

    salida = "\n".join(SALIDA) + "\n"

    escritorio = os.path.join(os.path.expanduser("~"), "Desktop")
    if not os.path.isdir(escritorio):
        escritorio = RAIZ
    archivo = os.path.join(escritorio, "resumen_bpss.txt")
    with open(archivo, "w", encoding="utf-8") as f:
        f.write(salida)

    copiado = False
    if os.name == "nt":
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-Content -Raw -Encoding UTF8 -LiteralPath '%s' | Set-Clipboard" % archivo],
                           check=True, timeout=30)
            copiado = True
        except Exception as e:
            print("No se pudo copiar al portapapeles:", e)

    print("Listo. %d lineas." % len(SALIDA))
    print("Guardado en:", archivo)
    if copiado:
        print("Copiado al portapapeles: pegalo en el chat con Ctrl + V.")
    else:
        print("Adjunta ese archivo en el chat (clip -> Archivo).")


if __name__ == "__main__":
    sys.exit(main())
