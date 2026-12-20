"""Utilidades para crear Motion Photos (un .jpg con un video .mp4 dentro).

Formato de Google: un bloque XMP en el JPG describe el video, y el MP4 va
pegado al final del archivo. Lo reconocen Google Fotos y las galerias de Android.

Funciones principales:
    build_motion_photo(jpg_bytes, mp4_bytes) -> bytes
    write_motion_photo(jpg_bytes, mp4_path, out_path)      (sin cargar el MP4 en memoria)
    make_short_mp4(ffmpeg_bin, src, dst, seconds=3, max_width=None, start=0)
    make_loop_mp4(ffmpeg_bin, short_mp4, dst, total_seconds, audio_path=None)
    media_duration(ffmpeg_bin, path) -> float | None
    extract_cover_jpg(ffmpeg_bin, video, dst_jpg)
    extract_embedded_mp4(jpg_bytes) -> bytes | None
"""
import os
import re
import shutil
import subprocess
import threading

XMP_HEADER = b"http://ns.adobe.com/xap/1.0/\x00"

# ffmpeg de a uno: dos trabajos a la vez pueden agotar la memoria del servidor gratis
_FFMPEG_LOCK = threading.BoundedSemaphore(1)


def _xmp_packet(video_size, cover_us=0):
    xmp = f"""<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="BpssMotionPhoto">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:GCamera="http://ns.google.com/photos/1.0/camera/"
    xmlns:Container="http://ns.google.com/photos/1.0/container/"
    xmlns:Item="http://ns.google.com/photos/1.0/container/item/"
    GCamera:MotionPhoto="1"
    GCamera:MotionPhotoVersion="1"
    GCamera:MotionPhotoPresentationTimestampUs="{int(cover_us)}"
    GCamera:MicroVideo="1"
    GCamera:MicroVideoVersion="1"
    GCamera:MicroVideoOffset="{video_size}"
    GCamera:MicroVideoPresentationTimestampUs="{int(cover_us)}">
   <Container:Directory>
    <rdf:Seq>
     <rdf:li rdf:parseType="Resource">
      <Container:Item Item:Mime="image/jpeg" Item:Semantic="Primary" Item:Length="0" Item:Padding="0"/>
     </rdf:li>
     <rdf:li rdf:parseType="Resource">
      <Container:Item Item:Mime="video/mp4" Item:Semantic="MotionPhoto" Item:Length="{video_size}" Item:Padding="0"/>
     </rdf:li>
    </rdf:Seq>
   </Container:Directory>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>"""
    return xmp.encode("utf-8")


def _strip_existing_xmp(jpg):
    """Quita bloques XMP que ya traiga el JPG para no duplicarlos."""
    out = bytearray(jpg[:2])
    i = 2
    n = len(jpg)
    while i + 4 <= n and jpg[i] == 0xFF:
        marker = jpg[i + 1]
        if marker in (0xDA, 0xD9):  # inicio de datos de imagen: copiar el resto tal cual
            break
        seglen = int.from_bytes(jpg[i + 2:i + 4], "big")
        if seglen < 2:
            break
        seg = jpg[i:i + 2 + seglen]
        is_xmp = marker == 0xE1 and seg[4:4 + len(XMP_HEADER)] == XMP_HEADER
        if not is_xmp:
            out += seg
        i += 2 + seglen
    out += jpg[i:]
    return bytes(out)


def _jpg_part(jpg_bytes, video_size, cover_us=0):
    """Devuelve la parte JPG de la Motion Photo (con el XMP ya insertado)."""
    if not jpg_bytes or jpg_bytes[:2] != b"\xff\xd8":
        raise ValueError("La imagen no es un JPG valido")
    jpg_clean = _strip_existing_xmp(jpg_bytes)
    payload = XMP_HEADER + _xmp_packet(video_size, cover_us)
    seg_len = len(payload) + 2
    if seg_len > 0xFFFF:
        raise ValueError("El bloque XMP es demasiado grande")
    return jpg_clean[:2] + b"\xff\xe1" + seg_len.to_bytes(2, "big") + payload + jpg_clean[2:]


def build_motion_photo(jpg_bytes, mp4_bytes):
    """Une un JPG y un MP4 en una Motion Photo y devuelve los bytes."""
    if not mp4_bytes or len(mp4_bytes) < 1024 or b"ftyp" not in mp4_bytes[:64]:
        raise ValueError("El video no es un MP4 valido")
    return _jpg_part(jpg_bytes, len(mp4_bytes)) + mp4_bytes


def write_motion_photo(jpg_bytes, mp4_path, out_path, cover_us=0):
    """Igual que build_motion_photo pero escribe a disco sin cargar el MP4 en memoria."""
    size = os.path.getsize(mp4_path)
    if size < 1024:
        raise ValueError("El video no es un MP4 valido")
    with open(mp4_path, "rb") as f_check:
        if b"ftyp" not in f_check.read(64):
            raise ValueError("El video no es un MP4 valido")
    head = _jpg_part(jpg_bytes, size, cover_us)
    with open(out_path, "wb") as f_out:
        f_out.write(head)
        with open(mp4_path, "rb") as f_mp4:
            shutil.copyfileobj(f_mp4, f_out, 1024 * 1024)


def extract_embedded_mp4(jpg_bytes):
    """Si el JPG es una foto en movimiento, devuelve el MP4 que trae dentro.

    Devuelve None si es una foto normal (sin video dentro).
    """
    if not jpg_bytes or jpg_bytes[:2] != b"\xff\xd8":
        return None
    total = len(jpg_bytes)
    head = jpg_bytes[:262144]  # el XMP esta al principio del archivo

    # 1) Tamanos que declara el XMP (MicroVideoOffset o Item:Length del video)
    candidates = []
    for pattern in (rb'MicroVideoOffset="(\d+)"',
                    rb'Item:Mime="video/mp4"[^>]*?Item:Length="(\d+)"',
                    rb'Item:Length="(\d+)"[^>]*?Item:Mime="video/mp4"'):
        m = re.search(pattern, head)
        if m:
            candidates.append(int(m.group(1)))
    for size in candidates:
        if 1024 < size < total:
            tail = jpg_bytes[total - size:]
            if b"ftyp" in tail[:16]:
                return tail

    # 2) Respaldo: buscar el inicio de un MP4 dentro del archivo
    pos = jpg_bytes.find(b"ftyp", 1024)
    while pos != -1:
        if pos >= 4:
            box_size = int.from_bytes(jpg_bytes[pos - 4:pos], "big")
            if 8 <= box_size <= 64 and total - (pos - 4) > 1024:
                return jpg_bytes[pos - 4:]
        pos = jpg_bytes.find(b"ftyp", pos + 4)
    return None


# ESTABILIDAD_V1: ffmpeg con prioridad baja (si el sistema tiene 'nice')
def _con_nice(cmd):
    exe = shutil.which("nice") if os.name == "posix" else None
    return ([exe, "-n", "10"] + list(cmd)) if exe else list(cmd)


def _run(cmd, timeout, on_progress=None, total=None):
    """Ejecuta ffmpeg. Con 'on_progress' y 'total' (segundos de salida) informa el avance REAL
    (segundos ya procesados / segundos totales, de 0.0 a 1.0) leyendo '-progress' de ffmpeg."""
    with _FFMPEG_LOCK:
        if on_progress and total and float(total) > 0:
            return _run_con_progreso(cmd, timeout, on_progress, float(total))
        proc = subprocess.run(_con_nice(cmd), capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "error ffmpeg").strip().splitlines()
        raise RuntimeError(tail[-1] if tail else "error ffmpeg")


def _run_con_progreso(cmd, timeout, on_progress, total):
    cmd2 = _con_nice([cmd[0], "-progress", "pipe:1", "-nostats"] + list(cmd[1:]))
    proc = subprocess.Popen(cmd2, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    state = {"killed": False}

    def _matar():
        state["killed"] = True
        try:
            proc.kill()
        except Exception:
            pass

    watchdog = threading.Timer(timeout, _matar)
    watchdog.daemon = True
    watchdog.start()
    tail = []
    last = -1.0
    try:
        for line in proc.stdout:
            line = line.strip()
            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                try:
                    us = int(line.split("=", 1)[1])
                except ValueError:
                    continue
                frac = max(0.0, min(1.0, (us / 1000000.0) / total))
                if frac - last >= 0.01:
                    last = frac
                    try:
                        on_progress(frac)
                    except Exception:
                        pass
            elif "=" not in line and line:
                tail.append(line)
                del tail[:-15]
        proc.wait()
    finally:
        watchdog.cancel()
        try:
            proc.stdout.close()
        except Exception:
            pass
    if state["killed"]:
        raise RuntimeError("ffmpeg tardo demasiado y se detuvo")
    if proc.returncode != 0:
        raise RuntimeError(tail[-1] if tail else "error ffmpeg")
    try:
        on_progress(1.0)
    except Exception:
        pass


def make_short_mp4(ffmpeg_bin, src, dst, seconds=3, max_width=None, start=0, on_progress=None):
    """Corta un tramo (desde 'start', de 'seconds' de duracion) a MP4 H.264/AAC.

    Sin 'max_width' conserva la resolucion original (solo ajusta a medidas pares,
    que exige H.264). Calidad alta (crf 18).
    """
    cmd = [ffmpeg_bin, "-y"]
    if start and float(start) > 0:
        cmd += ["-ss", str(float(start))]
    if max_width:
        vf = f"scale='min({int(max_width)},iw)':-2"
    else:
        vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    # Pensado para TikTok: H.264 High, yuv420p, AAC estereo a 48 kHz y bitrate
    # acotado (25 Mbps) para que los bucles largos no pasen del limite de peso.
    cmd += [
        "-threads", "1",
        "-i", src,
        "-t", str(seconds),
        "-vf", vf,
        "-c:v", "libx264",
        "-profile:v", "high",
        "-preset", "veryfast",
        "-crf", "14",
        "-maxrate", "25M",
        "-bufsize", "50M",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ac", "2",
        "-ar", "48000",
        "-movflags", "+faststart",
        "-threads", "1",
        dst,
    ]
    _run(cmd, 180, on_progress, float(seconds))


def make_loop_mp4(ffmpeg_bin, short_mp4, dst, total_seconds, audio_path=None, on_progress=None):
    """Repite el clip en bucle hasta 'total_seconds'. Sin recodificar el video.

    Con 'audio_path' el audio del archivo reemplaza al del clip (y se corta a
    'total_seconds'); sin el, se repite tambien el sonido del clip.
    """
    cmd = [ffmpeg_bin, "-y", "-stream_loop", "-1", "-i", short_mp4]
    if audio_path:
        cmd += [
            "-i", audio_path,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        ]
    else:
        cmd += ["-c", "copy"]
    cmd += ["-t", f"{float(total_seconds):.3f}", "-movflags", "+faststart", dst]
    _run(cmd, 240, on_progress, float(total_seconds))


def media_duration(ffmpeg_bin, path):
    """Duracion en segundos de un audio/video (leida con ffmpeg; no hace falta ffprobe)."""
    proc = subprocess.run([ffmpeg_bin, "-hide_banner", "-i", path],
                          capture_output=True, text=True, timeout=60)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_cover_jpg(ffmpeg_bin, video, dst_jpg, at=0.0):
    """Saca el primer fotograma del video como JPG (la parte 'foto')."""
    _run([ffmpeg_bin, "-y", "-ss", "%.3f" % max(0.0, float(at or 0)), "-i", video, "-frames:v", "1", "-q:v", "1", dst_jpg], 60)
