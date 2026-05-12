import sys
import json
import time
import re
import requests
from requests.exceptions import Timeout, ConnectionError

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTableWidget, QTableWidgetItem, QHeaderView, QPushButton,
    QLabel, QLineEdit, QTextEdit, QComboBox, QDialog,
    QFrame, QScrollArea, QStatusBar, QToolBar, QSizePolicy,
    QAbstractItemView, QMessageBox,
)
from PySide6.QtCore import Qt, QThread, Signal, QObject, QTimer, QSize
from PySide6.QtGui import QFont, QColor, QAction

# ─────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────
BASE_URL = "https://api.pahrul.my.id/api"
TIMEOUT  = 15

D = {
    "bg":         "#0d0f14", "surface":    "#161920", "surface2":  "#1e2230",
    "surface3":   "#252a3a", "border":     "#2a3045", "accent":    "#4f8ef7",
    "green":      "#3dd68c", "red":        "#f75f5f", "yellow":    "#f7c94f",
    "text":       "#e8ecf5", "muted":      "#7a8aaa", "dim":       "#4a5570",
}

STYLESHEET = f"""
QMainWindow,QWidget {{
    background:{D['bg']};
    color:{D['text']};
    font-family:'Segoe UI','Ubuntu',sans-serif;
    font-size:13px
}}
QToolBar {{
    background:{D['surface']};
    border-bottom:1px solid {D['border']};
    padding:4px 8px;spacing:6px
}}
QPushButton {{
    background:{D['surface2']}
    ;color:{D['text']};
    border:1px solid {D['border']};
    border-radius:5px;padding:5px 14px;
    font-size:12px;
    font-weight:500;
    min-width:70px
}}
QPushButton:hover {{
    background:{D['surface3']};
    border-color:{D['accent']}
}}
QPushButton:disabled {{
    opacity:0.35;color:{D['dim']}
}}
QPushButton#primary {{
    background:{D['accent']};
    color:#fff;
    border-color:{D['accent']}
}}
QPushButton#primary:hover {{
    background:#6fa3ff
}}
QPushButton#danger {{
    background:#4a1a1a;
    color:{D['red']};
    border-color:rgba(247,95,95,0.3)
}}
QPushButton#danger:hover {{
    background:rgba(247,95,95,0.2);
    border-color:{D['red']}
}}
QPushButton#success {{
    background:#1a4a34;
    color:{D['green']};
    border-color:rgba(61,214,140,0.3)
}}
QPushButton#success:hover {{
    background:rgba(61,214,140,0.15)
}}
QTableWidget {{
    background:{D['bg']};
    alternate-background-color:{D['surface']};
    color:{D['text']};
    border:none;
    gridline-color:{D['border']};
    selection-background-color:rgba(79,142,247,0.2);
    selection-color:{D['text']};
    font-size:12px
}}
QTableWidget::item {{
    padding:6px 10px;
    border-bottom:1px solid {D['border']}
}}
QHeaderView::section {{
    background:{D['surface2']};
    color:{D['muted']};border:none;
    border-bottom:1px solid {D['border']};
    border-right:1px solid {D['border']};
    padding:6px 10px;
    font-size:10px;
    font-weight:600;
    letter-spacing:1px
}}
QLineEdit,QTextEdit,QComboBox {{
    background:{D['surface2']};
    color:{D['text']};
    border:1px solid {D['border']};
    border-radius:5px;
    padding:6px 9px;
    font-size:13px;
    selection-background-color:{D['accent']}
}}
QLineEdit:focus,QTextEdit:focus,QComboBox:focus {{
    border-color:{D['accent']}
}}
QComboBox::drop-down {{
    border:none;
    width:20px
}}
QComboBox QAbstractItemView {{
    background:{D['surface2']};
    color:{D['text']};
    border:1px solid {D['border']};
    selection-background-color:{D['accent']}
}}
QScrollBar:vertical {{
    background:transparent;
    width:8px;
    margin:0
}}
QScrollBar::handle:vertical {{
    background:{D['border']};
    border-radius:4px;
    min-height:30px
}}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{
    height:0
}}
QStatusBar {{
    background:{D['surface']};
    border-top:1px solid {D['border']};
    color:{D['dim']};
    font-size:11px;
    padding:2px 10px
}}
QDialog {{
    background:{D['surface']}
}}
"""

# ─────────────────────────────────────────────
# API WORKER
# ─────────────────────────────────────────────
class WorkerSignals(QObject):
    finished = Signal(dict)
    progress = Signal(str)


class ApiWorker(QThread):
    def __init__(self, method, url, payload=None):
        super().__init__()
        self.method, self.url, self.payload = method.upper(), url, payload
        self.signals = WorkerSignals()

    def run(self):
        self.signals.progress.emit(f"{self.method} {self.url}")
        try:
            kw = {"headers": {"Content-Type": "application/json", "Accept": "application/json"}, "timeout": TIMEOUT}
            if self.payload:
                kw["json"] = self.payload
            r = requests.request(self.method, self.url, **kw)
            try:    data = r.json()
            except: data = {"raw": r.text}
            self.signals.finished.emit({"ok": r.ok, "status": r.status_code, "data": data, "error": None})
        except Timeout:
            self.signals.finished.emit({"ok": False, "status": 0, "data": None, "error": "TIMEOUT: Request melebihi 15 detik."})
        except ConnectionError as e:
            self.signals.finished.emit({"ok": False, "status": 0, "data": None, "error": f"CONNECTION ERROR: {str(e)[:120]}"})
        except Exception as e:
            self.signals.finished.emit({"ok": False, "status": 0, "data": None, "error": f"ERROR: {e}"})

# ─────────────────────────────────────────────
# FORM DIALOG
# ─────────────────────────────────────────────
class PostFormDialog(QDialog):
    def __init__(self, parent=None, post=None):
        super().__init__(parent)
        self.post, self.is_edit, self._worker = post, post is not None, None
        self.setWindowTitle("Edit Post" if self.is_edit else "Tambah Post Baru")
        self.setMinimumWidth(480)
        self.setModal(True)
        self._build_ui()
        if self.is_edit:
            self._fill_form()

    # ── helpers ──
    def _lbl(self, text, style=""):
        w = QLabel(text)
        w.setStyleSheet(style or f"color:{D['muted']};font-size:10px;font-weight:600;letter-spacing:1px;padding:0")
        return w

    def _err(self):
        w = QLabel(); w.setStyleSheet(f"color:{D['red']};font-size:11px;padding:0"); w.hide(); return w

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(0); layout.setContentsMargins(0,0,0,0)

        hdr = QLabel("Edit Post" if self.is_edit else "✦ Tambah Post Baru")
        hdr.setStyleSheet(f"background:{D['surface2']};color:{D['text']};font-size:14px;font-weight:600;padding:14px 20px;border-bottom:1px solid {D['border']}")
        layout.addWidget(hdr)

        body = QWidget(); body.setStyleSheet(f"padding:18px 20px;background:{D['surface']}")
        fl = QVBoxLayout(body); fl.setSpacing(12); fl.setContentsMargins(0,0,0,0)

        # Fields: (attr_name, label, widget_type, placeholder)
        fields = [
            ("f_title",  "Judul *",   "line",  "Masukkan judul post..."),
            ("f_body",   "Konten *",  "text",  "Tulis isi konten post..."),
            ("f_author", "Author *",  "line",  "Nama penulis..."),
            ("f_slug",   "Slug *",    "line",  "judul-post-url-friendly..."),
        ]
        self._errors = {}
        for attr, label, kind, ph in fields:
            fl.addWidget(self._lbl(label))
            if kind == "line":
                w = QLineEdit(); w.setPlaceholderText(ph)
            else:
                w = QTextEdit(); w.setPlaceholderText(ph); w.setFixedHeight(100)
            setattr(self, attr, w)
            e = self._err()
            self._errors[attr] = e
            fl.addWidget(w); fl.addWidget(e)
            if attr == "f_slug":
                hint = QLabel("Huruf kecil & tanda hubung. Harus unik.")
                hint.setStyleSheet(f"color:{D['dim']};font-size:11px;padding:0")
                fl.addWidget(hint)

        fl.addWidget(self._lbl("Status *"))
        self.f_status = QComboBox()
        self.f_status.addItem("published", "published")
        self.f_status.addItem("draft", "draft")
        fl.addWidget(self.f_status)

        self.e_global = QLabel()
        self.e_global.setStyleSheet(f"color:{D['red']};font-size:12px;padding:4px 0")
        self.e_global.setWordWrap(True); self.e_global.hide()
        fl.addWidget(self.e_global)

        layout.addWidget(body)

        footer = QWidget()
        footer.setStyleSheet(f"background:{D['surface']};border-top:1px solid {D['border']};padding:10px 20px")
        flay = QHBoxLayout(footer); flay.setContentsMargins(0,0,0,0); flay.addStretch()
        btn_cancel = QPushButton("Batal"); btn_cancel.clicked.connect(self.reject)
        self.btn_submit = QPushButton("Simpan Perubahan" if self.is_edit else "Tambah Post")
        self.btn_submit.setObjectName("primary"); self.btn_submit.clicked.connect(self._submit)
        flay.addWidget(btn_cancel); flay.addWidget(self.btn_submit)
        layout.addWidget(footer)

        if not self.is_edit:
            self.f_title.textChanged.connect(self._auto_slug)

    def _fill_form(self):
        self.f_title.setText(self.post.get("title", ""))
        self.f_body.setPlainText(self.post.get("body", ""))
        self.f_author.setText(self.post.get("author", ""))
        self.f_slug.setText(self.post.get("slug", ""))
        self.f_status.setCurrentIndex(0 if self.post.get("status") == "published" else 1)

    def _auto_slug(self, text):
        s = re.sub(r'-+', '-', re.sub(r'\s+', '-', re.sub(r'[^a-z0-9\s-]', '', text.lower().strip())))
        self.f_slug.setText(s)

    def _get_val(self, attr):
        w = getattr(self, attr)
        return w.toPlainText().strip() if isinstance(w, QTextEdit) else w.text().strip()

    def _submit(self):
        # Clear errors
        for e in self._errors.values(): e.hide(); e.setText("")
        for attr in ("f_title","f_body","f_author","f_slug"):
            getattr(self, attr).setStyleSheet("")
        self.e_global.hide()

        vals = {a: self._get_val(a) for a in ("f_title","f_body","f_author","f_slug")}
        labels = {"f_title":"Judul","f_body":"Konten","f_author":"Author","f_slug":"Slug"}
        has_err = False
        for attr, val in vals.items():
            if not val:
                getattr(self, attr).setStyleSheet(f"border-color:{D['red']}")
                self._errors[attr].setText(f"{labels[attr]} wajib diisi.")
                self._errors[attr].show()
                has_err = True
        if has_err:
            return

        payload = {"title": vals["f_title"], "body": vals["f_body"], "author": vals["f_author"], "slug": vals["f_slug"], "status": self.f_status.currentData()}

        self.btn_submit.setEnabled(False)
        self.btn_submit.setText("Menyimpan...")

        url    = f"{BASE_URL}/posts" + (f"/{self.post['id']}" if self.is_edit else "")
        method = "PUT" if self.is_edit else "POST"
        self._worker = ApiWorker(method, url, payload)
        self._worker.signals.finished.connect(self._on_done)
        self._worker.start()

    def _on_done(self, result):
        self.btn_submit.setEnabled(True)
        self.btn_submit.setText("Simpan Perubahan" if self.is_edit else "Tambah Post")

        if not result["ok"]:
            if result["status"] == 422 and result["data"]:
                errs = result["data"].get("errors", result["data"])
                if isinstance(errs, dict):
                    field_map = {"title":"f_title","body":"f_body","author":"f_author","slug":"f_slug"}
                    for key, attr in field_map.items():
                        if key in errs:
                            msg = errs[key][0] if isinstance(errs[key], list) else str(errs[key])
                            getattr(self, attr).setStyleSheet(f"border-color:{D['red']}")
                            self._errors[attr].setText(msg); self._errors[attr].show()
                    self.e_global.setText("⚠ Validasi gagal. Periksa kembali form."); self.e_global.show()
                    return
            msg = result.get("error") or f"HTTP {result['status']}: {json.dumps(result['data'])[:200]}"
            self.e_global.setText(f"✕ {msg}"); self.e_global.show()
            return

        self.returned_data = result["data"]
        self.accept()

# ─────────────────────────────────────────────
# MAIN WINDOW
# ─────────────────────────────────────────────
class PostManagerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Post Manager")
        self.setMinimumSize(1000, 650)
        self._workers, self._posts, self._selected = [], [], None
        self._setup_ui()
        self._load_posts()

    def _setup_ui(self):
        central = QWidget(); self.setCentralWidget(central)
        layout = QVBoxLayout(central); layout.setSpacing(0); layout.setContentsMargins(0,0,0,0)
        self._build_toolbar()

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setStyleSheet(f"QSplitter::handle{{background:{D['border']}}}")
        splitter.addWidget(self._build_table_panel())
        splitter.addWidget(self._build_detail_panel())
        splitter.setStretchFactor(0, 3); splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, 1)

        self.status_bar = QStatusBar(); self.setStatusBar(self.status_bar)
        self._sb = QLabel("Siap")
        self.status_bar.addPermanentWidget(self._sb)
        self.status_bar.addPermanentWidget(QLabel(""), 1)
        self.status_bar.addPermanentWidget(QLabel("Thread: QThread  |  API: api.pahrul.my.id"))

    def _build_toolbar(self):
        tb = QToolBar("Main"); tb.setMovable(False)
        tb.setStyleSheet(f"QToolBar{{background:{D['surface']};border-bottom:1px solid {D['border']};padding:5px 12px;spacing:6px}}")
        self.addToolBar(tb)

        brand = QLabel("  POST MANAGER  ")
        brand.setStyleSheet(f"color:{D['accent']};font-size:12px;font-weight:700;letter-spacing:3px;padding:4px 10px;border:1px solid {D['accent']};border-radius:4px;margin-right:8px")
        tb.addWidget(brand)
        tb.addWidget(self._vsep())

        self.btn_refresh = QPushButton("↻  Refresh"); self.btn_refresh.clicked.connect(self._load_posts)
        tb.addWidget(self.btn_refresh); tb.addWidget(self._vsep())

        self.btn_add = QPushButton("＋  Tambah Post"); self.btn_add.setObjectName("success")
        self.btn_add.clicked.connect(self._open_add); tb.addWidget(self.btn_add)

        self.btn_edit = QPushButton("✎  Edit"); self.btn_edit.setEnabled(False)
        self.btn_edit.clicked.connect(self._open_edit); tb.addWidget(self.btn_edit)

        self.btn_delete = QPushButton("✕  Hapus"); self.btn_delete.setObjectName("danger")
        self.btn_delete.setEnabled(False); self.btn_delete.clicked.connect(self._confirm_delete)
        tb.addWidget(self.btn_delete)

        spacer = QWidget(); spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        self.lbl_sel = QLabel("Tidak ada baris dipilih")
        self.lbl_sel.setStyleSheet(f"color:{D['dim']};font-size:11px;margin-right:8px")
        tb.addWidget(self.lbl_sel)

    def _vsep(self):
        s = QFrame(); s.setFrameShape(QFrame.VLine)
        s.setStyleSheet(f"color:{D['border']};margin:4px 2px"); return s

    def _build_table_panel(self):
        frame = QFrame(); frame.setObjectName("panel")
        lay = QVBoxLayout(frame); lay.setSpacing(0); lay.setContentsMargins(0,0,0,0)

        hdr = QWidget(); hdr.setStyleSheet(f"background:{D['surface']};border-bottom:1px solid {D['border']}")
        hl = QHBoxLayout(hdr); hl.setContentsMargins(12,8,12,8)
        tl = QLabel("DAFTAR POSTS"); tl.setStyleSheet(f"color:{D['dim']};font-size:10px;font-weight:700;letter-spacing:2px")
        self.lbl_count = QLabel("0 posts")
        self.lbl_count.setStyleSheet(f"background:{D['surface2']};border:1px solid {D['border']};border-radius:10px;padding:2px 10px;color:{D['muted']};font-size:10px")
        hl.addWidget(tl); hl.addStretch(); hl.addWidget(self.lbl_count)
        lay.addWidget(hdr)

        self.lbl_loading = QLabel("⟳  Memuat data...")
        self.lbl_loading.setAlignment(Qt.AlignCenter)
        self.lbl_loading.setStyleSheet(f"color:{D['dim']};font-size:13px;padding:40px")

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["#","Judul","Author","Slug","Status"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        for col in (2,3,4): self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True); self.table.setShowGrid(False)
        self.table.itemSelectionChanged.connect(self._on_row_selected)
        self.table.hide()

        lay.addWidget(self.lbl_loading); lay.addWidget(self.table, 1)
        return frame

    def _build_detail_panel(self):
        frame = QFrame()
        lay = QVBoxLayout(frame); lay.setSpacing(0); lay.setContentsMargins(0,0,0,0)

        hdr = QLabel("DETAIL POST")
        hdr.setStyleSheet(f"color:{D['dim']};font-size:10px;font-weight:600;letter-spacing:2px;padding:8px 12px;background:{D['surface']};border-bottom:1px solid {D['border']}")
        lay.addWidget(hdr)

        self.detail_placeholder = QLabel("👆  Pilih baris untuk melihat detail")
        self.detail_placeholder.setAlignment(Qt.AlignCenter)
        self.detail_placeholder.setStyleSheet(f"color:{D['dim']};font-size:12px;padding:40px")
        lay.addWidget(self.detail_placeholder, 1)

        self.detail_loading = QLabel("⟳  Memuat detail...")
        self.detail_loading.setAlignment(Qt.AlignCenter)
        self.detail_loading.setStyleSheet(f"color:{D['dim']};font-size:13px;padding:40px")
        self.detail_loading.hide(); lay.addWidget(self.detail_loading)

        self.detail_scroll = QScrollArea()
        self.detail_scroll.setWidgetResizable(True); self.detail_scroll.setFrameShape(QFrame.NoFrame)
        self.detail_scroll.setStyleSheet(f"background:{D['surface']}"); self.detail_scroll.hide()
        lay.addWidget(self.detail_scroll, 1)
        return frame

    # ── data loading ──
    def _load_posts(self):
        self.table.hide()
        self.lbl_loading.setText("⟳  Memuat data..."); self.lbl_loading.show()
        self._set_status("Mengambil data posts...")
        w = ApiWorker("GET", f"{BASE_URL}/posts")
        w.signals.finished.connect(self._on_posts_loaded)
        w.signals.progress.connect(self._set_status)
        self._workers.append(w); w.start()

    def _on_posts_loaded(self, result):
        self._clean_worker(self.sender())
        if not result["ok"] or result["error"]:
            msg = result["error"] or f"HTTP {result['status']}"
            self.lbl_loading.setText(f"⚠  Gagal memuat: {msg}")
            self._set_status(f"Error: {msg}"); return

        data = result["data"]
        self._posts = data if isinstance(data, list) else data.get("data", [])
        self._render_table()
        self._set_status(f"Loaded {len(self._posts)} posts · {time.strftime('%H:%M:%S')}")

    def _render_table(self):
        self.table.setRowCount(0)
        self.lbl_count.setText(f"{len(self._posts)} posts")
        if not self._posts:
            self.lbl_loading.setText("📄  Belum ada post."); return

        self.lbl_loading.hide(); self.table.show()
        for post in self._posts:
            row = self.table.rowCount(); self.table.insertRow(row)
            id_item = QTableWidgetItem(str(post.get("id","")))
            id_item.setForeground(QColor(D["dim"])); id_item.setFont(QFont("Consolas",10))
            id_item.setData(Qt.UserRole, post); self.table.setItem(row, 0, id_item)

            t = QTableWidgetItem(post.get("title","")); t.setFont(QFont("Segoe UI",12,QFont.Medium))
            self.table.setItem(row, 1, t)
            a = QTableWidgetItem(post.get("author","—")); a.setForeground(QColor(D["muted"]))
            self.table.setItem(row, 2, a)
            s = QTableWidgetItem(post.get("slug","")); s.setFont(QFont("Consolas",10)); s.setForeground(QColor(D["dim"]))
            self.table.setItem(row, 3, s)

            status = post.get("status","draft")
            si = QTableWidgetItem("● published" if status=="published" else "○ draft")
            si.setForeground(QColor(D["green"] if status=="published" else D["yellow"]))
            si.setFont(QFont("Consolas",10,QFont.Bold)); self.table.setItem(row, 4, si)

        self.table.resizeRowsToContents()
        if self._selected:
            for row in range(self.table.rowCount()):
                item = self.table.item(row, 0)
                if item and item.data(Qt.UserRole).get("id") == self._selected.get("id"):
                    self.table.selectRow(row); break

    def _on_row_selected(self):
        if not self.table.selectedItems():
            self._selected = None
            self.btn_edit.setEnabled(False); self.btn_delete.setEnabled(False)
            self.lbl_sel.setText("Tidak ada baris dipilih"); return

        post = self.table.item(self.table.currentRow(), 0).data(Qt.UserRole)
        self._selected = post
        self.btn_edit.setEnabled(True); self.btn_delete.setEnabled(True)
        self.lbl_sel.setText(f"Dipilih: {post.get('title','')[:40]}")
        self._load_detail(post["id"])

    def _load_detail(self, post_id):
        self.detail_placeholder.hide(); self.detail_scroll.hide(); self.detail_loading.show()
        w = ApiWorker("GET", f"{BASE_URL}/posts/{post_id}")
        w.signals.finished.connect(self._on_detail_loaded)
        self._workers.append(w); w.start()

    def _on_detail_loaded(self, result):
        self._clean_worker(self.sender()); self.detail_loading.hide()
        if not result["ok"] or result["error"]:
            self.detail_placeholder.setText(f"⚠  Gagal memuat detail:\n{result['error'] or f'HTTP {result[chr(115)+'tatus']}'}")
            self.detail_placeholder.show(); return
        data = result["data"]
        if isinstance(data, dict) and "data" in data: data = data["data"]
        if not data: self.detail_placeholder.show(); return
        self._render_detail(data)

    def _render_detail(self, post):
        w = QWidget(); w.setStyleSheet(f"background:{D['surface']};padding:16px")
        lay = QVBoxLayout(w); lay.setSpacing(10); lay.setContentsMargins(16,16,16,16)

        def field(label, value, mono=False):
            l = QLabel(label.upper())
            l.setStyleSheet(f"color:{D['dim']};font-size:9px;font-weight:700;letter-spacing:2px;padding:0")
            v = QLabel(str(value)); v.setWordWrap(True)
            v.setStyleSheet(f"color:{D['accent']};font-family:Consolas,monospace;font-size:11px" if mono
                            else f"color:{D['text']};font-size:12px")
            lay.addWidget(l); lay.addWidget(v)

        field("ID", f"#{post.get('id','?')}", mono=True)
        field("Judul", post.get("title","—"))
        field("Author", post.get("author","—"))
        field("Slug", post.get("slug","—"), mono=True)

        status = post.get("status","draft")
        sl = QLabel("STATUS"); sl.setStyleSheet(f"color:{D['dim']};font-size:9px;font-weight:700;letter-spacing:2px")
        sv = QLabel("● published" if status=="published" else "○ draft")
        sv.setStyleSheet(f"color:{D['green'] if status=='published' else D['yellow']};font-family:Consolas,monospace;font-size:11px;font-weight:700")
        lay.addWidget(sl); lay.addWidget(sv)

        bl = QLabel("KONTEN"); bl.setStyleSheet(f"color:{D['dim']};font-size:9px;font-weight:700;letter-spacing:2px")
        bv = QLabel(post.get("body","—")); bv.setWordWrap(True)
        bv.setStyleSheet(f"background:{D['surface2']};border:1px solid {D['border']};border-radius:5px;padding:10px;color:{D['muted']};font-size:12px;line-height:1.6")
        lay.addWidget(bl); lay.addWidget(bv)
        lay.addStretch()

        self.detail_scroll.setWidget(w); self.detail_scroll.show()

    # ── CRUD actions ──
    def _open_add(self):
        dlg = PostFormDialog(self)
        if dlg.exec() == QDialog.Accepted:
            data = getattr(dlg, "returned_data", {})
            new_id = data.get("id") or (data.get("data") or {}).get("id","?")
            self._toast(f"✓  Post berhasil ditambahkan. ID: {new_id}")
            self._load_posts()

    def _open_edit(self):
        if not self._selected: return
        dlg = PostFormDialog(self, post=self._selected)
        if dlg.exec() == QDialog.Accepted:
            self._toast("✓  Post berhasil diperbarui."); self._load_posts()

    def _confirm_delete(self):
        if not self._selected: return
        title = self._selected.get("title","")
        dlg = QMessageBox(self); dlg.setWindowTitle("Konfirmasi Hapus")
        dlg.setIcon(QMessageBox.Warning); dlg.setText(f'Hapus post:\n"{title}"?')
        dlg.setInformativeText("⚠ Cascade Delete — Semua komentar akan ikut terhapus.")
        dlg.setStandardButtons(QMessageBox.Cancel | QMessageBox.Yes)
        dlg.button(QMessageBox.Yes).setText("Hapus Permanen")
        dlg.button(QMessageBox.Cancel).setText("Batal")
        dlg.setStyleSheet(STYLESHEET)
        if dlg.exec() == QMessageBox.Yes: self._execute_delete()

    def _execute_delete(self):
        pid, title = self._selected["id"], self._selected.get("title","")
        self._set_status(f"Menghapus post #{pid}...")
        w = ApiWorker("DELETE", f"{BASE_URL}/posts/{pid}")
        w.signals.finished.connect(lambda r: self._on_deleted(r, title))
        self._workers.append(w); w.start()

    def _on_deleted(self, result, title):
        self._clean_worker(self.sender())
        if not result["ok"] or result["error"]:
            self._toast(f"✕  Gagal menghapus: {result['error'] or f'HTTP {result[chr(115)+chr(116)+chr(97)+chr(116)+chr(117)+chr(115)]}'}", err=True); return

        self._selected = None
        for btn in (self.btn_edit, self.btn_delete): btn.setEnabled(False)
        self.lbl_sel.setText("Tidak ada baris dipilih")
        self.detail_scroll.hide(); self.detail_placeholder.setText("👆  Pilih baris untuk melihat detail")
        self.detail_placeholder.show()
        self._toast(f'✓  Post "{title}" berhasil dihapus.')
        self._load_posts()

    # ── helpers ──
    def _clean_worker(self, w):
        if w in self._workers: self._workers.remove(w)

    def _set_status(self, msg):
        self._sb.setText(msg)

    def _toast(self, msg, err=False):
        color = D["red"] if err else D["green"]
        self.status_bar.showMessage(msg, 5000)
        self.status_bar.setStyleSheet(f"color:{color}")
        QTimer.singleShot(5000, lambda: self.status_bar.setStyleSheet(""))

# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    app.setApplicationName("Post Manager")
    window = PostManagerWindow(); window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()