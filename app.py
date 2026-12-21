import json
import logging
import os
import re
import shutil
import subprocess
import uuid
from urllib.parse import urlparse
import requests
from flask import Flask, Response, jsonify, render_template, request, send_file

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("bpss-tiktoks")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TMP_WORK_DIR = os.path.join("/tmp", "bpss_work") if os.path.exists("/tmp") else os.path.join(BASE_DIR, "_bpss_work")
os.makedirs(TMP_WORK_DIR, exist_ok=True)

import time as _time

def _bpss_cleanup_tmp(max_age_sec=900):
    try:
        if not os.path.isdir(TMP_WORK_DIR):
            return
        now = _time.time()
        for entry in os.listdir(TMP_WORK_DIR):
            full = os.path.join(TMP_WORK_DIR, entry)
            if os.path.isdir(full):
                try:
                    if (now - os.path.getmtime(full)) > max_age_sec:
                        shutil.rmtree(full, ignore_errors=True)
                except Exception:
                    pass
    except Exception:
        pass


def _bpss_purge_boot():
    """Al arrancar: borra restos viejos del cache temporal (mas de 60 s) para empezar limpio."""
    import glob
    try:
        now = _time.time()
        rutas = [os.path.join(TMP_WORK_DIR, e) for e in os.listdir(TMP_WORK_DIR)]
        for patron in ("bpss_motion_*", "bpss_msrc_*"):
            rutas += glob.glob(os.path.join(os.path.dirname(TMP_WORK_DIR), patron))
        for full in rutas:
            try:
                if os.path.isdir(full) and (now - os.path.getmtime(full)) > 60:
                    shutil.rmtree(full, ignore_errors=True)
            except Exception:
                pass
    except Exception:
        pass


_bpss_purge_boot()


ALLOWED_HOSTS = {
    "tiktok.com",
    "www.tiktok.com",
    "m.tiktok.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
    "tiktokv.com",
    "www.tiktokv.com",
}

MEDIA_HOST_SUFFIXES = (
    "tiktok.com",
    "tiktokcdn.com",
    "tiktokcdn-us.com",
    "tiktokcdn-eu.com",
    "tiktokv.com",
    "muscdn.com",
    "byteoversea.com",
    "ibyteimg.com",
)

UA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Referer": "https://www.tiktok.com/",
}


def is_valid_tiktok_url(raw_url):
    try:
        parsed = urlparse((raw_url or "").strip())
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.hostname or "").lower().rstrip(".")
        if not host:
            return False
        if len(raw_url or "") > 2048 or "@" in parsed.netloc or parsed.port not in (None, 80, 443):
            return False
        return host in ALLOWED_HOSTS or host.endswith(".tiktok.com") or host.endswith(".tiktokv.com")
    except Exception:
        return False


def is_safe_media_url(raw_url):
    try:
        parsed = urlparse((raw_url or "").strip())
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.hostname or "").lower().rstrip(".")
        if not host:
            return False
        return any(host == s or host.endswith("." + s) for s in MEDIA_HOST_SUFFIXES)
    except Exception:
        return False


def safe_slug(text, fallback):
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", (text or "").strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned[:60] if cleaned else fallback


_BPSS_FFMPEG_PATH_CACHE = {"path": None, "checked": False}

def _bpss_get_ffmpeg_path():
    if _BPSS_FFMPEG_PATH_CACHE["checked"]:
        return _BPSS_FFMPEG_PATH_CACHE["path"]
    _BPSS_FFMPEG_PATH_CACHE["checked"] = True
    found = shutil.which("ffmpeg")
    if not found:
        try:
            import imageio_ffmpeg
            found = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            found = ""
    _BPSS_FFMPEG_PATH_CACHE["path"] = found or ""
    return _BPSS_FFMPEG_PATH_CACHE["path"]


def extract_photos_with_gallery_dl(url):
    photos = []
    title = "bpss_tiktok_fotos"
    try:
        cmd = ["gallery-dl", "--dump-json", "--no-download", url]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        if proc.returncode == 0 and proc.stdout:
            for line in proc.stdout.splitlines():
                line = line.strip()
                if not line.startswith("{"):
                    continue
                obj = json.loads(line)
                if isinstance(obj, list) and len(obj) >= 2:
                    kind = obj[0]
                    payload = obj[1]
                    if kind == 2 and isinstance(payload, str) and payload.startswith("http"):
                        if is_safe_media_url(payload) and payload not in photos:
                            photos.append(payload)
                    elif isinstance(payload, dict):
                        for key in ("description", "title", "post_id", "id"):
                            if payload.get(key) and title == "bpss_tiktok_fotos":
                                title = str(payload.get(key))
    except Exception:
        pass
    return title, photos


def extract_photos_from_page(url):
    photos = []
    title = "bpss_tiktok_fotos"
    try:
        resp = requests.get(url, headers=UA_HEADERS, timeout=8, allow_redirects=True)
        resp.raise_for_status()
        html_txt = resp.text

        m_title = re.search(r"<title[^>]*>(.*?)</title>", html_txt, flags=re.I | re.S)
        if m_title:
            t_clean = " ".join(m_title.group(1).split()).strip()
            if t_clean:
                title = t_clean

        pattern = r'https?://[^"\'<> \t\r\n]+(?:tos-useast|tos-maliva|p16-sign|p19-sign|p77-sign|tiktokcdn)[^"\'<> \t\r\n]*'
        for c in re.findall(pattern, html_txt):
            clean_u = c.replace("\\u002F", "/").replace("\\/", "/").replace("&amp;", "&").strip(" \"'")
            low_u = clean_u.lower()
            if any(ext in low_u for ext in (".jpeg", ".jpg", ".webp", ".png")) and "avatar" not in low_u:
                if is_safe_media_url(clean_u) and clean_u not in photos:
                    photos.append(clean_u)
    except Exception:
        pass
    return title, photos


# === BPSS_CAROUSEL_FALLBACK_START ===
def _bpss_resolve_url(raw_url):
    u = (raw_url or "").strip()
    if not u:
        return u
    try:
        r = requests.head(u, headers=UA_HEADERS, allow_redirects=True, timeout=6)
        if r.url:
            return r.url
    except Exception:
        pass
    try:
        r = requests.get(u, headers=UA_HEADERS, allow_redirects=True, timeout=6, stream=True)
        final_u = r.url or u
        r.close()
        return final_u
    except Exception:
        return u

def _bpss_pick_thumbnail(info_obj):
    if not isinstance(info_obj, dict):
        return ""
    thumb = info_obj.get("thumbnail") or ""
    if isinstance(thumb, str) and thumb.startswith("http") and is_safe_media_url(thumb):
        return thumb
    thumbs = info_obj.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        for t in reversed(thumbs):
            if isinstance(t, dict):
                tu = t.get("url") or ""
                if isinstance(tu, str) and tu.startswith("http") and is_safe_media_url(tu):
                    return tu
    return ""

def _bpss_extract_carousel_all(url):
    resolved = _bpss_resolve_url(url)
    photos = []
    title = "bpss_tiktok_fotos"

    def add_photo(candidate):
        if not isinstance(candidate, str):
            return
        c = candidate.replace("\\u002F", "/").replace("\\/", "/").replace("&amp;", "&").strip()
        if not c.startswith("http"):
            return
        low = c.lower()
        if any(bad in low for bad in ("avatar", "1652", "musically_maliva_obj/1652", ".mp4", ".mp3", ".m3u8", ".js", ".css")):
            return
        if is_safe_media_url(c) and c not in photos:
            photos.append(c)

    # A) gallery-dl sobre URL resuelta y original
    for target in (resolved, url):
        if photos:
            break
        try:
            proc = subprocess.run(
                ["gallery-dl", "--dump-json", "--no-download", target],
                capture_output=True,
                text=True,
                timeout=12,
            )
            if proc.returncode == 0 and proc.stdout:
                for line in proc.stdout.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    if isinstance(obj, list) and len(obj) >= 2:
                        kind = obj[0]
                        payload = obj[1]
                        extra = obj[2] if len(obj) >= 3 else None
                        if kind == 2:
                            if isinstance(payload, str):
                                add_photo(payload)
                            if isinstance(extra, str):
                                add_photo(extra)
                            if isinstance(extra, dict):
                                for k in ("url", "display_url", "image_url", "src"):
                                    add_photo(extra.get(k))
                        elif isinstance(payload, dict):
                            for k in ("description", "title", "post_id", "id"):
                                if payload.get(k) and title == "bpss_tiktok_fotos":
                                    title = str(payload.get(k))
        except Exception:
            pass

    # B) HTML / JSON embebido de TikTok (carruseles / imagePost)
    if not photos:
        try:
            resp = requests.get(resolved, headers=UA_HEADERS, timeout=8, allow_redirects=True)
            resp.raise_for_status()
            html_txt = resp.text
            m_title = re.search(r"<title[^>]*>(.*?)</title>", html_txt, flags=re.I | re.S)
            if m_title:
                t_clean = " ".join(m_title.group(1).split()).strip()
                if t_clean and title == "bpss_tiktok_fotos":
                    title = t_clean

            raw_urls = re.findall(r'https?:\\?/\\?/[^"\'<>\\s]+', html_txt)
            for ru in raw_urls:
                clean_u = ru.replace("\\/", "/").replace("\\u002F", "/").replace("&amp;", "&").strip('"\'')
                low_u = clean_u.lower()
                if any(ext in low_u for ext in (".jpeg", ".jpg", ".webp", ".png")):
                    if any(tag in low_u for tag in ("tos-useast", "tos-maliva", "p16-sign", "p19-sign", "p77-sign", "tiktokcdn")):
                        add_photo(clean_u)
        except Exception:
            pass

    # C) Respaldo con yt-dlp
    if not photos:
        try:
            import yt_dlp
            ydl_opts = _bpss_build_ydl_opts({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True})
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(resolved, download=False) or {}
            if info.get("title") and title == "bpss_tiktok_fotos":
                title = str(info.get("title"))
            for entry in (info.get("entries") or []):
                if isinstance(entry, dict):
                    add_photo(entry.get("url"))
                    add_photo(entry.get("thumbnail"))
            for fmt in (info.get("formats") or []):
                if isinstance(fmt, dict):
                    ext = str(fmt.get("ext") or "").lower()
                    if ext in ("jpg", "jpeg", "png", "webp"):
                        add_photo(fmt.get("url"))
        except Exception:
            pass

    return title, photos
# === BPSS_CAROUSEL_FALLBACK_END ===

# === BPSS_CAROUSEL_SOLUCION_START ===
_BPSS_MOBILE_UA = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Referer": "https://www.tiktok.com/",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

def _bpss_resolve_tiktok_url(raw_url):
    u = (raw_url or "").strip()
    if not u:
        return u
    for hdrs in (UA_HEADERS, _BPSS_MOBILE_UA):
        try:
            r = requests.get(u, headers=hdrs, allow_redirects=True, timeout=6, stream=True)
            final_u = r.url or u
            r.close()
            if final_u and final_u != u:
                return final_u
        except Exception:
            pass
    return u

def _bpss_collect_carousel_from_obj(obj, out_list, title_ref):
    if isinstance(obj, dict):
        if not title_ref[0]:
            for tk in ("desc", "description", "title"):
                tv = obj.get(tk)
                if isinstance(tv, str) and tv.strip():
                    title_ref[0] = tv.strip()
                    break

        if "imagePost" in obj and isinstance(obj["imagePost"], dict):
            imgs = obj["imagePost"].get("images") or []
            if isinstance(imgs, list):
                for item in imgs:
                    if not isinstance(item, dict):
                        continue
                    for ck in ("imageURL", "displayImage"):
                        c = item.get(ck)
                        if isinstance(c, dict):
                            ulist = c.get("urlList") or []
                            if isinstance(ulist, list) and ulist:
                                for cand in reversed(ulist):
                                    if isinstance(cand, str) and cand.startswith("http"):
                                        if is_safe_media_url(cand) and cand not in out_list:
                                            out_list.append(cand)
                                            break

        for v in obj.values():
            _bpss_collect_carousel_from_obj(v, out_list, title_ref)
    elif isinstance(obj, list):
        for item in obj:
            _bpss_collect_carousel_from_obj(item, out_list, title_ref)

def _bpss_extract_carousel_solucion(url):
    resolved = _bpss_resolve_tiktok_url(url)
    photos = []
    title_ref = [""]
    last_reason = ""

    _url_low = (url or "").lower()
    _resolved_low = (resolved or "").lower()
    _looks_like_video = ("/video/" in _url_low) or ("/video/" in _resolved_low)
    _looks_like_photo = ("/photo/" in _url_low) or ("/photo/" in _resolved_low)
    if _looks_like_video and not _looks_like_photo:
        return safe_slug(title_ref[0], "bpss_tiktok_fotos"), [], "url de video, se omite deteccion de fotos"

    def add_img(candidate):
        if not isinstance(candidate, str):
            return
        c = candidate.replace("\\u002F", "/").replace("\\/", "/").replace("&amp;", "&").strip()
        if not c.startswith("http"):
            return
        low = c.lower()
        if any(bad in low for bad in ("avatar", "1652", "musically_maliva_obj/1652", ".mp4", ".mp3", ".m3u8", ".js", ".css")):
            return
        if is_safe_media_url(c) and c not in photos:
            photos.append(c)

    for target_u in (resolved,):
        if photos:
            break
        for hdrs in (UA_HEADERS, _BPSS_MOBILE_UA):
            if photos:
                break
            try:
                resp = requests.get(target_u, headers=hdrs, timeout=4, allow_redirects=True)
                if not resp.ok:
                    last_reason = f"TikTok respondio HTTP {resp.status_code}"
                    continue
                html_txt = resp.text or ""
                if not title_ref[0]:
                    m_t = re.search(r"<title[^>]*>(.*?)</title>", html_txt, flags=re.I | re.S)
                    if m_t:
                        tc = " ".join(m_t.group(1).split()).strip()
                        if tc and "tiktok" not in tc.lower():
                            title_ref[0] = tc

                for script_pat in (
                    r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
                    r'<script id="SIGI_STATE"[^>]*>(.*?)</script>',
                ):
                    m_s = re.search(script_pat, html_txt, flags=re.S)
                    if m_s:
                        try:
                            parsed = json.loads(m_s.group(1).strip())
                            _bpss_collect_carousel_from_obj(parsed, photos, title_ref)
                        except Exception:
                            pass
                    if photos:
                        break

                if not photos:
                    raw_matches = re.findall(r'https?:\\?/\\?/[^"\'<>\\s]+', html_txt)
                    for ru in raw_matches:
                        clean_u = ru.replace("\\/", "/").replace("\\u002F", "/").replace("&amp;", "&").strip('"\'')
                        low_u = clean_u.lower()
                        if any(ext in low_u for ext in (".jpeg", ".jpg", ".webp", ".png")):
                            if any(tag in low_u for tag in ("tos-useast", "tos-maliva", "p16-sign", "p19-sign", "p77-sign", "tiktokcdn")):
                                add_img(clean_u)
            except Exception as exc:
                last_reason = str(exc)

    if not photos:
        for target_u in (resolved,):
            if photos:
                break
            try:
                proc = subprocess.run(
                    ["gallery-dl", "--dump-json", "--no-download", target_u],
                    capture_output=True,
                    text=True,
                    timeout=6,
                )
                if proc.returncode == 0 and proc.stdout:
                    for line in proc.stdout.splitlines():
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                        except Exception:
                            continue
                        if isinstance(obj, list) and len(obj) >= 2:
                            kind = obj[0]
                            payload = obj[1]
                            extra = obj[2] if len(obj) >= 3 else None
                            if kind == 2:
                                if isinstance(payload, str):
                                    add_img(payload)
                                if isinstance(extra, str):
                                    add_img(extra)
                                if isinstance(extra, dict):
                                    for k in ("url", "display_url", "image_url", "src"):
                                        add_img(extra.get(k))
                            elif isinstance(payload, dict) and not title_ref[0]:
                                for k in ("description", "title", "post_id"):
                                    if payload.get(k):
                                        title_ref[0] = str(payload.get(k))
                                        break
                elif proc.stderr and not last_reason:
                    last_reason = proc.stderr.strip().splitlines()[-1][:140]
            except Exception as exc:
                if not last_reason:
                    last_reason = str(exc)

    if not photos:
        try:
            import yt_dlp
            ydl_opts = _bpss_build_ydl_opts({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, "socket_timeout": 6})
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(resolved, download=False) or {}
            if not title_ref[0] and info.get("title"):
                title_ref[0] = str(info.get("title"))
            for entry in (info.get("entries") or []):
                if isinstance(entry, dict):
                    add_img(entry.get("url"))
                    add_img(entry.get("thumbnail"))
            for fmt in (info.get("formats") or []):
                if isinstance(fmt, dict):
                    ext = str(fmt.get("ext") or "").lower()
                    if ext in ("jpg", "jpeg", "png", "webp"):
                        add_img(fmt.get("url"))
        except Exception as exc:
            if not last_reason:
                last_reason = str(exc)

    final_title = safe_slug(title_ref[0], "bpss_tiktok_fotos")
    return final_title, photos, last_reason
# === BPSS_CAROUSEL_SOLUCION_END ===

# === BPSS_YDL_OPTS_HELPER_START ===
_BPSS_YDL_HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Referer": "https://www.tiktok.com/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

def _bpss_build_ydl_opts(base_opts=None):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 15,
        "retries": 3,
        "http_headers": dict(_BPSS_YDL_HEADERS),
    }
    if isinstance(base_opts, dict):
        opts.update(base_opts)
        if "http_headers" not in base_opts:
            opts["http_headers"] = dict(_BPSS_YDL_HEADERS)
    return opts
# === BPSS_YDL_OPTS_HELPER_END ===

@app.route("/")
def index():
    from flask import g as _gg
    import secrets as _sec
    _gg.csp_nonce = _sec.token_urlsafe(16)
    return render_template("index.html", csp_nonce=_gg.csp_nonce, gsv=os.environ.get("GOOGLE_SITE_VERIFICATION", ""))


@app.route("/health")
def health():
    return jsonify({"ok": True, "service": "bpss-tiktoks"})


@app.route("/api/inspect", methods=["POST"])
def api_inspect():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not is_valid_tiktok_url(url):
        return jsonify({"ok": False, "error": "Ingresa un enlace valido de TikTok."}), 400

    title, photos, _err_reason = _bpss_extract_carousel_cached(url)

    if photos:
        return jsonify({
            "ok": True,
            "kind": "carousel" if len(photos) > 1 else "photo",
            "title": title,
            "count": len(photos),
            "photos": photos,
        })

    return jsonify({"ok": False, "error": "No se detectaron fotos ni carrusel en este enlace."}), 404


_BPSS_CAROUSEL_CACHE = {}

def _bpss_extract_carousel_cached(url):
    import time
    now = time.time()
    cached = _BPSS_CAROUSEL_CACHE.get(url)
    if cached and (now - cached[0]) < 90:
        return cached[1]
    result = _bpss_extract_carousel_solucion(url)
    for _k in [k for k, v in _BPSS_CAROUSEL_CACHE.items() if (now - v[0]) >= 90]:
        _BPSS_CAROUSEL_CACHE.pop(_k, None)
    if len(_BPSS_CAROUSEL_CACHE) > 40:
        _BPSS_CAROUSEL_CACHE.clear()
    _BPSS_CAROUSEL_CACHE[url] = (now, result)
    return result


# === BPSS_SINGLE_PHOTO_MP4_START ===
def _bpss_extract_photo_audio_url(raw_url, resolved_url):
    import json
    import re

    hdrs = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
        "Referer": "https://www.tiktok.com/",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    }

    candidates = []
    seen = set()

    def add_cand(val):
        if not isinstance(val, str):
            return
        c = val.replace("\\u002F", "/").replace("\\/", "/").replace("&amp;", "&").strip()
        if not c.startswith("http") or c in seen:
            return
        low = c.lower()
        if any(bad in low for bad in (".js", ".css", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".woff", ".ttf")):
            return
        safe_fn = globals().get("is_safe_media_url")
        if callable(safe_fn) and not safe_fn(c):
            return
        if any(tok in low for tok in (".mp3", ".m4a", ".aac", ".ogg", "music", "audio", "play")):
            seen.add(c)
            candidates.append(c)

    def scan_node(node):
        if len(candidates) >= 6:
            return
        if isinstance(node, dict):
            for k, v in node.items():
                kl = str(k).lower()
                if kl in ("playurl", "play_url", "music", "originalsoundinfo"):
                    if isinstance(v, str):
                        add_cand(v)
                    elif isinstance(v, list):
                        for item in v[:4]:
                            if isinstance(item, str):
                                add_cand(item)
                            else:
                                scan_node(item)
                    elif isinstance(v, dict):
                        for sub_k, sub_v in v.items():
                            if str(sub_k).lower() in ("playurl", "play_url", "url", "uri", "mp3", "m4a") and isinstance(sub_v, str):
                                add_cand(sub_v)
                            scan_node(sub_v)
                else:
                    scan_node(v)
        elif isinstance(node, list):
            for item in node[:10]:
                scan_node(item)

    target = resolved_url or raw_url
    if not target:
        return candidates

    try:
        resp = requests.get(target, headers=hdrs, timeout=8, allow_redirects=True)
        if resp.ok:
            html = resp.text or ""
            for pat in (
                r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
                r'<script id="SIGI_STATE"[^>]*>(.*?)</script>',
            ):
                m = re.search(pat, html, flags=re.S)
                if m:
                    try:
                        scan_node(json.loads(m.group(1).strip()))
                    except Exception:
                        pass
            for raw_u in re.findall(r'https?(?::|%3A)(?:/|\\/|%2F){2}[^\s"\'<>\\]+', html, flags=re.I)[:80]:
                add_cand(raw_u)
                if len(candidates) >= 8:
                    break
    except Exception:
        pass

    return candidates


def _bpss_build_single_photo_mp4(raw_url, photo_url, base_title):
    try:
        import shutil
        import yt_dlp

        ffmpeg_bin = _bpss_get_ffmpeg_path()
        if not ffmpeg_bin:
            return "", "", "ffmpeg no disponible en el servidor"

        work_root = globals().get("TMP_WORK_DIR") or os.path.join(os.getcwd(), "tmp_work")
        resolved_u = _bpss_resolve_tiktok_url(raw_url) if "_bpss_resolve_tiktok_url" in globals() else raw_url
        job_id = uuid.uuid4().hex[:10]
        job_dir = os.path.join(work_root, job_id)
        os.makedirs(job_dir, exist_ok=True)

        base_hdrs = {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            "Referer": "https://www.tiktok.com/",
        }

        img_path = os.path.join(job_dir, "cover_photo.jpg")
        r_img = requests.get(photo_url, headers=base_hdrs, timeout=10)
        r_img.raise_for_status()
        if not r_img.content or len(r_img.content) < 200:
            return "", "", "No se pudo descargar la imagen"
        with open(img_path, "wb") as f_img:
            f_img.write(r_img.content)

        audio_path = ""
        info = {}

        audio_urls = _bpss_extract_photo_audio_url(raw_url, resolved_u)
        for idx_a, a_url in enumerate(audio_urls[:5]):
            try:
                r_aud = requests.get(a_url, headers=base_hdrs, timeout=12)
                if not r_aud.ok or not r_aud.content or len(r_aud.content) < 1024:
                    continue
                ctype = (r_aud.headers.get("Content-Type") or "").lower()
                if "text/html" in ctype or "application/json" in ctype:
                    continue
                ext = ".m4a" if "m4a" in a_url.lower() or "mp4" in ctype else ".mp3"
                cand_path = os.path.join(job_dir, f"direct_audio_{idx_a}{ext}")
                with open(cand_path, "wb") as f_aud:
                    f_aud.write(r_aud.content)
                audio_path = cand_path
                break
            except Exception:
                pass

        if not audio_path and (resolved_u or raw_url):
            try:
                audio_tmpl = os.path.join(job_dir, "raw_audio.%(ext)s")
                ydl_opts = _bpss_build_ydl_opts({
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "socket_timeout": 10,
                    "format": "bestaudio/best",
                    "outtmpl": audio_tmpl,
                })
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(resolved_u or raw_url, download=True) or {}
                audio_files = [
                    os.path.join(job_dir, fn)
                    for fn in os.listdir(job_dir)
                    if os.path.isfile(os.path.join(job_dir, fn)) and fn.startswith("raw_audio.")
                ]
                if audio_files:
                    audio_path = max(audio_files, key=lambda p: os.path.getsize(p))
            except Exception:
                pass

        if not audio_path or not os.path.isfile(audio_path) or os.path.getsize(audio_path) <= 0:
            return "", "", "No se encontro audio en esta publicacion de foto"

        out_mp4 = os.path.join(job_dir, "photo_with_audio.mp4")
        cmd = [
            ffmpeg_bin, "-y",
            "-loop", "1",
            "-framerate", "30",
            "-i", img_path,
            "-i", audio_path,
            "-vf", "scale=iw:ih:flags=lanczos",
            "-c:v", "libx264",
            "-preset", "medium", "-crf", "16", "-maxrate", "12M", "-bufsize", "24M",
            "-threads", "1",
            "-c:a", "aac",
            "-shortest",
            "-pix_fmt", "yuv420p",
            out_mp4,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not os.path.isfile(out_mp4) or os.path.getsize(out_mp4) <= 0:
            err_tail = (proc.stderr or proc.stdout or "error ffmpeg").strip().splitlines()[-1] if (proc.stderr or proc.stdout) else "error ffmpeg"
            log.warning("ffmpeg fallo en _bpss_build_single_photo_mp4: %s", err_tail)
            return "", "", "No se pudo generar el video a partir de la foto"

        clean_name = safe_slug((info.get("title") or base_title or "bpss_tiktok_foto_audio"), "bpss_tiktok_foto_audio") + ".mp4"
        return f"/api/file/{job_id}/{clean_name}", clean_name, ""
    except Exception as exc:
        log.exception("Error en _bpss_build_single_photo_mp4")
        return "", "", "No se pudo generar el video a partir de la foto"
# === BPSS_SINGLE_PHOTO_MP4_END ===


@app.route("/api/download", methods=["POST"])
def api_download():
    _bpss_cleanup_tmp()
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    fmt = (data.get("format") or "video").strip().lower()

    if not is_valid_tiktok_url(url):
        return jsonify({"ok": False, "error": "Pega un enlace valido de TikTok."}), 400

    if fmt in ("photo", "photos", "carousel", "images"):
        title, photos, _err_reason = _bpss_extract_carousel_cached(url)
        if not photos:
            return jsonify({"ok": False, "error": "No se detectaron fotos ni carrusel en este enlace."}), 404
        clean_title = safe_slug(title, "bpss_tiktok_fotos")
        if len(photos) == 1:
            return jsonify({
                "ok": True,
                "kind": "photo",
                "title": clean_title,
                "count": 1,
                "photos": photos,
                "thumbnail": photos[0],
            })
        return jsonify({
            "ok": True,
            "kind": "carousel",
            "title": clean_title,
            "count": len(photos),
            "photos": photos,
            "thumbnail": photos[0],
        })
    job_id = uuid.uuid4().hex[:10]
    job_dir = os.path.join(TMP_WORK_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)
    out_tmpl = os.path.join(job_dir, "media.%(ext)s")

    try:
        import yt_dlp
        if fmt == "audio":
            _ff_path = _bpss_get_ffmpeg_path()
            has_ffmpeg = bool(_ff_path)
            ydl_opts = _bpss_build_ydl_opts({
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "socket_timeout": 15,
                "retries": 2,
                "format": "bestaudio/best",
                "outtmpl": out_tmpl,
            })
            if has_ffmpeg:
                ydl_opts["ffmpeg_location"] = _ff_path
                ydl_opts["postprocessors"] = [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "320",
                }]
        else:
            ydl_opts = _bpss_build_ydl_opts({
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "socket_timeout": 15,
                "retries": 2,
                "format": "bestvideo+bestaudio/best",
                "format_sort": ["res", "fps", "vcodec:h264", "br"],  # COMPAT_REVISION_V1: mejor calidad disponible
                "merge_output_format": "mp4",
                "outtmpl": out_tmpl,
            })

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
        except Exception:
            if fmt == "audio":
                fallback_opts = {
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "format": "bestaudio/best",
                    "outtmpl": out_tmpl,
                }
            else:
                fallback_opts = {
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "format": "best[ext=mp4]/best",
                    "outtmpl": out_tmpl,
                }
            with yt_dlp.YoutubeDL(fallback_opts) as ydl:
                info = ydl.extract_info(url, download=True)
        _info = info if isinstance(info, dict) else {}
        thumb_url = (_info.get("thumbnail") or "").strip()
        if not thumb_url and isinstance(_info.get("thumbnails"), list):
            for _t in reversed(_info["thumbnails"]):
                if isinstance(_t, dict) and (_t.get("url") or "").strip():
                    thumb_url = _t["url"].strip()
                    break
        title = safe_slug(_info.get("title") or "", "bpss_tiktok_" + ("audio" if fmt == "audio" else "video"))

        files_created = [
            os.path.join(job_dir, fn)
            for fn in os.listdir(job_dir)
            if os.path.isfile(os.path.join(job_dir, fn))
        ]
        if not files_created:
            shutil.rmtree(job_dir, ignore_errors=True)
            return jsonify({"ok": False, "error": "No se genero el archivo descargado."}), 404

        chosen_file = max(files_created, key=lambda p: os.path.getsize(p))
        ext = os.path.splitext(chosen_file)[1].lstrip(".").lower() or ("mp3" if fmt == "audio" else "mp4")
        download_name = f"{title}.{ext}"

        return jsonify({
            "ok": True,
            "kind": "audio" if fmt == "audio" else "video",
            "title": title,
            "ext": ext,
            "filename": download_name,
            "file_url": f"/api/file/{job_id}/{download_name}",
            "thumbnail": thumb_url,
        })
    except ModuleNotFoundError:
        shutil.rmtree(job_dir, ignore_errors=True)
        log.exception("Falta una dependencia en el servidor (ModuleNotFoundError)")
        return jsonify({"ok": False, "error": "Error de configuracion del servidor."}), 500
    except Exception:
        shutil.rmtree(job_dir, ignore_errors=True)
        log.exception("Error al descargar %s (formato=%s)", url, fmt)
        return jsonify({"ok": False, "error": "No se pudo descargar este contenido. Verifica el enlace e intenta de nuevo."}), 400


@app.route("/api/motion", methods=["POST"])
def api_motion():
    """Link de TikTok -> Motion Photo (JPG con video dentro) + MP4 corto de respaldo."""
    import tempfile
    from motion_photo import build_motion_photo, make_short_mp4, extract_cover_jpg

    _bpss_cleanup_tmp()
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not is_valid_tiktok_url(url):
        return jsonify({"ok": False, "error": "Pega un enlace valido de TikTok."}), 400

    ffmpeg_bin = _bpss_get_ffmpeg_path()
    if not ffmpeg_bin:
        return jsonify({"ok": False, "error": "ffmpeg no disponible en el servidor."}), 500

    work_dir = tempfile.mkdtemp(prefix="bpss_motion_")
    try:
        import yt_dlp
        out_tmpl = os.path.join(work_dir, "src.%(ext)s")
        # Intento 1: opciones simples de yt-dlp (las mismas del respaldo de /api/download).
        # Intento 2: opciones de la app (con sus cabeceras propias).
        intentos = [
            {
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "format": "best[ext=mp4]/best",
                "outtmpl": out_tmpl,
            },
            _bpss_build_ydl_opts({
                "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "merge_output_format": "mp4",
                "outtmpl": out_tmpl,
            }),
        ]
        info = None
        ultimo_error = None
        for opts in intentos:
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                ultimo_error = None
                break
            except Exception as exc_dl:
                ultimo_error = exc_dl
                for fn in os.listdir(work_dir):
                    if fn.startswith("src."):
                        try:
                            os.remove(os.path.join(work_dir, fn))
                        except OSError:
                            pass
        if ultimo_error is not None:
            raise ultimo_error
        info = info if isinstance(info, dict) else {}
        title = safe_slug(info.get("title") or "", "bpss_tiktok_motion")

        sources = [
            os.path.join(work_dir, fn)
            for fn in os.listdir(work_dir)
            if fn.startswith("src.") and os.path.isfile(os.path.join(work_dir, fn))
        ]
        if not sources:
            return jsonify({"ok": False, "error": "No se pudo descargar el video de este enlace."}), 404
        src = max(sources, key=os.path.getsize)

        short_mp4 = os.path.join(work_dir, "short.mp4")
        cover_jpg = os.path.join(work_dir, "cover.jpg")
        make_short_mp4(ffmpeg_bin, src, short_mp4, seconds=3)
        extract_cover_jpg(ffmpeg_bin, short_mp4, cover_jpg)

        with open(cover_jpg, "rb") as f_jpg:
            jpg_bytes = f_jpg.read()
        with open(short_mp4, "rb") as f_mp4:
            mp4_bytes = f_mp4.read()
        motion_bytes = build_motion_photo(jpg_bytes, mp4_bytes)

        motion_job = uuid.uuid4().hex[:10]
        mp4_job = uuid.uuid4().hex[:10]
        motion_name = title + "_motion.jpg"
        mp4_name = title + "_tiktok.mp4"
        for job, fname, payload in ((motion_job, motion_name, motion_bytes), (mp4_job, mp4_name, mp4_bytes)):
            job_dir = os.path.join(TMP_WORK_DIR, job)
            os.makedirs(job_dir, exist_ok=True)
            with open(os.path.join(job_dir, fname), "wb") as f_out:
                f_out.write(payload)

        return jsonify({
            "ok": True,
            "kind": "motion",
            "title": title,
            "motion_name": motion_name,
            "motion_url": f"/api/file/{motion_job}/{motion_name}",
            "mp4_name": mp4_name,
            "mp4_url": f"/api/file/{mp4_job}/{mp4_name}",
        })
    except ModuleNotFoundError:
        log.exception("Falta una dependencia o motion_photo.py en el servidor")
        return jsonify({"ok": False, "error": "Error de configuracion del servidor."}), 500
    except (ValueError, RuntimeError):
        log.exception("No se pudo armar la foto animada de %s", url)
        return jsonify({"ok": False, "error": "No se pudo armar la foto animada con este video."}), 500
    except Exception as exc_motion:
        log.exception("Error en /api/motion (%s)", url)
        if "Video not available" in str(exc_motion):
            msg = "TikTok no dejo descargar este enlace desde el servidor (puede ser una publicacion de fotos o estar restringida)."
        else:
            msg = "No se pudo procesar este enlace. Verifica el enlace e intenta de nuevo."
        return jsonify({"ok": False, "error": msg}), 400
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _motion_file_core(raw_path, audio_path, filename, start, seconds, loop_mode, cover_raw, work_dir, progress=None):
    """Hace todo el trabajo de la foto animada desde un archivo. Devuelve (dict, codigo_http).
    'progress(pct, etapa)' es opcional: informa el avance real a la barra de la pagina."""
    from motion_photo import (
        make_short_mp4, extract_cover_jpg, extract_embedded_mp4,
        make_loop_mp4, media_duration, write_motion_photo,
        probe_video, exact_frame_pair, extract_cover_exact,
    )

    MAX_LOOP = 120.0  # segundos maximos del bucle

    def prog(p, stage=None):
        if progress:
            try:
                progress(p, stage)
            except Exception:
                pass

    ffmpeg_bin = _bpss_get_ffmpeg_path()
    if not ffmpeg_bin:
        return {"ok": False, "error": "ffmpeg no disponible en el servidor."}, 500
    try:
        start = min(86400.0, max(0.0, float(start)))
        seconds = min(3.0, max(1.0, float(seconds)))
        loop_mode = (loop_mode or "clip").strip().lower()
        total = None
        if loop_mode not in ("clip", "audio"):
            total = min(MAX_LOOP, max(seconds, float(loop_mode)))
    except ValueError:
        return {"ok": False, "error": "Valores de inicio, duracion o bucle no validos."}, 400

    try:
        if os.path.getsize(raw_path) > 200 * 1024 * 1024:
            return {"ok": False, "error": "El archivo pesa mas de 200 MB."}, 413
        if audio_path and os.path.getsize(audio_path) > 50 * 1024 * 1024:
            return {"ok": False, "error": "El audio pesa mas de 50 MB."}, 413

        prog(2, "Revisando el archivo")
        if loop_mode == "audio":
            if not audio_path:
                return {"ok": False, "error": "Elige el archivo de audio para usar 'hasta que termine el audio'."}, 400
            audio_len = media_duration(ffmpeg_bin, audio_path)
            if not audio_len:
                return {"ok": False, "error": "No pude leer la duracion de ese audio. Prueba con otro archivo."}, 400
            total = min(MAX_LOOP, max(seconds, audio_len))
        elif loop_mode == "clip":
            total = seconds

        with open(raw_path, "rb") as f_raw:
            head = f_raw.read(2)
        src = raw_path
        if head == b"\xff\xd8":
            prog(3, "Sacando el video de la foto en movimiento")
            with open(raw_path, "rb") as f_raw:
                embedded = extract_embedded_mp4(f_raw.read())
            if not embedded:
                return {"ok": False, "error": "Esta foto no trae video dentro. Elige un video o una foto en movimiento."}, 400
            src = os.path.join(work_dir, "embedded.mp4")
            with open(src, "wb") as f_emb:
                f_emb.write(embedded)
            start = 0.0

        title = safe_slug(os.path.splitext(filename or "")[0], "bpss_foto_animada")
        short_mp4 = os.path.join(work_dir, "short.mp4")
        cover_jpg = os.path.join(work_dir, "cover.jpg")
        # PORTADA_EXACTA_V1: fotogramas exactos (mismo criterio que la vista previa del navegador)
        _p0 = _pc = _vinfo = None
        try:
            _cov_req = max(0.0, min(float(seconds) - 0.1, float(cover_raw or 0)))
        except Exception:
            _cov_req = 0.0
        try:
            prog(4, "Buscando el fotograma exacto")
            _vinfo = probe_video(ffmpeg_bin, src)
            _p0, _pc = exact_frame_pair(ffmpeg_bin, src, start, start + _cov_req, _vinfo)
        except Exception:
            log.exception("No se pudo fijar el fotograma exacto; se usa el metodo normal")
            _p0 = _pc = None
        prog(5, "Recortando el tramo en alta calidad")
        make_short_mp4(ffmpeg_bin, src, short_mp4, seconds=seconds, start=start,
                       first_pts=_p0, media_start=float((_vinfo or {}).get("start") or 0.0), vinfo=_vinfo,
                       on_progress=lambda f: prog(5 + 62 * f, "Recortando el tramo en alta calidad"))
        if not os.path.isfile(short_mp4) or os.path.getsize(short_mp4) < 1024:
            return {"ok": False, "error": "El inicio elegido queda fuera del video. Mueve el control hacia la izquierda."}, 400
        _bpss_clip_real = media_duration(ffmpeg_bin, short_mp4)
        if _bpss_clip_real and 0.3 < _bpss_clip_real < seconds:
            seconds = round(_bpss_clip_real, 2)
            if loop_mode == "clip":
                total = seconds

        final_mp4 = short_mp4
        if total > seconds + 0.05 or audio_path:
            final_mp4 = os.path.join(work_dir, "final.mp4")
            prog(68, "Armando el audio y la repeticion")
            try:
                make_loop_mp4(ffmpeg_bin, short_mp4, final_mp4, total, audio_path=audio_path,
                              on_progress=lambda f: prog(68 + 22 * f, "Armando el audio y la repeticion"))
                if not os.path.isfile(final_mp4) or os.path.getsize(final_mp4) < 1024:
                    raise RuntimeError("bucle vacio")
            except Exception:
                log.exception("Fallo el bucle; se entrega el clip sin bucle")
                final_mp4 = short_mp4
                total = seconds

        try:
            _cover_at = max(0.0, min(float(seconds) - 0.1, float(cover_raw or 0)))
        except Exception:
            _cover_at = 0.0
        _cover_us = int(_cover_at * 1000000)
        _cover_exacta = False
        prog(92, "Sacando la portada exacta")
        if _pc is not None and _p0 is not None:
            try:
                extract_cover_exact(ffmpeg_bin, src, cover_jpg, _pc, _vinfo)
                if os.path.isfile(cover_jpg) and os.path.getsize(cover_jpg) >= 500:
                    _cover_exacta = True
                    _cover_us = max(0, int(round((_pc - _p0) * 1000000)))
            except Exception:
                log.exception("Fallo la portada exacta; se usa el metodo normal")
        if not _cover_exacta:
            try:
                extract_cover_jpg(ffmpeg_bin, src, cover_jpg, at=start + _cover_at)
                if not os.path.isfile(cover_jpg) or os.path.getsize(cover_jpg) < 500:
                    raise RuntimeError("portada vacia")
            except Exception:
                extract_cover_jpg(ffmpeg_bin, short_mp4, cover_jpg, at=_cover_at)
        with open(cover_jpg, "rb") as f_jpg:
            jpg_bytes = f_jpg.read()

        prog(96, "Armando la foto animada")
        motion_job = uuid.uuid4().hex[:10]
        mp4_job = uuid.uuid4().hex[:10]
        motion_name = title + "_motion.jpg"
        mp4_name = title + "_tiktok.mp4"
        motion_dir = os.path.join(TMP_WORK_DIR, motion_job)
        mp4_dir = os.path.join(TMP_WORK_DIR, mp4_job)
        os.makedirs(motion_dir, exist_ok=True)
        os.makedirs(mp4_dir, exist_ok=True)
        write_motion_photo(jpg_bytes, final_mp4, os.path.join(motion_dir, motion_name), cover_us=_cover_us)
        shutil.copy2(final_mp4, os.path.join(mp4_dir, mp4_name))

        return {
            "ok": True,
            "kind": "motion",
            "title": title,
            "seconds_total": round(total, 1),
            "cover_s": round(_cover_us / 1000000.0, 3),
            "cover_exact": bool(_cover_exacta),
            "motion_name": motion_name,
            "motion_url": f"/api/file/{motion_job}/{motion_name}",
            "mp4_name": mp4_name,
            "mp4_url": f"/api/file/{mp4_job}/{mp4_name}",
        }, 200
    except ModuleNotFoundError:
        log.exception("Falta una dependencia o motion_photo.py en el servidor")
        return {"ok": False, "error": "Error de configuracion del servidor."}, 500
    except (ValueError, RuntimeError):
        log.exception("No se pudo armar la foto animada desde el archivo subido")
        return {"ok": False, "error": "No se pudo armar la foto animada con este archivo."}, 500
    except Exception:
        log.exception("Error en la foto animada desde archivo")
        return {"ok": False, "error": "No se pudo procesar este archivo. Intenta con otro."}, 400


@app.route("/api/motion-file", methods=["POST"])
def api_motion_file():
    """Version de una sola peticion (la pagina nueva usa /api/job/motion-file con barra de progreso real)."""
    import tempfile

    _bpss_cleanup_tmp()
    up = request.files.get("file")
    if not up or not up.filename:
        return jsonify({"ok": False, "error": "Elige un video o una foto en movimiento."}), 400
    work_dir = tempfile.mkdtemp(prefix="bpss_motion_")
    try:
        raw_path = os.path.join(work_dir, "upload.bin")
        up.save(raw_path)
        audio_path = None
        audio_up = request.files.get("audio")
        if audio_up and audio_up.filename:
            audio_path = os.path.join(work_dir, "audio.bin")
            audio_up.save(audio_path)
        data, http = _motion_file_core(raw_path, audio_path, up.filename, request.form.get("start", "0"),
                                       request.form.get("seconds", "3"), request.form.get("loop") or "clip",
                                       request.form.get("cover", "0"), work_dir)
        return jsonify(data), http
    except Exception:
        log.exception("Error en /api/motion-file")
        return jsonify({"ok": False, "error": "No se pudo procesar este archivo. Intenta con otro."}), 400
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


@app.route("/api/motion-source", methods=["POST"])
def api_motion_source():
    """Link de TikTok -> video completo (maxima calidad) para elegir el tramo en pantalla."""
    import tempfile

    _bpss_cleanup_tmp()
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not is_valid_tiktok_url(url):
        return jsonify({"ok": False, "error": "Pega un enlace valido de TikTok."}), 400

    work_dir = tempfile.mkdtemp(prefix="bpss_msrc_")
    try:
        import yt_dlp
        out_tmpl = os.path.join(work_dir, "src.%(ext)s")
        intentos = [
            {"quiet": True, "no_warnings": True, "noplaylist": True,
             "format": "bestvideo+bestaudio/best",
             "format_sort": ["res", "fps", "br"],  # CALIDAD_FUENTE_V1: la mayor resolucion y bitrate
             "merge_output_format": "mp4", "outtmpl": out_tmpl},
            {"quiet": True, "no_warnings": True, "noplaylist": True,
             "format": "best", "format_sort": ["res", "fps", "br"], "outtmpl": out_tmpl},
            _bpss_build_ydl_opts({"format": "best[ext=mp4]/best", "outtmpl": out_tmpl}),
        ]
        info = None
        ultimo_error = None
        for opts in intentos:
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                ultimo_error = None
                break
            except Exception as exc_dl:
                ultimo_error = exc_dl
                for fn in os.listdir(work_dir):
                    if fn.startswith("src."):
                        try:
                            os.remove(os.path.join(work_dir, fn))
                        except OSError:
                            pass
        if ultimo_error is not None:
            raise ultimo_error
        info = info if isinstance(info, dict) else {}
        title = safe_slug(info.get("title") or "", "bpss_tiktok")

        sources = [
            os.path.join(work_dir, fn) for fn in os.listdir(work_dir)
            if fn.startswith("src.") and os.path.isfile(os.path.join(work_dir, fn))
        ]
        if not sources:
            return jsonify({"ok": False, "error": "No se pudo descargar el video de este enlace."}), 404
        src = max(sources, key=os.path.getsize)

        job = uuid.uuid4().hex[:10]
        fname = title + "_fuente.mp4"
        job_dir = os.path.join(TMP_WORK_DIR, job)
        os.makedirs(job_dir, exist_ok=True)
        shutil.copyfile(src, os.path.join(job_dir, fname))
        return jsonify({
            "ok": True, "title": title, "video_name": fname,
            "video_url": f"/api/file/{job}/{fname}",
            "mb": round(os.path.getsize(src) / (1024 * 1024), 1),
        })
    except Exception as exc_src:
        log.exception("Error en /api/motion-source (%s)", url)
        if "Video not available" in str(exc_src):
            msg = "TikTok no dejo descargar este enlace desde el servidor (puede ser una publicacion de fotos o estar restringida)."
        else:
            msg = "No se pudo procesar este enlace. Verifica el enlace e intenta de nuevo."
        return jsonify({"ok": False, "error": msg}), 400
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


@app.route("/api/file/<job_id>/<filename>", methods=["GET"])
def api_file(job_id, filename):
    if not re.fullmatch(r"[a-f0-9]{10}", job_id):
        return jsonify({"ok": False, "error": "ID invalido"}), 400
    job_dir = os.path.join(TMP_WORK_DIR, job_id)
    if not os.path.isdir(job_dir):
        return jsonify({"ok": False, "error": "Archivo no disponible o expirado"}), 404

    candidates = [
        os.path.join(job_dir, fn)
        for fn in os.listdir(job_dir)
        if os.path.isfile(os.path.join(job_dir, fn))
    ]
    if not candidates:
        return jsonify({"ok": False, "error": "Archivo vacio"}), 404

    target_path = max(candidates, key=lambda p: os.path.getsize(p))
    clean_name = safe_slug(os.path.splitext(filename)[0], "bpss_tiktok") + os.path.splitext(target_path)[1]
    return send_file(target_path, as_attachment=True, download_name=clean_name)


@app.route("/api/photo-proxy", methods=["GET"])
def api_photo_proxy():
    img_url = (request.args.get("url") or "").strip()
    idx = (request.args.get("n") or "1").strip()
    if not is_safe_media_url(img_url):
        return jsonify({"ok": False, "error": "URL de imagen no permitida"}), 400
    try:
        r = _bpss_safe_get(img_url, UA_HEADERS, 8, check=is_safe_media_url)
        r.raise_for_status()
        ctype = r.headers.get("Content-Type") or "image/jpeg"
        ext = ".png" if "png" in ctype.lower() else (".webp" if "webp" in ctype.lower() else ".jpg")
        num_clean = re.sub(r"[^0-9]+", "", idx) or "1"
        fname = f"bpss_tiktok_foto_{num_clean}{ext}"
        return Response(
            r.content,
            content_type=ctype,
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )
    except Exception:
        log.exception("Error al proxy-descargar foto: %s", img_url)
        return jsonify({"ok": False, "error": "No se pudo descargar la foto."}), 502


@app.errorhandler(404)
def not_found(_err):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "Ruta no encontrada"}), 404
    try:
        return render_template("404.html"), 404
    except Exception:
        return Response("Pagina no encontrada", status=404, mimetype="text/plain; charset=utf-8")



@app.route("/logo.png")
def serve_root_logo():
    logo_file = os.path.join(BASE_DIR, "logo.png")
    if os.path.isfile(logo_file):
        return send_file(logo_file, mimetype="image/png")
    return jsonify({"ok": False, "error": "Logo no encontrado"}), 404



@app.route("/api/preview", methods=["POST"])
def api_preview():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not is_valid_tiktok_url(url):
        return jsonify({"ok": False, "error": "Ingresa un enlace valido de TikTok."}), 400
    try:
        import yt_dlp
        ydl_opts = _bpss_build_ydl_opts({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True})
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False) or {}
        title = safe_slug(info.get("title") or "", "bpss_tiktok")
        thumb = _bpss_pick_thumbnail(info)
        return jsonify({
            "ok": True,
            "title": title,
            "thumbnail": thumb,
        })
    except Exception:
        log.exception("Error al obtener vista previa: %s", url)
        return jsonify({"ok": False, "error": "No se pudo obtener vista previa de este enlace."}), 400


# === BPSS_PROXY_IMG_START ===
@app.route("/api/proxy-img", methods=["GET"])
def api_proxy_img():
    from urllib.parse import unquote, urlparse
    target = unquote((request.args.get("url") or "").strip())
    if not target or not target.startswith(("http://", "https://")):
        return jsonify({"ok": False, "error": "URL de imagen invalida"}), 400
    parsed = urlparse(target)
    host = (parsed.hostname or "").lower()
    allowed_suffixes = ("tiktokcdn.com", "tiktokcdn-us.com", "tiktokcdn-eu.com", "tiktokv.com", "muscdn.com", "byteimg.com", "ibyteimg.com")
    safe_check = globals().get("is_safe_media_url")
    host_ok = any(host == s or host.endswith("." + s) for s in allowed_suffixes) or (callable(safe_check) and safe_check(target))
    if not host_ok:
        return jsonify({"ok": False, "error": "Host de imagen no permitido"}), 403
    try:
        hdrs = dict(UA_HEADERS) if isinstance(globals().get("UA_HEADERS"), dict) else {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Referer": "https://www.tiktok.com/",
        }
        resp = _bpss_safe_get(target, hdrs, 10)
        resp.raise_for_status()
        ctype = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip().lower()
        if "webp" in ctype:
            ext = ".webp"
        elif "png" in ctype:
            ext = ".png"
        else:
            ext = ".jpg"
            if not ctype.startswith("image/"):
                ctype = "image/jpeg"
        fname = "bpss_tiktok_imagen" + ext
        return Response(
            resp.content,
            status=200,
            mimetype=ctype,
            headers={
                "Content-Disposition": f'attachment; filename="{fname}"',
                "Cache-Control": "public, max-age=300",
            },
        )
    except Exception:
        log.warning("Fallback en proxy-img para URL bloqueada o expirada: %s", target)
        # GIF transparente 1x1 para evitar 502 e imagen rota en la vista previa
        gif_1x1 = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        return Response(
            gif_1x1,
            status=200,
            mimetype="image/gif",
            headers={"Cache-Control": "no-store"},
        )
# === BPSS_PROXY_IMG_END ===


@app.route("/robots.txt", methods=["GET"])
def robots_txt():
    body = "User-agent: *\nAllow: /\n\nSitemap: https://bpss-tiktoks.onrender.com/sitemap.xml\n"
    return Response(body, mimetype="text/plain")


@app.route("/sitemap.xml", methods=["GET"])
def sitemap_xml():
    base = "https://bpss-tiktoks.onrender.com"
    paginas = (("/", "1.0"), ("/ayuda", "0.7"), ("/privacidad", "0.3"), ("/terminos", "0.3"))
    items = "".join(
        "  <url>\n    <loc>%s%s</loc>\n    <lastmod>2026-12-20</lastmod>\n    <priority>%s</priority>\n  </url>\n" % (base, r, p)
        for r, p in paginas
    )
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + items + '</urlset>\n'
    return Response(xml, mimetype="application/xml; charset=utf-8")



@app.route("/descargar-apk")
def descargar_apk():
    from flask import send_from_directory
    apk_dir = os.path.join(app.root_path, "static", "apk")
    return send_from_directory(
        apk_dir,
        "app-debug.apk",
        as_attachment=True,
        download_name="app-debug.apk",
        mimetype="application/vnd.android.package-archive",
    )
def enviar_animacion_sin_perdida(ruta_archivo, como_descarga=False):
    from flask import send_file, make_response
    import mimetypes
    ext = os.path.splitext(ruta_archivo)[1].lower()
    tipos = {
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".png": "image/png",
        ".apng": "image/apng",
        ".mp4": "video/mp4",
    }
    mime = tipos.get(ext) or mimetypes.guess_type(ruta_archivo)[0] or "application/octet-stream"
    resp = make_response(send_file(ruta_archivo, mimetype=mime, as_attachment=como_descarga, conditional=True))
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp

# --- progreso real (tareas en segundo plano) ---
try:
    from progress_jobs import register_jobs
    register_jobs(app, _motion_file_core)
except Exception:  # si falta progress_jobs.py la web sigue funcionando como antes
    log.exception("No se pudo activar el progreso real")

# === SEGURIDAD_V1 (inicio) ===
import secrets as _secrets
import threading as _threading
from urllib.parse import urljoin as _urljoin
from flask import g as _g
from werkzeug.middleware.proxy_fix import ProxyFix as _ProxyFix

# Render pone un proxy delante: tomar la IP real del visitante (1 salto de confianza)
app.wsgi_app = _ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["MAX_CONTENT_LENGTH"] = 260 * 1024 * 1024  # video 200 MB + audio 50 MB

_BPSS_RL = {}
_BPSS_RL_LOCK = _threading.Lock()


def _bpss_rate_rule(path, method):
    """(nombre, maximo, ventana_seg) o None. Los limites son por visitante (IP)."""
    if method == "POST" and (path.startswith("/api/job/") or path in (
            "/api/download", "/api/inspect", "/api/preview", "/api/motion", "/api/motion-file", "/api/motion-source")):
        return ("trabajos", 20, 60)
    if path.startswith("/api/job/"):
        return ("sondeo", 900, 60)
    if path in ("/api/photo-proxy", "/api/proxy-img"):
        return ("imagenes", 240, 60)
    if path.startswith("/api/file/") or path == "/descargar-apk":
        return ("archivos", 90, 60)
    return None


@app.before_request
def _bpss_before():
    _g.csp_nonce = None
    rule = _bpss_rate_rule(request.path, request.method)
    if not rule:
        return None
    name, limit, window = rule
    now = _time.time()
    key = (request.remote_addr or "?", name)
    with _BPSS_RL_LOCK:
        if len(_BPSS_RL) > 5000:
            for k in [k for k, dq in _BPSS_RL.items() if not dq or now - dq[-1] > 120]:
                _BPSS_RL.pop(k, None)
        dq = _BPSS_RL.setdefault(key, [])
        while dq and now - dq[0] > window:
            dq.pop(0)
        if len(dq) >= limit:
            retry = int(window - (now - dq[0])) + 1
            resp = jsonify({"ok": False, "error": "Demasiadas solicitudes seguidas. Espera %d s e intenta otra vez." % retry})
            resp.status_code = 429
            resp.headers["Retry-After"] = str(retry)
            return resp
        dq.append(now)
    return None


@app.after_request
def _bpss_headers(resp):
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()")
    h.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    h.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    nonce = getattr(_g, "csp_nonce", None)
    if nonce:
        h["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'nonce-%s'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; font-src 'self' data:; "
            "worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'" % nonce
        )
    else:
        h.setdefault("Content-Security-Policy", "frame-ancestors 'none'; base-uri 'self'; object-src 'none'")
    if request.path.startswith("/api/") and "Cache-Control" not in h:
        h["Cache-Control"] = "no-store"
    return resp


@app.errorhandler(413)
def _bpss_413(_e):
    return jsonify({"ok": False, "error": "El archivo es demasiado grande."}), 413


@app.errorhandler(405)
def _bpss_405(_e):
    return jsonify({"ok": False, "error": "Metodo no permitido."}), 405


@app.errorhandler(500)
def _bpss_500(_e):
    return jsonify({"ok": False, "error": "Error interno. Intenta de nuevo."}), 500


_BPSS_IMG_EXTRA = ("byteimg.com", "ibyteimg.com", "tiktokcdn.com", "tiktokcdn-us.com", "tiktokcdn-eu.com",
                   "tiktokv.com", "muscdn.com")


def _bpss_img_host_ok(u):
    try:
        p = urlparse(u)
        host = (p.hostname or "").lower().rstrip(".")
        if p.scheme not in ("http", "https") or not host or "@" in p.netloc:
            return False
        if any(host == s or host.endswith("." + s) for s in _BPSS_IMG_EXTRA):
            return True
        return bool(is_safe_media_url(u))
    except Exception:
        return False


def _bpss_safe_get(url, headers, timeout, max_bytes=30 * 1024 * 1024, check=None):
    """GET que revisa CADA redireccion (evita que un enlace permitido te mande a otro sitio)
    y corta si la respuesta es demasiado grande."""
    check = check or _bpss_img_host_ok
    cur = url
    for _ in range(4):
        if not check(cur):
            raise ValueError("host no permitido")
        r = requests.get(cur, headers=headers, timeout=timeout, allow_redirects=False, stream=True)
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location"):
            cur = _urljoin(cur, r.headers["Location"])
            r.close()
            continue
        r.raise_for_status()
        try:
            if int(r.headers.get("Content-Length") or 0) > max_bytes:
                raise ValueError("respuesta demasiado grande")
        except ValueError as exc:
            if "grande" in str(exc):
                r.close()
                raise
        buf = bytearray()
        for chunk in r.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > max_bytes:
                r.close()
                raise ValueError("respuesta demasiado grande")
        r._content = bytes(buf)
        r._content_consumed = True
        return r
    raise ValueError("demasiadas redirecciones")
# === SEGURIDAD_V1 (fin) ===

# === SEO_V1 (inicio) ===
from flask import render_template_string as _rts

_BPSS_PAGE = """<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ titulo }} - Bpss TikToks</title>
<meta name="description" content="{{ desc }}">
<meta name="robots" content="index, follow">
<link rel="canonical" href="https://bpss-tiktoks.onrender.com{{ ruta }}">
<style>
body{margin:0;background:#0b1020;color:#e5e7eb;font:16px/1.65 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:760px;margin:0 auto;padding:28px 18px 60px}
h1{font-size:28px;margin:.2em 0 .6em;color:#fff} h2{font-size:19px;margin:1.6em 0 .4em;color:#8db8ff}
a{color:#8db8ff} .top{display:inline-block;margin-bottom:18px;text-decoration:none;font-weight:700}
nav.f{margin-top:40px;padding-top:16px;border-top:1px solid #243049;font-size:14px;display:flex;gap:16px;flex-wrap:wrap}
</style></head><body><main>
<a class="top" href="/">&larr; Bpss TikToks</a>
<h1>{{ titulo }}</h1>
{{ cuerpo|safe }}
<nav class="f"><a href="/">Inicio</a><a href="/ayuda">Ayuda</a><a href="/privacidad">Privacidad</a><a href="/terminos">Terminos</a></nav>
</main></body></html>"""

_BPSS_PAGINAS = {
    "/ayuda": ("Ayuda y preguntas frecuentes",
               "Como descargar videos, audio MP3 y fotos de TikTok y crear fotos animadas con Bpss TikToks.",
               """<h2>Como descargar un video, un MP3 o fotos</h2>
<p>Abre TikTok, toca <b>Compartir</b> y copia el enlace. En Bpss TikToks pega el enlace en la pantalla <b>Descargar</b> y pulsa el boton. Veras una barra de progreso real y al terminar podras guardar el video, el audio MP3 o las fotos de una publicacion.</p>
<h2>Como crear una foto animada</h2>
<p>En la pantalla <b>Animada</b> pega un enlace de TikTok o elige un video de tu galeria. Mueve el recuadro para escoger el tramo de 2 a 3 segundos, elige la portada y pulsa crear. Obtienes una foto en movimiento (Motion Photo) y un MP4 listo para subir.</p>
<h2>Es gratis?</h2><p>Si. No necesitas cuenta ni registro.</p>
<h2>Mis archivos se guardan en el servidor?</h2><p>Solo de forma temporal mientras se procesan; se borran solos pocos minutos despues. El historial de &laquo;Mis descargas&raquo; se guarda unicamente en tu telefono.</p>
<h2>Por que falla un enlace?</h2><p>Revisa que el enlace sea publico y de TikTok. Algunas publicaciones privadas o restringidas no se pueden descargar. Si el servidor estaba dormido, espera unos segundos y vuelve a intentarlo.</p>
<h2>Uso responsable</h2><p>Descarga solo contenido tuyo o que tengas permiso de usar. Respeta los derechos de autor y las normas de TikTok. Bpss TikToks no esta afiliado a TikTok ni a ByteDance.</p>"""),
    "/privacidad": ("Politica de privacidad",
                    "Que datos usa Bpss TikToks: no pide cuenta, los archivos son temporales y el historial queda en tu telefono.",
                    """<p>Bpss TikToks es una herramienta gratuita. Esta pagina explica, en palabras simples, que ocurre con tus datos.</p>
<h2>Lo que NO hacemos</h2><p>No pedimos cuenta, correo ni contrasena. No vendemos datos. No usamos publicidad de terceros ni rastreadores de seguimiento.</p>
<h2>Lo que se procesa</h2><p>El enlace que pegas o el archivo que eliges se envian al servidor solo para generar tu descarga o tu foto animada. Los archivos temporales se eliminan automaticamente a los pocos minutos.</p>
<h2>Lo que queda en tu telefono</h2><p>El historial de &laquo;Mis descargas&raquo; se guarda en el almacenamiento de tu navegador o de la app, no en nuestro servidor. Puedes borrarlo con el boton de limpiar historial.</p>
<h2>Registros tecnicos</h2><p>El proveedor de alojamiento (Render) puede guardar registros tecnicos estandar, como la direccion IP y la hora, por seguridad. Nosotros usamos la direccion IP en memoria, de forma temporal, solo para limitar abusos.</p>
<h2>Servicios externos</h2><p>Los videos y fotos se obtienen desde los servidores publicos de TikTok. Su uso se rige por las politicas de TikTok.</p>
<h2>Cambios</h2><p>Si esta politica cambia, se actualizara en esta misma pagina.</p>"""),
    "/terminos": ("Terminos de uso",
                  "Condiciones de uso de Bpss TikToks: uso personal, respeto a los derechos de autor y sin garantias.",
                  """<h2>Uso permitido</h2><p>Puedes usar Bpss TikToks para guardar contenido propio o contenido que tengas permiso de usar. Eres responsable de respetar los derechos de autor, la privacidad de otras personas y las normas de TikTok.</p>
<h2>Uso no permitido</h2><p>No uses el servicio para vulnerar derechos de terceros, para automatizar descargas masivas ni para sobrecargar el servidor.</p>
<h2>Sin garantias</h2><p>El servicio se ofrece tal cual, sin garantias de disponibilidad. Puede dejar de funcionar si TikTok cambia sus sistemas.</p>
<h2>Sin afiliacion</h2><p>Bpss TikToks es independiente y no esta afiliado, patrocinado ni respaldado por TikTok ni ByteDance. TikTok es marca de sus propietarios.</p>
<h2>Retiro de contenido</h2><p>Los videos no se alojan en este sitio. Si crees que se usa contenido tuyo sin permiso, contacta al propietario del sitio.</p>"""),
}


def _bpss_make_page(ruta):
    titulo, desc, cuerpo = _BPSS_PAGINAS[ruta]

    def _view():
        resp = Response(_rts(_BPSS_PAGE, titulo=titulo, desc=desc, ruta=ruta, cuerpo=cuerpo), mimetype="text/html")
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp
    _view.__name__ = "bpss_pagina_" + ruta.strip("/")
    return _view


for _ruta in _BPSS_PAGINAS:
    app.add_url_rule(_ruta, view_func=_bpss_make_page(_ruta), methods=["GET"])
# === SEO_V1 (fin) ===

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)



try:
    from test_bucle_render import bp_prueba_bucle
    if 'app' in globals():
        app.register_blueprint(bp_prueba_bucle)
except Exception as _err_bucle:
    print(f'[AVISO] No se registro bp_prueba_bucle: {_err_bucle}')
