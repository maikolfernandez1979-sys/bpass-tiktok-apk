import sys

path = "templates/index.html"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# --- 1) CSS: agregar estilos para la barra de seleccion y el checkbox ---
css_anchor = "    .download-all-btn:disabled { opacity: 0.65; cursor: not-allowed; }\n"
css_addition = """    .select-bar { display: flex; align-items: center; justify-content: space-between; margin: 2px 0 2px 0; }
    .select-all-btn { border: 0; background: none; color: var(--accent); font-size: 12.5px; font-weight: 700; cursor: pointer; padding: 4px 0; }
    .select-count { font-size: 11.5px; color: var(--muted); }
    .photo-grid-item .photo-check {
      position: absolute; top: 5px; left: 5px; width: 24px; height: 24px; border-radius: 7px;
      background: rgba(0,0,0,0.6); display: grid; place-items: center; cursor: pointer; margin: 0;
    }
    .photo-grid-item .photo-check input { width: 16px; height: 16px; accent-color: var(--accent); cursor: pointer; margin: 0; }
"""

if css_anchor not in content:
    print("NO_MATCH_CSS")
    sys.exit(1)
content = content.replace(css_anchor, css_anchor + css_addition, 1)

# --- 2) JS: reemplazar el bloque multiGalleryMode completo por version con seleccion ---
start_marker = "      if (multiGalleryMode) {"
end_marker = "\n      } else {"

start_idx = content.find(start_marker)
if start_idx == -1:
    print("NO_MATCH_JS_START")
    sys.exit(1)
end_idx = content.find(end_marker, start_idx)
if end_idx == -1:
    print("NO_MATCH_JS_END")
    sys.exit(1)

new_block = """      if (multiGalleryMode) {
        var selected = {};
        photos.forEach(function (_p, idx) { selected[idx] = true; });

        var selectBar = document.createElement("div");
        selectBar.className = "select-bar";
        var selectAllBtn = document.createElement("button");
        selectAllBtn.type = "button";
        selectAllBtn.className = "select-all-btn";
        selectAllBtn.textContent = "Deseleccionar todas";
        var selCountEl = document.createElement("span");
        selCountEl.className = "select-count";
        selectBar.appendChild(selectAllBtn);
        selectBar.appendChild(selCountEl);
        body.appendChild(selectBar);

        var grid = document.createElement("div");
        grid.className = "photo-grid";

        var allBtn = document.createElement("button");
        allBtn.type = "button";
        allBtn.className = "download-all-btn";

        function selectedCount() {
          return Object.keys(selected).filter(function (k) { return selected[k]; }).length;
        }
        function updateSelectUI() {
          var n = selectedCount();
          selCountEl.textContent = n + " de " + photos.length + " seleccionadas";
          selectAllBtn.textContent = (n === photos.length) ? "Deseleccionar todas" : "Seleccionar todas";
          allBtn.textContent = "Descargar seleccionadas (" + n + ")";
          allBtn.disabled = n === 0;
        }

        photos.forEach(function (rawPhoto, idx) {
          var item = document.createElement("div");
          item.className = "photo-grid-item";
          var proxied = "/api/photo-proxy?url=" + encodeURIComponent(rawPhoto) + "&n=" + (idx + 1);

          var pimg = document.createElement("img");
          pimg.src = proxied; pimg.alt = "Foto " + (idx + 1); pimg.loading = "lazy";

          var checkWrap = document.createElement("label");
          checkWrap.className = "photo-check";
          var cb = document.createElement("input");
          cb.type = "checkbox";
          cb.checked = true;
          cb.addEventListener("change", function () {
            selected[idx] = cb.checked;
            updateSelectUI();
          });
          checkWrap.appendChild(cb);

          var dlMini = document.createElement("a");
          dlMini.className = "dl-mini";
          dlMini.href = proxied;
          dlMini.setAttribute("download", "bpss_tiktok_foto_" + (idx + 1) + ".jpg");
          dlMini.innerHTML = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M4 19h16"/></svg>';

          item.appendChild(pimg);
          item.appendChild(checkWrap);
          item.appendChild(dlMini);
          grid.appendChild(item);
        });
        body.appendChild(grid);

        selectAllBtn.addEventListener("click", function () {
          var allSelected = selectedCount() === photos.length;
          photos.forEach(function (_p, idx) { selected[idx] = !allSelected; });
          grid.querySelectorAll('input[type="checkbox"]').forEach(function (cbEl, idx) {
            cbEl.checked = !!selected[idx];
          });
          updateSelectUI();
        });

        allBtn.addEventListener("click", function () {
          var toDownload = photos.map(function (_p, idx) { return idx; }).filter(function (idx) { return selected[idx]; });
          if (!toDownload.length) return;
          allBtn.disabled = true;
          var original = allBtn.textContent;
          var i = 0;

          function downloadNext() {
            if (i >= toDownload.length) {
              allBtn.disabled = false;
              updateSelectUI();
              return;
            }
            var currentIdx = toDownload[i];
            i++;
            allBtn.textContent = "Descargando " + i + "/" + toDownload.length + "...";
            var proxied2 = "/api/photo-proxy?url=" + encodeURIComponent(photos[currentIdx]) + "&n=" + (currentIdx + 1);
            fetch(proxied2)
              .then(function (r) {
                if (!r.ok) throw new Error("HTTP " + r.status);
                return r.blob();
              })
              .then(function (blob) {
                var u = URL.createObjectURL(blob);
                var a = document.createElement("a");
                a.href = u;
                a.setAttribute("download", "bpss_tiktok_foto_" + (currentIdx + 1) + ".jpg");
                a.style.display = "none";
                document.body.appendChild(a);
                a.click();
                a.remove();
                setTimeout(function () { URL.revokeObjectURL(u); }, 4000);
              })
              .catch(function () {})
              .finally(function () {
                setTimeout(downloadNext, 700);
              });
          }

          downloadNext();
        });
        body.appendChild(allBtn);
        updateSelectUI();

        var chipsMp3Only = document.createElement("div");
        chipsMp3Only.className = "chip-row";
        chipsMp3Only.appendChild(btnMp3);
        body.appendChild(chipsMp3Only);
"""

content = content[:start_idx] + new_block + content[end_idx:]

with open(path, "w", encoding="utf-8") as f:
    f.write(content)
print("OK_APLICADO")
