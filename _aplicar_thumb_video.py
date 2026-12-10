import ast
import subprocess

path = "app.py"
lines = ["=== FIX PORTADA VIDEO EN /api/download ==="]

src = open(path, encoding="utf-8", errors="replace").read()
ast.parse(src, filename=path)

old_block = '''        title = safe_slug((info or {}).get("title") or "", "bpss_tiktok_" + ("audio" if fmt == "audio" else "video"))'''

new_block = '''        _info = info if isinstance(info, dict) else {}
        thumb_url = (_info.get("thumbnail") or "").strip()
        if not thumb_url and isinstance(_info.get("thumbnails"), list):
            for _t in reversed(_info["thumbnails"]):
                if isinstance(_t, dict) and (_t.get("url") or "").strip():
                    thumb_url = _t["url"].strip()
                    break
        title = safe_slug(_info.get("title") or "", "bpss_tiktok_" + ("audio" if fmt == "audio" else "video"))'''

old_ret = '''        return jsonify({
            "ok": True,
            "kind": "audio" if fmt == "audio" else "video",
            "title": title,
            "ext": ext,
            "filename": download_name,
            "file_url": f"/api/file/{job_id}/{download_name}",
        })'''

new_ret = '''        return jsonify({
            "ok": True,
            "kind": "audio" if fmt == "audio" else "video",
            "title": title,
            "ext": ext,
            "filename": download_name,
            "file_url": f"/api/file/{job_id}/{download_name}",
            "thumbnail": thumb_url,
        })'''

if old_block in src and old_ret in src:
    src = src.replace(old_block, new_block, 1).replace(old_ret, new_ret, 1)
    ast.parse(src, filename=path)
    open(path, "w", encoding="utf-8", newline="\n").write(src)
    lines.append("app.py actualizado con thumbnail y AST: OK")
elif '"thumbnail": thumb_url' in src:
    ast.parse(src, filename=path)
    lines.append("app.py ya contenia thumbnail en video y AST: OK")
else:
    lines.append("ERROR: No se encontraron los bloques esperados en api_download")

for cmd in [
    ["git", "add", "-A"],
    ["git", "commit", "-m", "fix(video): incluir thumbnail de yt-dlp en respuesta de /api/download"],
    ["git", "push", "origin", "main"],
    ["git", "status", "-s"],
]:
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    lines.append(f"CMD: {' '.join(cmd)} -> rc={r.returncode}")
    if r.stdout.strip():
        lines.append(r.stdout.strip())
    if r.stderr.strip():
        lines.append(r.stderr.strip())

open("_resumen_thumb_video.txt", "w", encoding="utf-8").write("\n".join(lines))
print("\n".join(lines))
