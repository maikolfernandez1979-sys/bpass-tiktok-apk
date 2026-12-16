"""Utilidades para crear Motion Photos (un .jpg con un video .mp4 dentro).

Formato de Google: un bloque XMP en el JPG describe el video, y el MP4 va
pegado al final del archivo. Lo reconocen Google Fotos y las galerias de Android.

Funciones principales:
    build_motion_photo(jpg_bytes, mp4_bytes) -> bytes
    make_short_mp4(ffmpeg_bin, src, dst, seconds=3, max_width=720)
    extract_cover_jpg(ffmpeg_bin, video, dst_jpg)
"""
import subprocess

XMP_HEADER = b"http://ns.adobe.com/xap/1.0/\x00"


def _xmp_packet(video_size):
    xmp = f"""<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="BpssMotionPhoto">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:GCamera="http://ns.google.com/photos/1.0/camera/"
    xmlns:Container="http://ns.google.com/photos/1.0/container/"
    xmlns:Item="http://ns.google.com/photos/1.0/container/item/"
    GCamera:MotionPhoto="1"
    GCamera:MotionPhotoVersion="1"
    GCamera:MotionPhotoPresentationTimestampUs="0"
    GCamera:MicroVideo="1"
    GCamera:MicroVideoVersion="1"
    GCamera:MicroVideoOffset="{video_size}"
    GCamera:MicroVideoPresentationTimestampUs="0">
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


def build_motion_photo(jpg_bytes, mp4_bytes):
    """Une un JPG y un MP4 en una Motion Photo y devuelve los bytes."""
    if not jpg_bytes or jpg_bytes[:2] != b"\xff\xd8":
        raise ValueError("La imagen no es un JPG valido")
    if not mp4_bytes or len(mp4_bytes) < 1024 or b"ftyp" not in mp4_bytes[:64]:
        raise ValueError("El video no es un MP4 valido")

    jpg_clean = _strip_existing_xmp(jpg_bytes)
    payload = XMP_HEADER + _xmp_packet(len(mp4_bytes))
    seg_len = len(payload) + 2
    if seg_len > 0xFFFF:
        raise ValueError("El bloque XMP es demasiado grande")

    return (
        jpg_clean[:2]
        + b"\xff\xe1"
        + seg_len.to_bytes(2, "big")
        + payload
        + jpg_clean[2:]
        + mp4_bytes
    )


def make_short_mp4(ffmpeg_bin, src, dst, seconds=3, max_width=720):
    """Recorta el video a unos segundos y lo deja en MP4 H.264/AAC compatible."""
    cmd = [
        ffmpeg_bin, "-y",
        "-i", src,
        "-t", str(seconds),
        "-vf", f"scale='min({max_width},iw)':-2",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-movflags", "+faststart",
        dst,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "error ffmpeg").strip().splitlines()
        raise RuntimeError(tail[-1] if tail else "error ffmpeg")


def extract_cover_jpg(ffmpeg_bin, video, dst_jpg):
    """Saca el primer fotograma del video como JPG (la parte 'foto')."""
    cmd = [
        ffmpeg_bin, "-y",
        "-i", video,
        "-frames:v", "1",
        "-q:v", "2",
        dst_jpg,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "error ffmpeg").strip().splitlines()
        raise RuntimeError(tail[-1] if tail else "error ffmpeg")
