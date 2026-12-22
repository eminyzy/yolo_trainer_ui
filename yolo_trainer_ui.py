import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Optional
import customtkinter as ctk

ctk.set_appearance_mode("dark")


def _mono_theme() -> str:
    """customtkinter'in 'blue' temasini siyah-beyaz tonlara cevirip gecici dosyaya yazar."""
    try:
        base = os.path.join(
            os.path.dirname(ctk.__file__), "assets", "themes", "blue.json"
        )
        with open(base, encoding="utf-8") as f:
            theme = json.load(f)

        def setv(widget: str, key: str, dark: str) -> None:
            cur = theme.get(widget, {}).get(key)
            if isinstance(cur, list) and len(cur) == 2:
                theme[widget][key] = [cur[0], dark]
            elif widget in theme:
                theme[widget][key] = dark

        setv("CTk", "fg_color", "#000000")
        setv("CTkFrame", "fg_color", "#0b0b0b")
        setv("CTkFrame", "top_fg_color", "#141414")
        setv("CTkFrame", "border_color", "#2a2a2a")
        setv("CTkButton", "fg_color", "#262626")
        setv("CTkButton", "hover_color", "#3d3d3d")
        setv("CTkButton", "border_color", "#ffffff")
        setv("CTkButton", "text_color", "#ffffff")
        setv("CTkButton", "text_color_disabled", "#6b6b6b")
        setv("CTkCheckBox", "fg_color", "#f5f5f5")
        setv("CTkCheckBox", "hover_color", "#cfcfcf")
        setv("CTkCheckBox", "border_color", "#8f8f8f")
        setv("CTkCheckBox", "checkmark_color", "#000000")
        setv("CTkCheckBox", "text_color", "#ffffff")
        setv("CTkEntry", "fg_color", "#111111")
        setv("CTkEntry", "border_color", "#333333")
        setv("CTkEntry", "text_color", "#ffffff")
        setv("CTkEntry", "placeholder_text_color", "#7a7a7a")
        setv("CTkComboBox", "fg_color", "#111111")
        setv("CTkComboBox", "border_color", "#333333")
        setv("CTkComboBox", "button_color", "#2f2f2f")
        setv("CTkComboBox", "button_hover_color", "#4a4a4a")
        setv("CTkComboBox", "text_color", "#ffffff")
        setv("CTkOptionMenu", "fg_color", "#262626")
        setv("CTkOptionMenu", "button_color", "#2f2f2f")
        setv("CTkOptionMenu", "button_hover_color", "#4a4a4a")
        setv("CTkProgressBar", "fg_color", "#262626")
        setv("CTkProgressBar", "progress_color", "#f5f5f5")
        setv("CTkTextbox", "fg_color", "#050505")
        setv("CTkTextbox", "border_color", "#2a2a2a")
        setv("CTkTextbox", "text_color", "#d9d9d9")
        setv("CTkScrollbar", "button_color", "#3a3a3a")
        setv("CTkScrollbar", "button_hover_color", "#5a5a5a")
        setv("CTkLabel", "text_color", "#ffffff")
        setv("DropdownMenu", "fg_color", "#111111")
        setv("DropdownMenu", "hover_color", "#2f2f2f")
        setv("DropdownMenu", "text_color", "#ffffff")

        path = os.path.join(tempfile.gettempdir(), "kadrone_mono_theme.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(theme, f)
        return path
    except Exception:
        return "blue"


ctk.set_default_color_theme(_mono_theme())

BG_COLOR = "#000000"
CARD_COLOR = "#0b0b0b"
CARD_BORDER = "#2e2e2e"
MUTED_TEXT = "#8f8f8f"
NAV_BG = "#0a0a0a"
NAV_ACTIVE_BG = "#f5f5f5"
NAV_ACTIVE_FG = "#000000"
NAV_IDLE_BG = "#161616"
NAV_IDLE_FG = "#cfcfcf"

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\[\?[0-9;]*[a-zA-Z]|\[K")
EPOCH_LINE_RE = re.compile(
    r"^\s*(\d+)\s*/\s*(\d+)\s+\S+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
)
VAL_LINE_RE = re.compile(
    r"^\s*all\s+\d+\s+\d+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
)
SAVE_DIR_RE = re.compile(r"Results saved to\s+(.+)$")
NEG_PROGRESS_RE = re.compile(r"^\[PROGRESS\]\s+(\d+)/(\d+)\s+saved=(\d+)")
NEG_SAVED_RE = re.compile(r"^\[SAVED\]\s+(\d+)")
NEG_PREVIEW_RE = re.compile(r"^\[PREVIEW\]\s+(.+)$")

STOCK_MODELS = [
    "yolo11s.pt",
    "yolo11n.pt",
    "yolo11m.pt",
    "yolo26s.pt",
    "yolo26n.pt",
    "yolov8s.pt",
    "yolov8n.pt",
]

NEG_COLLECTOR_CODE = "\n".join(
    [
        "import sys",
        "import traceback",
        "from pathlib import Path",
        "",
        "def imwrite_unicode(path, image):",
        "    import cv2",
        "    ok, buf = cv2.imencode('.jpg', image)",
        "    if not ok:",
        "        return False",
        "    buf.tofile(str(path))",
        "    return True",
        "",
        "def main():",
        "    (video, weights, out_dir, min_conf, max_conf, cooldown, imgsz,",
        "     preview, mode, bg_every) = sys.argv[1:11]",
        "    min_conf = float(min_conf)",
        "    max_conf = float(max_conf)",
        "    cooldown = max(1, int(cooldown))",
        "    imgsz = int(imgsz)",
        "    preview = preview == '1'",
        "    bg_every = max(0, int(bg_every))",
        "    pure = mode == 'pure'",
        "    print('[INFO] Paketler yukleniyor...', flush=True)",
        "    try:",
        "        import cv2",
        "        from ultralytics import YOLO",
        "    except Exception as exc:",
        "        print(f'[HATA] Paket yuklenemedi: {exc}', flush=True)",
        "        return 2",
        "    out = Path(out_dir)",
        "    if pure:",
        "        base = out",
        "        images_dir = base / 'images'",
        "        labels_dir = base / 'labels'",
        "        labels_dir.mkdir(parents=True, exist_ok=True)",
        "    else:",
        "        base = out / 'adaylar'",
        "        images_dir = base / 'images'",
        "        labels_dir = None",
        "    previews_dir = base / 'previews'",
        "    images_dir.mkdir(parents=True, exist_ok=True)",
        "    if preview:",
        "        previews_dir.mkdir(parents=True, exist_ok=True)",
        "    model = YOLO(weights)",
        "    cap = cv2.VideoCapture(video)",
        "    if not cap.isOpened():",
        "        print(f'[HATA] Video acilamadi: {video}', flush=True)",
        "        return 4",
        "    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)",
        "    print(f'[PROGRESS] 0/{total} saved=0', flush=True)",
        "    stem = Path(video).stem",
        "    frame_idx = 0",
        "    last_saved = -cooldown",
        "    last_bg = -10**9",
        "    saved = 0",
        "    def save(name, frame, res):",
        "        if not imwrite_unicode(images_dir / f'{name}.jpg', frame):",
        "            return False",
        "        if labels_dir is not None:",
        "            (labels_dir / f'{name}.txt').write_text('', encoding='utf-8')",
        "        if preview:",
        "            p_path = previews_dir / f'{name}.jpg'",
        "            if imwrite_unicode(p_path, res.plot()):",
        "                print(f'[PREVIEW] {p_path}', flush=True)",
        "        return True",
        "    while True:",
        "        ok, frame = cap.read()",
        "        if not ok:",
        "            break",
        "        if frame_idx - last_saved >= cooldown:",
        "            res = model(frame, imgsz=imgsz, conf=min_conf, verbose=False)[0]",
        "            boxes = res.boxes",
        "            n = 0 if boxes is None else len(boxes)",
        "            if n > 0:",
        "                confs = boxes.conf.cpu().numpy()",
        "                take = True if pure else any(min_conf <= c <= max_conf for c in confs)",
        "                if take:",
        "                    tag = 'fp' if pure else 'cand'",
        "                    name = f'{tag}_{stem}_{frame_idx:06d}'",
        "                    if save(name, frame, res):",
        "                        last_saved = frame_idx",
        "                        saved += 1",
        "                        print(f'[SAVED] {saved}', flush=True)",
        "            elif pure and bg_every > 0 and frame_idx - last_bg >= bg_every:",
        "                name = f'bg_{stem}_{frame_idx:06d}'",
        "                if save(name, frame, res):",
        "                    last_bg = frame_idx",
        "                    saved += 1",
        "                    print(f'[SAVED] {saved}', flush=True)",
        "        frame_idx += 1",
        "        if frame_idx % 30 == 0:",
        "            print(f'[PROGRESS] {frame_idx}/{total} saved={saved}', flush=True)",
        "    cap.release()",
        "    print(f'[PROGRESS] {frame_idx}/{max(total, frame_idx)} saved={saved}', flush=True)",
        "    return 0",
        "",
        "if __name__ == '__main__':",
        "    try:",
        "        sys.exit(main())",
        "    except Exception:",
        "        traceback.print_exc()",
        "        sys.exit(1)",
    ]
)


class YoloTrainerApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("KADRONE YOLO Trainer")
        self.geometry("1080x860")
        self.minsize(920, 720)

        self.process: Optional[subprocess.Popen[str]] = None
        self.is_training: bool = False
        self.current_task: Optional[str] = None
        self._stop_requested: bool = False
        self.current_epoch: int = 0
        self.total_epochs: int = 100
        self.last_losses: tuple[str, str, str] = ("-", "-", "-")
        self.last_run_dir: Optional[str] = None

        self._live_running: bool = False
        self._live_stop_event = threading.Event()
        self._current_ctk_img: Optional[ctk.CTkImage] = None

        self.tabs: dict[str, ctk.CTkFrame] = {}
        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        self.active_tab: str = "train"

        self.build_ui()
        self.lift()
        self.attributes("-topmost", True)
        self.after(200, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def build_ui(self) -> None:
        self.configure(fg_color=BG_COLOR)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(12, 6))

        self._logo_img = self._load_logo()
        if self._logo_img is not None:
            ctk.CTkLabel(header, image=self._logo_img, text="").pack(
                side="left", padx=(0, 12)
            )
        ctk.CTkLabel(
            header,
            text="YOLO Eğitim Paneli" if self._logo_img is not None else "KADRONE YOLO Eğitim Paneli",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(side="left")

        self.stop_btn = ctk.CTkButton(
            header,
            text="■ Durdur",
            height=30,
            width=95,
            corner_radius=15,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#2b2b2b",
            hover_color="#444444",
            state="disabled",
            command=self.stop_training,
        )
        self.stop_btn.pack(side="right", padx=(10, 0))

        self.status_badge = ctk.CTkLabel(
            header,
            text="● Hazır",
            text_color="#ffffff",
            fg_color="#161616",
            corner_radius=14,
            height=30,
            width=155,
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.status_badge.pack(side="right")

        navbar = ctk.CTkFrame(
            self,
            fg_color=NAV_BG,
            corner_radius=12,
            border_width=1,
            border_color=CARD_BORDER,
            height=48,
        )
        navbar.pack(fill="x", padx=20, pady=(2, 8))

        nav_items = [
            ("train", "Model Eğitimi"),
            ("test", "Video Testi & Negatif"),
            ("live", "Canlı Önizleme"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                navbar,
                text=label,
                height=34,
                corner_radius=8,
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color=NAV_IDLE_BG,
                hover_color="#2f2f2f",
                text_color=NAV_IDLE_FG,
                command=lambda k=key: self.show_tab(k),
            )
            btn.pack(side="left", fill="x", expand=True, padx=6, pady=6)
            self.nav_buttons[key] = btn

        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.pack(fill="both", expand=True, padx=20, pady=(0, 12))

        for key in ("train", "test", "live"):
            self.tabs[key] = ctk.CTkFrame(self.content_area, fg_color="transparent")

        self._build_train_tab(self.tabs["train"])
        self._build_test_tab(self.tabs["test"])
        self._build_live_tab(self.tabs["live"])

        self.show_tab("train")
        self.update_preview()
        self._update_model_info()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def show_tab(self, key: str) -> None:
        self.active_tab = key
        for name, frame in self.tabs.items():
            if name == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for name, btn in self.nav_buttons.items():
            if name == key:
                btn.configure(fg_color=NAV_ACTIVE_BG, text_color=NAV_ACTIVE_FG, hover_color="#e0e0e0")
            else:
                btn.configure(fg_color=NAV_IDLE_BG, text_color=NAV_IDLE_FG, hover_color="#2f2f2f")

    def _load_logo(self) -> Optional[ctk.CTkImage]:
        try:
            from PIL import Image
        except Exception:
            return None
        base = os.path.dirname(os.path.abspath(__file__))
        for ext in ("png", "jpg", "jpeg", "webp"):
            path = os.path.join(base, f"kadrone_logo.{ext}")
            if os.path.isfile(path):
                try:
                    img = Image.open(path).convert("RGB")
                    h = 52
                    w = max(1, int(img.width * h / img.height))
                    return ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))
                except Exception:
                    return None
        return None

    def _card(self, parent: ctk.CTkFrame) -> ctk.CTkFrame:
        return ctk.CTkFrame(
            parent,
            fg_color=CARD_COLOR,
            corner_radius=14,
            border_width=1,
            border_color=CARD_BORDER,
        )

    def _section_title(self, parent: ctk.CTkFrame, text: str, color: str = "#ffffff") -> None:
        ctk.CTkLabel(
            parent,
            text="▍ " + text,
            text_color=color,
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, columnspan=4, padx=14, pady=(12, 4), sticky="w")

    def _build_train_tab(self, parent: ctk.CTkFrame) -> None:
        train_frame = self._card(parent)
        train_frame.pack(fill="x", pady=(0, 8))
        train_frame.columnconfigure(1, weight=1)
        self._section_title(train_frame, "EĞİTİM AYARLARI  (data.yaml + temel model)")

        ctk.CTkLabel(train_frame, text="data.yaml:", width=130, anchor="w").grid(
            row=1, column=0, padx=(14, 6), pady=5, sticky="w"
        )
        self.data_entry = ctk.CTkEntry(
            train_frame, placeholder_text="data.yaml dosyasını seç..."
        )
        self.data_entry.grid(row=1, column=1, padx=6, pady=5, sticky="ew")
        ctk.CTkButton(
            train_frame, text="Gözat", width=95, command=self.browse_data
        ).grid(row=1, column=2, padx=(6, 14), pady=5)

        ctk.CTkLabel(train_frame, text="Eğitim Modeli:", width=130, anchor="w").grid(
            row=2, column=0, padx=(14, 6), pady=5, sticky="w"
        )
        self.model_var = ctk.StringVar(value="yolo11s.pt")
        self.model_combo = ctk.CTkComboBox(
            train_frame, variable=self.model_var, values=STOCK_MODELS
        )
        self.model_combo.grid(row=2, column=1, padx=6, pady=5, sticky="ew")
        ctk.CTkButton(
            train_frame, text="Seç (.pt)", width=95, command=self.browse_model
        ).grid(row=2, column=2, padx=(6, 14), pady=5)

        params = ctk.CTkFrame(train_frame, fg_color="transparent")
        params.grid(row=3, column=0, columnspan=3, padx=0, pady=(2, 0), sticky="ew")

        self.name_entry = self._add_param(params, 0, 0, "Koşu Adı:", "KADRONE_S_768")
        self.imgsz_var = ctk.StringVar(value="768")
        ctk.CTkLabel(params, text="imgsz:", anchor="w").grid(
            row=0, column=2, padx=(16, 4), pady=6, sticky="w"
        )
        ctk.CTkComboBox(
            params,
            variable=self.imgsz_var,
            values=["640", "768", "832", "960", "1024", "1280"],
            width=110,
        ).grid(row=0, column=3, padx=4, pady=6, sticky="w")
        self.epochs_entry = self._add_param(params, 0, 4, "Epochs:", "100", width=90)

        self.batch_entry = self._add_param(params, 1, 0, "Batch:", "16")
        self.patience_entry = self._add_param(params, 1, 2, "Patience:", "20", width=110)
        self.mosaic_entry = self._add_param(params, 1, 4, "close_mosaic:", "10", width=90)

        self.device_entry = self._add_param(params, 2, 0, "Device:", "0")
        self.workers_entry = self._add_param(params, 2, 2, "Workers:", "4", width=110)
        self.cache_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(params, text="cache=ram", variable=self.cache_var).grid(
            row=2, column=4, columnspan=2, padx=(16, 4), pady=6, sticky="w"
        )

        cmd_row = ctk.CTkFrame(train_frame, fg_color="transparent")
        cmd_row.grid(row=4, column=0, columnspan=3, padx=10, pady=(2, 4), sticky="ew")
        ctk.CTkButton(
            cmd_row,
            text="Komutu Önizle",
            width=120,
            fg_color="#262626",
            hover_color="#3d3d3d",
            command=self.update_preview,
        ).pack(side="left", padx=(4, 8))
        self.cmd_label = ctk.CTkEntry(cmd_row)
        self.cmd_label.pack(side="left", fill="x", expand=True, padx=(0, 4))

        btn_row = ctk.CTkFrame(train_frame, fg_color="transparent")
        btn_row.grid(row=5, column=0, columnspan=3, padx=10, pady=(2, 12), sticky="ew")
        self.start_btn = ctk.CTkButton(
            btn_row,
            text="▶ Eğitimi Başlat",
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#f5f5f5",
            hover_color="#d4d4d4",
            text_color="#000000",
            corner_radius=10,
            command=self.start_training,
        )
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(4, 6))
        self.open_runs_btn = ctk.CTkButton(
            btn_row,
            text="runs Klasörünü Aç",
            height=38,
            width=160,
            fg_color="#2b2b2b",
            hover_color="#444444",
            command=self.open_runs_folder,
        )
        self.open_runs_btn.pack(side="left", padx=(6, 4))

        metrics_frame = self._card(parent)
        metrics_frame.pack(fill="x", pady=(0, 8))

        top_m = ctk.CTkFrame(metrics_frame, fg_color="transparent")
        top_m.pack(fill="x", padx=12, pady=(8, 4))

        self.epoch_label = ctk.CTkLabel(
            top_m,
            text="Epoch: 0 / 100",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.epoch_label.pack(side="left")

        self.metric_summary = ctk.CTkLabel(
            top_m,
            text="box_loss: -   |   cls_loss: -   |   dfl_loss: -   |   mAP50: -",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color="#d0d0d0",
        )
        self.metric_summary.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(metrics_frame, height=10)
        self.progress_bar.pack(fill="x", padx=12, pady=(0, 8))
        self.progress_bar.set(0.0)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Dark.Treeview",
            background="#0a0a0a",
            foreground="#e5e7eb",
            fieldbackground="#0a0a0a",
            rowheight=26,
            borderwidth=0,
        )
        style.configure(
            "Dark.Treeview.Heading",
            background="#1c1c1c",
            foreground="#f9fafb",
            relief="flat",
            padding=(0, 5),
        )
        style.map("Dark.Treeview", background=[("selected", "#444444")])

        columns = ("epoch", "box", "cls", "dfl", "precision", "recall", "map50", "map50_95")
        self.epoch_tree = ttk.Treeview(
            metrics_frame,
            columns=columns,
            show="headings",
            height=5,
            style="Dark.Treeview",
        )
        headings = {
            "epoch": "Epoch",
            "box": "box_loss",
            "cls": "cls_loss",
            "dfl": "dfl_loss",
            "precision": "Precision",
            "recall": "Recall",
            "map50": "mAP50",
            "map50_95": "mAP50-95",
        }
        for col, text in headings.items():
            self.epoch_tree.heading(col, text=text)
            self.epoch_tree.column(col, width=95, anchor="center")
        self.epoch_tree.tag_configure("odd", background="#0f0f0f")
        self.epoch_tree.tag_configure("even", background="#0a0a0a")
        self.epoch_tree.pack(fill="x", padx=12, pady=(0, 10))

        log_header = ctk.CTkFrame(parent, fg_color="transparent")
        log_header.pack(fill="x", pady=(2, 2))
        ctk.CTkLabel(
            log_header,
            text="Canlı Konsol Çıktısı",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="left")
        ctk.CTkButton(
            log_header,
            text="Temizle",
            width=70,
            height=24,
            fg_color="#262626",
            command=self.clear_log,
        ).pack(side="right")

        self.log_box = ctk.CTkTextbox(
            parent,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color="#050505",
            text_color="#d4d4d4",
            corner_radius=12,
            border_width=1,
            border_color=CARD_BORDER,
        )
        self.log_box.pack(fill="both", expand=True)

    def _build_test_tab(self, parent: ctk.CTkFrame) -> None:
        tf = self._card(parent)
        tf.pack(fill="x", pady=(0, 10))
        tf.columnconfigure(1, weight=1)
        self._section_title(
            tf, "VİDEO TESTİ & NEGATİF TOPLAMA  (eğitilmiş best.pt + video)", "#cfcfcf"
        )

        ctk.CTkLabel(
            tf, text="Video Modeli (best.pt):", width=155, anchor="w", text_color="#cfcfcf"
        ).grid(row=1, column=0, padx=(14, 6), pady=(6, 0), sticky="w")
        self.video_model_var = ctk.StringVar(value="")
        ctk.CTkEntry(
            tf,
            textvariable=self.video_model_var,
            placeholder_text="Eğitimden çıkan best.pt dosyasını seç (zorunlu)...",
        ).grid(row=1, column=1, padx=6, pady=(6, 0), sticky="ew")
        mbtns = ctk.CTkFrame(tf, fg_color="transparent")
        mbtns.grid(row=1, column=2, columnspan=2, padx=(6, 14), pady=(6, 0), sticky="e")
        ctk.CTkButton(
            mbtns,
            text="Model Seç",
            width=85,
            fg_color="#f5f5f5",
            hover_color="#d4d4d4",
            text_color="#000000",
            command=self.browse_video_model,
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            mbtns,
            text="Son Eğitim best.pt",
            width=130,
            fg_color="#262626",
            hover_color="#3d3d3d",
            command=self.use_last_best,
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            mbtns,
            text="Temizle",
            width=60,
            fg_color="#262626",
            hover_color="#3d3d3d",
            command=self.clear_video_model,
        ).pack(side="left")

        self.video_model_info = ctk.CTkLabel(
            tf, text="", anchor="w", font=ctk.CTkFont(size=12)
        )
        self.video_model_info.grid(
            row=2, column=1, columnspan=3, padx=8, pady=(2, 6), sticky="w"
        )
        self.video_model_var.trace_add("write", self._update_model_info)

        ctk.CTkLabel(tf, text="Giriş Videosu:", width=155, anchor="w").grid(
            row=3, column=0, padx=(14, 6), pady=6, sticky="w"
        )
        self.test_video_var = ctk.StringVar()
        ctk.CTkEntry(
            tf,
            textvariable=self.test_video_var,
            placeholder_text="Test edilecek videoyu seç...",
        ).grid(row=3, column=1, padx=6, pady=6, sticky="ew")
        ctk.CTkButton(
            tf, text="Video Seç", width=95, command=self.browse_test_video
        ).grid(row=3, column=2, padx=(6, 14), pady=6, sticky="e")

        ctk.CTkLabel(tf, text="Test Çıktı Klasörü:", width=155, anchor="w").grid(
            row=4, column=0, padx=(14, 6), pady=6, sticky="w"
        )
        self.test_out_dir_var = ctk.StringVar(
            value=os.path.join(os.getcwd(), "test_ciktilari")
        )
        ctk.CTkEntry(tf, textvariable=self.test_out_dir_var).grid(
            row=4, column=1, padx=6, pady=6, sticky="ew"
        )
        ctk.CTkButton(
            tf, text="Klasör Seç", width=95, command=self.browse_test_out_dir
        ).grid(row=4, column=2, padx=(6, 14), pady=6, sticky="e")

        ctk.CTkLabel(tf, text="Negatif Klasörü:", width=155, anchor="w").grid(
            row=5, column=0, padx=(14, 6), pady=6, sticky="w"
        )
        self.neg_out_dir_var = ctk.StringVar(
            value=os.path.join(os.getcwd(), "hard_negatives")
        )
        ctk.CTkEntry(tf, textvariable=self.neg_out_dir_var).grid(
            row=5, column=1, padx=6, pady=6, sticky="ew"
        )
        nbtns = ctk.CTkFrame(tf, fg_color="transparent")
        nbtns.grid(row=5, column=2, columnspan=2, padx=(6, 14), pady=6, sticky="e")
        ctk.CTkButton(
            nbtns, text="Klasör Seç", width=95, command=self.browse_neg_out_dir
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            nbtns,
            text="Aç",
            width=55,
            fg_color="#262626",
            hover_color="#3d3d3d",
            command=self.open_neg_folder,
        ).pack(side="left")

        opts = ctk.CTkFrame(tf, fg_color="transparent")
        opts.grid(row=6, column=0, columnspan=4, padx=(14, 14), pady=(6, 4), sticky="w")
        self.conf_entry = self._inline_field(opts, 0, "FPS conf:", "0.55")
        self.neg_min_conf_entry = self._inline_field(opts, 2, "Min Conf:", "0.25")
        self.neg_max_conf_entry = self._inline_field(opts, 4, "Max Conf:", "0.85")
        self.neg_cooldown_entry = self._inline_field(opts, 6, "Cooldown (kare):", "30")
        self.neg_preview_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(opts, text="Preview", variable=self.neg_preview_var).grid(
            row=0, column=8, padx=(22, 0), pady=4, sticky="w"
        )

        self.MODE_PURE = "Saf Negatif Video (içinde İHA YOK)"
        self.MODE_CAND = "İHA'lı Video: sadece aday (manuel ayıkla)"
        moderow = ctk.CTkFrame(tf, fg_color="transparent")
        moderow.grid(row=7, column=0, columnspan=4, padx=14, pady=(6, 4), sticky="w")
        ctk.CTkLabel(
            moderow,
            text="Negatif Modu:",
            anchor="w",
            text_color="#cfcfcf",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, padx=(0, 8), pady=2, sticky="w")
        self.neg_mode_var = ctk.StringVar(value=self.MODE_PURE)
        ctk.CTkComboBox(
            moderow,
            variable=self.neg_mode_var,
            width=330,
            values=[self.MODE_PURE, self.MODE_CAND],
            state="readonly",
        ).grid(row=0, column=1, padx=(0, 20), pady=2, sticky="w")
        ctk.CTkLabel(moderow, text="Arka plan her N kare (0=kapalı):", anchor="w").grid(
            row=0, column=2, padx=(0, 6), pady=2, sticky="w"
        )
        self.neg_bg_entry = ctk.CTkEntry(moderow, width=70)
        self.neg_bg_entry.insert(0, "90")
        self.neg_bg_entry.grid(row=0, column=3, pady=2, sticky="w")

        self.neg_enabled_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            tf,
            text="Otomatik Negatif Topla  (Test Videosu başarıyla bitince aynı video/model ile negatif toplamayı otomatik başlat)",
            variable=self.neg_enabled_var,
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=8, column=0, columnspan=4, padx=14, pady=(6, 6), sticky="w")

        brow = ctk.CTkFrame(tf, fg_color="transparent")
        brow.grid(row=9, column=0, columnspan=4, padx=10, pady=(4, 14), sticky="ew")
        self.test_vid_btn = ctk.CTkButton(
            brow,
            text="Test Videosu Oluştur",
            height=40,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#f5f5f5",
            hover_color="#d4d4d4",
            text_color="#000000",
            command=self.create_test_video,
        )
        self.test_vid_btn.pack(side="left", fill="x", expand=True, padx=(4, 6))
        self.neg_btn = ctk.CTkButton(
            brow,
            text="Negatif Topla",
            height=40,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#f5f5f5",
            hover_color="#d4d4d4",
            text_color="#000000",
            command=self.start_negative_collection,
        )
        self.neg_btn.pack(side="left", fill="x", expand=True, padx=6)
        ctk.CTkButton(
            brow,
            text="Canlı Önizlemede Aç",
            height=40,
            width=165,
            fg_color="#262626",
            hover_color="#3d3d3d",
            command=self._go_and_start_live,
        ).pack(side="left", padx=6)
        ctk.CTkButton(
            brow,
            text="Test Çıktısını Aç",
            height=40,
            width=140,
            fg_color="#262626",
            hover_color="#3d3d3d",
            command=self.open_test_out_folder,
        ).pack(side="left", padx=(6, 4))

        prog_card = self._card(parent)
        prog_card.pack(fill="x", pady=(0, 8))
        p_top = ctk.CTkFrame(prog_card, fg_color="transparent")
        p_top.pack(fill="x", padx=12, pady=(10, 4))
        self.neg_progress_label = ctk.CTkLabel(
            p_top, text="Negatif / Test: Hazır", font=ctk.CTkFont(size=13, weight="bold")
        )
        self.neg_progress_label.pack(side="left")
        self.neg_saved_label = ctk.CTkLabel(
            p_top,
            text="Kaydedilen: 0",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color="#d0d0d0",
        )
        self.neg_saved_label.pack(side="right")
        self.neg_progress_bar = ctk.CTkProgressBar(prog_card, height=10)
        self.neg_progress_bar.pack(fill="x", padx=12, pady=(0, 12))
        self.neg_progress_bar.set(0.0)

        info_card = self._card(parent)
        info_card.pack(fill="both", expand=True)
        ctk.CTkLabel(
            info_card,
            text="▍ HIZLI REHBER",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(12, 4))
        ctk.CTkLabel(
            info_card,
            text=(
                "• Saf Negatif Video: Videoda HİÇ İHA yoksa seç. Modelin her tespiti images/ (ham .jpg) + labels/ (boş .txt) kaydedilir.\n"
                "• İHA'lı Video (Aday): Sadece adaylar/images/ içine kaydeder, ASLA boş .txt yazmaz. Elle ayıklamak için previews/ klasörüne bak.\n"
                "• Canlı Önizleme sekmesinden seçili best.pt ve videoyu anlık YOLO kutularıyla izleyebilirsin."
            ),
            text_color=MUTED_TEXT,
            justify="left",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", padx=14, pady=(0, 14))

    def _build_live_tab(self, parent: ctk.CTkFrame) -> None:
        ctrl = self._card(parent)
        ctrl.pack(fill="x", pady=(0, 8))

        row = ctk.CTkFrame(ctrl, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=10)

        self.live_start_btn = ctk.CTkButton(
            row,
            text="▶ Canlı Testi Başlat",
            height=36,
            width=170,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#f5f5f5",
            hover_color="#d4d4d4",
            text_color="#000000",
            command=self.start_live_preview,
        )
        self.live_start_btn.pack(side="left", padx=(0, 8))

        self.live_stop_btn = ctk.CTkButton(
            row,
            text="■ Canlıyı Durdur",
            height=36,
            width=140,
            fg_color="#2b2b2b",
            hover_color="#444444",
            state="disabled",
            command=self.stop_live_preview,
        )
        self.live_stop_btn.pack(side="left", padx=(0, 16))

        ctk.CTkLabel(row, text="Canlı conf:").pack(side="left", padx=(0, 6))
        self.live_conf_entry = ctk.CTkEntry(row, width=65)
        self.live_conf_entry.insert(0, "0.35")
        self.live_conf_entry.pack(side="left", padx=(0, 16))

        self.live_status_label = ctk.CTkLabel(
            row,
            text="FPS: -  |  Kare: -  |  Tespit: -",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color="#d0d0d0",
        )
        self.live_status_label.pack(side="right")

        canvas_card = self._card(parent)
        canvas_card.pack(fill="both", expand=True)

        self.live_image_label = ctk.CTkLabel(
            canvas_card,
            text=(
                "Canlı görüntü burada gösterilecek.\n\n"
                "1) 'Video Testi & Negatif' sekmesinden best.pt ve Giriş Videosu seç.\n"
                "2) '▶ Canlı Testi Başlat' butonuna bas.\n"
                "(Negatif toplarken de kaydedilen son kutulu kare otomatik buraya düşer.)"
            ),
            text_color=MUTED_TEXT,
            font=ctk.CTkFont(size=13),
        )
        self.live_image_label.pack(fill="both", expand=True, padx=10, pady=10)

    def _go_and_start_live(self) -> None:
        self.show_tab("live")
        self.start_live_preview()

    def start_live_preview(self) -> None:
        if self._live_running:
            return
        video_path = self.test_video_var.get().strip()
        if not video_path or not os.path.isfile(video_path):
            messagebox.showwarning(
                "Eksik Video", "Önce 'Video Testi & Negatif' sekmesinden giriş videosu seç."
            )
            return
        model_path = self._resolve_video_model()
        if model_path is None:
            return
        try:
            conf = float(self.live_conf_entry.get().strip() or "0.35")
        except ValueError:
            messagebox.showwarning("Geçersiz Değer", "Canlı conf sayı olmalı.")
            return
        try:
            imgsz = int(self.imgsz_var.get().strip() or "768")
        except ValueError:
            imgsz = 768

        self._live_running = True
        self._live_stop_event.clear()
        self.live_start_btn.configure(state="disabled")
        self.live_stop_btn.configure(state="normal")
        self.live_image_label.configure(text="Model ve video yükleniyor...")

        threading.Thread(
            target=self._live_worker,
            args=(model_path, video_path, imgsz, conf),
            daemon=True,
        ).start()

    def stop_live_preview(self) -> None:
        self._live_stop_event.set()
        self.live_stop_btn.configure(state="disabled")

    def _live_worker(self, model_path: str, video_path: str, imgsz: int, conf: float) -> None:
        import time
        try:
            import cv2
            from PIL import Image
            from ultralytics import YOLO
        except Exception as exc:
            self.after(0, self._live_finish, f"Paket hatası: {exc}")
            return

        try:
            model = YOLO(model_path)
        except Exception as exc:
            self.after(0, self._live_finish, f"Model yüklenemedi: {exc}")
            return

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            self.after(0, self._live_finish, f"Video açılamadı: {video_path}")
            return

        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        idx = 0
        t_prev = time.time()

        while not self._live_stop_event.is_set():
            ok, frame = cap.read()
            if not ok:
                break
            idx += 1
            res = model(frame, imgsz=imgsz, conf=conf, verbose=False)[0]
            plotted = res.plot()
            n_det = 0 if res.boxes is None else len(res.boxes)

            now = time.time()
            fps = 1.0 / max(1e-6, now - t_prev)
            t_prev = now

            rgb = cv2.cvtColor(plotted, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            self.after(0, self._update_live_frame, pil_img, fps, idx, total, n_det)

        cap.release()
        self.after(
            0,
            self._live_finish,
            "Canlı önizleme bitti." if not self._live_stop_event.is_set() else "Canlı önizleme durduruldu.",
        )

    def _update_live_frame(self, pil_img: object, fps: float, idx: int, total: int, n_det: int) -> None:
        try:
            max_w = max(480, self.live_image_label.winfo_width() - 16)
            max_h = max(320, self.live_image_label.winfo_height() - 16)
            w, h = pil_img.size  # type: ignore[attr-defined]
            scale = min(max_w / w, max_h / h)
            new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=new_size)  # type: ignore[arg-type]
            self._current_ctk_img = ctk_img
            self.live_image_label.configure(image=ctk_img, text="")
            tot_txt = str(total) if total > 0 else "?"
            self.live_status_label.configure(
                text=f"FPS: {fps:.1f}  |  Kare: {idx}/{tot_txt}  |  Tespit: {n_det}"
            )
        except Exception:
            pass

    def _show_preview_file(self, path: str) -> None:
        if self._live_running or not os.path.isfile(path):
            return
        try:
            from PIL import Image
            pil_img = Image.open(path).convert("RGB")
            max_w = max(480, self.live_image_label.winfo_width() - 16)
            max_h = max(320, self.live_image_label.winfo_height() - 16)
            w, h = pil_img.size
            scale = min(max_w / w, max_h / h)
            new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
            ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=new_size)
            self._current_ctk_img = ctk_img
            self.live_image_label.configure(image=ctk_img, text="")
            self.live_status_label.configure(text=f"Son negatif önizleme: {os.path.basename(path)}")
        except Exception:
            pass

    def _live_finish(self, msg: str) -> None:
        self._live_running = False
        self.live_start_btn.configure(state="normal")
        self.live_stop_btn.configure(state="disabled")
        self.live_status_label.configure(text=msg)

    def _add_param(
        self, parent: ctk.CTkFrame, row: int, col: int, label: str, default: str, width: int = 140
    ) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, anchor="w").grid(
            row=row, column=col, padx=(14 if col == 0 else 16, 4), pady=6, sticky="w"
        )
        entry = ctk.CTkEntry(parent, width=width)
        entry.insert(0, default)
        entry.grid(row=row, column=col + 1, padx=4, pady=6, sticky="w")
        return entry

    def _inline_field(
        self, parent: ctk.CTkFrame, col: int, label: str, default: str, width: int = 70
    ) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, anchor="w").grid(
            row=0, column=col, padx=(0 if col == 0 else 20, 6), pady=4, sticky="w"
        )
        entry = ctk.CTkEntry(parent, width=width)
        entry.insert(0, default)
        entry.grid(row=0, column=col + 1, padx=0, pady=4, sticky="w")
        return entry

    @staticmethod
    def _open_folder(path: str) -> None:
        os.makedirs(path, exist_ok=True)
        if sys.platform == "win32":
            startfile = getattr(os, "startfile", None)
            if callable(startfile):
                startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])

    def _update_model_info(self, *_args: object) -> None:
        path = self.video_model_var.get().strip().strip('"')
        if not path:
            self.video_model_info.configure(
                text="⚠ Model seçilmedi: test/negatif için eğitilmiş best.pt seç (temel modele otomatik dönülmez).",
                text_color="#cfcfcf",
            )
        elif os.path.isfile(path):
            size_mb = os.path.getsize(path) / (1024 * 1024)
            self.video_model_info.configure(
                text=f"✔ Kullanılacak model: {os.path.basename(path)}  ({size_mb:.1f} MB)   {os.path.dirname(path)}",
                text_color="#ffffff",
            )
        else:
            self.video_model_info.configure(
                text=f"✖ Dosya bulunamadı: {path}", text_color="#ffffff"
            )

    def _resolve_video_model(self) -> Optional[str]:
        path = self.video_model_var.get().strip().strip('"')
        if not path:
            messagebox.showwarning(
                "Model Seçilmedi",
                "Test ve negatif toplama için eğitilmiş best.pt dosyasını seçmelisin.\n\n"
                "Eğitimdeki temel model (yolo11s.pt vb.) otomatik olarak kullanılmaz.",
            )
            return None
        if not os.path.isfile(path):
            messagebox.showerror("Model Bulunamadı", f"Seçilen model dosyası yok:\n{path}")
            return None
        if not path.lower().endswith(".pt"):
            messagebox.showerror("Geçersiz Model", "Model dosyası .pt uzantılı olmalı.")
            return None
        if os.path.basename(path).lower() in STOCK_MODELS:
            if not messagebox.askyesno(
                "Hazır Model Seçili",
                f"'{os.path.basename(path)}' eğitilmiş best.pt değil, hazır (COCO) bir model gibi görünüyor.\n\n"
                "Yine de devam edilsin mi?",
            ):
                return None
        return os.path.abspath(path)

    def _read_neg_params(self) -> Optional[tuple[float, float, int]]:
        try:
            min_conf = float(self.neg_min_conf_entry.get().strip() or "0.25")
            max_conf = float(self.neg_max_conf_entry.get().strip() or "0.85")
            cooldown = int(self.neg_cooldown_entry.get().strip() or "30")
        except ValueError:
            messagebox.showwarning(
                "Geçersiz Değer", "Min Conf / Max Conf sayı, Cooldown tam sayı olmalı."
            )
            return None
        if not (0.0 <= min_conf < max_conf <= 1.0):
            messagebox.showwarning(
                "Geçersiz Aralık", "0 ≤ Min Conf < Max Conf ≤ 1 olmalı."
            )
            return None
        if cooldown < 1:
            messagebox.showwarning("Geçersiz Cooldown", "Cooldown en az 1 olmalı.")
            return None
        return min_conf, max_conf, cooldown

    def browse_data(self) -> None:
        path = filedialog.askopenfilename(
            title="data.yaml Seç",
            filetypes=[("YAML Dosyaları", "*.yaml *.yml"), ("Tüm Dosyalar", "*.*")],
        )
        if path:
            self.data_entry.delete(0, tk.END)
            self.data_entry.insert(0, path)
            self.update_preview()

    def browse_model(self) -> None:
        path = filedialog.askopenfilename(
            title="Eğitim İçin Temel Model Seç",
            filetypes=[("PyTorch Modeli", "*.pt"), ("Tüm Dosyalar", "*.*")],
        )
        if path:
            self.model_var.set(path)
            self.update_preview()

    def browse_video_model(self) -> None:
        path = filedialog.askopenfilename(
            title="Video / Negatif İçin Eğitilmiş Modeli Seç (best.pt)",
            filetypes=[("PyTorch Modeli", "*.pt"), ("Tüm Dosyalar", "*.*")],
        )
        if path:
            self.video_model_var.set(path)

    def clear_video_model(self) -> None:
        self.video_model_var.set("")

    def use_last_best(self) -> None:
        if not self.last_run_dir:
            messagebox.showinfo(
                "Son Eğitim Yok",
                "Bu oturumda tamamlanmış bir eğitim bulunamadı. best.pt'yi 'Model Seç' ile elle seç.",
            )
            return
        best = os.path.join(self.last_run_dir, "weights", "best.pt")
        if not os.path.isfile(best):
            messagebox.showwarning(
                "best.pt Yok", f"Son eğitimde best.pt bulunamadı:\n{best}"
            )
            return
        self.video_model_var.set(best)

    def browse_test_video(self) -> None:
        path = filedialog.askopenfilename(
            title="Test Videosu Seç",
            filetypes=[
                ("Video Dosyaları", "*.mp4 *.avi *.mov *.mkv *.wmv"),
                ("Tüm Dosyalar", "*.*"),
            ],
        )
        if path:
            self.test_video_var.set(path)

    def browse_test_out_dir(self) -> None:
        folder = filedialog.askdirectory(title="Çıktı Klasörünü Seç")
        if folder:
            self.test_out_dir_var.set(folder)

    def browse_neg_out_dir(self) -> None:
        folder = filedialog.askdirectory(title="Negatif Çıktı Klasörünü Seç")
        if folder:
            self.neg_out_dir_var.set(folder)

    def open_neg_folder(self) -> None:
        self._open_folder(
            self.neg_out_dir_var.get().strip() or os.path.join(os.getcwd(), "hard_negatives")
        )

    def open_test_out_folder(self) -> None:
        self._open_folder(
            self.test_out_dir_var.get().strip() or os.path.join(os.getcwd(), "test_ciktilari")
        )

    def open_runs_folder(self) -> None:
        self._open_folder(os.path.join(os.getcwd(), "runs", "detect"))

    def build_command(self) -> list[str]:
        data_path = self.data_entry.get().strip() or "data.yaml"
        model_path = self.model_var.get().strip() or "yolo11s.pt"
        name = self.name_entry.get().strip() or "KADRONE_RUN"
        imgsz = self.imgsz_var.get().strip() or "768"
        epochs = self.epochs_entry.get().strip() or "100"
        batch = self.batch_entry.get().strip() or "16"
        patience = self.patience_entry.get().strip() or "20"
        close_mosaic = self.mosaic_entry.get().strip() or "10"
        device = self.device_entry.get().strip() or "0"
        workers = self.workers_entry.get().strip() or "4"

        cmd = [
            sys.executable,
            "-c",
            "from ultralytics.cfg import entrypoint; entrypoint()",
            "detect",
            "train",
            f"model={model_path}",
            f"data={data_path}",
            f"imgsz={imgsz}",
            f"epochs={epochs}",
            f"batch={batch}",
            f"device={device}",
            f"workers={workers}",
            f"patience={patience}",
            f"close_mosaic={close_mosaic}",
            f"name={name}",
        ]
        if self.cache_var.get():
            cmd.append("cache=ram")
        return cmd

    def update_preview(self) -> None:
        cmd = self.build_command()
        pretty = " ".join(f'"{c}"' if " " in c else c for c in cmd)
        self.cmd_label.delete(0, tk.END)
        self.cmd_label.insert(0, pretty)

    def reset_metrics(self) -> None:
        try:
            self.total_epochs = max(1, int(self.epochs_entry.get().strip() or "100"))
        except ValueError:
            self.total_epochs = 100
        self.current_epoch = 0
        self.last_losses = ("-", "-", "-")
        self.epoch_label.configure(text=f"Epoch: 0 / {self.total_epochs}")
        self.metric_summary.configure(
            text="box_loss: -   |   cls_loss: -   |   dfl_loss: -   |   mAP50: -"
        )
        self.progress_bar.set(0.0)
        for row_id in self.epoch_tree.get_children():
            self.epoch_tree.delete(row_id)

    def reset_video_progress(self, title: str) -> None:
        self.neg_progress_label.configure(text=f"{title}: Kare 0 / ?")
        self.neg_saved_label.configure(text="Kaydedilen: 0")
        self.neg_progress_bar.set(0.0)

    def handle_line(self, line: str) -> None:
        cleaned_raw = ANSI_ESCAPE_RE.sub("", line)
        last_segment = cleaned_raw.rstrip("\r\n").split("\r")[-1]
        self.append_log(last_segment + "\n")

        clean = last_segment.strip()
        if not clean:
            return

        m = SAVE_DIR_RE.search(clean)
        if m and self.current_task == "train":
            self.last_run_dir = os.path.abspath(m.group(1).strip())

        if self.current_task == "train":
            self._parse_train_line(clean)
        elif self.current_task == "neg":
            self._parse_neg_line(clean)

    def _parse_train_line(self, clean: str) -> None:
        ep_match = EPOCH_LINE_RE.match(clean)
        if ep_match:
            cur = int(ep_match.group(1))
            tot = int(ep_match.group(2))
            box_l, cls_l, dfl_l = ep_match.group(3), ep_match.group(4), ep_match.group(5)
            self.current_epoch = cur
            self.total_epochs = max(1, tot)
            self.last_losses = (box_l, cls_l, dfl_l)

            self.epoch_label.configure(text=f"Epoch: {cur} / {tot}")
            self.progress_bar.set(min(1.0, cur / tot))
            self.metric_summary.configure(
                text=f"box_loss: {box_l}   |   cls_loss: {cls_l}   |   dfl_loss: {dfl_l}   |   mAP50: -"
            )

            row_id = f"ep_{cur}"
            vals = (f"{cur}/{tot}", box_l, cls_l, dfl_l, "-", "-", "-", "-")
            if self.epoch_tree.exists(row_id):
                self.epoch_tree.item(row_id, values=vals)
            else:
                self.epoch_tree.insert(
                    "", "end", iid=row_id, values=vals,
                    tags=("odd" if cur % 2 else "even",),
                )
                self.epoch_tree.yview_moveto(1.0)
            return

        val_match = VAL_LINE_RE.match(clean)
        if val_match and self.current_epoch > 0:
            prec, rec, map50, map50_95 = (
                val_match.group(1),
                val_match.group(2),
                val_match.group(3),
                val_match.group(4),
            )
            box_l, cls_l, dfl_l = self.last_losses
            self.metric_summary.configure(
                text=f"box_loss: {box_l}   |   cls_loss: {cls_l}   |   dfl_loss: {dfl_l}   |   mAP50: {map50}"
            )
            row_id = f"ep_{self.current_epoch}"
            vals = (
                f"{self.current_epoch}/{self.total_epochs}",
                box_l,
                cls_l,
                dfl_l,
                prec,
                rec,
                map50,
                map50_95,
            )
            if self.epoch_tree.exists(row_id):
                self.epoch_tree.item(row_id, values=vals)

    def _parse_neg_line(self, clean: str) -> None:
        pvm = NEG_PREVIEW_RE.match(clean)
        if pvm:
            self._show_preview_file(pvm.group(1).strip())
            return
        pm = NEG_PROGRESS_RE.match(clean)
        if pm:
            cur, tot, saved = int(pm.group(1)), int(pm.group(2)), int(pm.group(3))
            tot_txt = str(tot) if tot > 0 else "?"
            self.neg_progress_label.configure(text=f"Negatif: Kare {cur} / {tot_txt}")
            self.neg_saved_label.configure(text=f"Kaydedilen: {saved}")
            if tot > 0:
                self.neg_progress_bar.set(min(1.0, cur / tot))
            return
        sm = NEG_SAVED_RE.match(clean)
        if sm:
            self.neg_saved_label.configure(text=f"Kaydedilen: {sm.group(1)}")

    def append_log(self, text: str) -> None:
        self.log_box.insert(tk.END, text)
        self.log_box.see(tk.END)

    def clear_log(self) -> None:
        self.log_box.delete("1.0", tk.END)

    def _set_busy(self, task: str, status_text: str, color: str) -> None:
        self.is_training = True
        self.current_task = task
        self._stop_requested = False
        self.start_btn.configure(state="disabled")
        self.test_vid_btn.configure(state="disabled")
        self.neg_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_badge.configure(text=status_text, text_color=color)

    def _busy_warning(self) -> bool:
        if self.is_training:
            messagebox.showwarning(
                "İşlem Devam Ediyor",
                "Yeni işleme başlamadan önce mevcut işlemin bitmesini veya durmasını bekle.",
            )
            return True
        return False

    def start_training(self) -> None:
        if self._busy_warning():
            return
        data_path = self.data_entry.get().strip()
        if not data_path or not os.path.exists(data_path):
            messagebox.showwarning(
                "Eksik Dosya", "Lütfen geçerli bir data.yaml dosyası seç."
            )
            return

        cmd = self.build_command()
        self.update_preview()
        self.clear_log()
        self.reset_metrics()
        self.last_run_dir = None
        self.append_log(f"> Eğitim başlatılıyor: {' '.join(cmd)}\n\n")
        self._set_busy("train", "● Eğitimde...", "#d0d0d0")
        self.show_tab("train")

        threading.Thread(
            target=self._run_process, args=(cmd, self._after_training), daemon=True
        ).start()

    def _after_training(self) -> None:
        if not self.last_run_dir:
            return
        best = os.path.join(self.last_run_dir, "weights", "best.pt")
        if os.path.isfile(best):
            self.append_log(
                f"\n★ best.pt hazır: {best}\n"
                "  'Video Testi & Negatif' sekmesinde 'Son Eğitim best.pt' butonuyla seçebilirsin.\n"
            )

    def create_test_video(self) -> None:
        if self._busy_warning():
            return
        video_path = self.test_video_var.get().strip()
        if not video_path or not os.path.isfile(video_path):
            messagebox.showwarning("Eksik Video", "Lütfen geçerli bir giriş videosu seç.")
            return
        out_dir = self.test_out_dir_var.get().strip()
        if not out_dir:
            messagebox.showwarning("Eksik Klasör", "Lütfen test çıktı klasörü seç.")
            return
        model_path = self._resolve_video_model()
        if model_path is None:
            return
        conf = self.conf_entry.get().strip() or "0.35"
        try:
            float(conf)
        except ValueError:
            messagebox.showwarning("Geçersiz Değer", "FPS conf sayı olmalı.")
            return
        imgsz = self.imgsz_var.get().strip() or "768"
        script_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "fps_live.py"
        )
        if not os.path.isfile(script_path):
            messagebox.showerror(
                "Dosya Bulunamadı", f"fps_live.py bulunamadı:\n{script_path}"
            )
            return

        os.makedirs(out_dir, exist_ok=True)
        cmd = [
            sys.executable,
            script_path,
            "--model",
            model_path,
            "--source",
            video_path,
            "--output",
            out_dir,
            "--imgsz",
            imgsz,
            "--conf",
            conf,
        ]

        chain_neg = self.neg_enabled_var.get()
        self.clear_log()
        self.append_log(
            "> FPS / Video Testi başlatılıyor:\n"
            f"  Model : {model_path}\n"
            f"  Video : {video_path}\n"
            f"  Çıktı : {out_dir}\n"
            f"  conf  : {conf}\n"
            f"  Otomatik negatif: {'AÇIK' if chain_neg else 'kapalı'}\n\n"
        )
        self.reset_video_progress("Test")
        self._set_busy("test", "● FPS Testi...", "#d0d0d0")

        next_step: Optional[Callable[[], None]] = None
        if chain_neg:
            next_step = lambda: self.start_negative_collection(chained=True)

        threading.Thread(
            target=self._run_process, args=(cmd, next_step), daemon=True
        ).start()

    def start_negative_collection(self, chained: bool = False) -> None:
        if self._busy_warning():
            return
        video_path = self.test_video_var.get().strip()
        if not video_path or not os.path.isfile(video_path):
            messagebox.showwarning(
                "Eksik Video", "Negatif toplamak için önce Giriş Videosu seç."
            )
            return
        model_path = self._resolve_video_model()
        if model_path is None:
            return
        params = self._read_neg_params()
        if params is None:
            return
        min_conf, max_conf, cooldown = params

        mode = "pure" if self.neg_mode_var.get() == self.MODE_PURE else "cand"
        try:
            bg_every = int(self.neg_bg_entry.get().strip() or "0")
            if bg_every < 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Geçersiz Değer", "Arka plan aralığı 0 veya pozitif tam sayı olmalı.")
            return
        if mode == "pure":
            if not messagebox.askyesno(
                "Saf Negatif Onayı",
                "Bu modda videodaki HER tespit yanlış alarm sayılır ve boş etiketle kaydedilir.\n\n"
                "Videoda gerçekten HİÇ İHA yok mu?\n"
                "(İHA varsa 'Hayır' de ve 'İHA'lı Video: sadece aday' modunu seç.)",
            ):
                return

        out_dir = self.neg_out_dir_var.get().strip() or os.path.join(
            os.getcwd(), "hard_negatives"
        )
        out_dir = os.path.abspath(out_dir)
        try:
            os.makedirs(out_dir, exist_ok=True)
        except OSError as e:
            messagebox.showerror("Klasör Hatası", f"Negatif klasörü oluşturulamadı:\n{e}")
            return
        try:
            imgsz = int(self.imgsz_var.get().strip() or "768")
        except ValueError:
            messagebox.showwarning("Geçersiz Değer", "imgsz tam sayı olmalı.")
            return
        preview = "1" if self.neg_preview_var.get() else "0"

        script_path = os.path.join(tempfile.gettempdir(), "kadrone_neg_collector.py")
        try:
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(NEG_COLLECTOR_CODE)
        except OSError as e:
            messagebox.showerror("Dosya Hatası", f"Toplayıcı betik yazılamadı:\n{e}")
            return

        cmd = [
            sys.executable,
            script_path,
            video_path,
            model_path,
            out_dir,
            str(min_conf),
            str(max_conf),
            str(cooldown),
            str(imgsz),
            preview,
            mode,
            str(bg_every),
        ]

        header = (
            "> Otomatik Negatif Toplama başlatılıyor:\n"
            f"  Model    : {model_path}\n"
            f"  Video    : {video_path}\n"
            f"  Çıktı    : {out_dir}\n"
            f"  Conf     : {min_conf} - {max_conf}\n"
            f"  Cooldown : {cooldown} kare\n"
            f"  Preview  : {'evet' if preview == '1' else 'hayır'}\n"
            f"  Mod      : {'SAF NEGATİF' if mode == 'pure' else 'ADAY'}\n\n"
        )
        if chained:
            self.append_log("\n" + "=" * 60 + "\n" + header)
        else:
            self.clear_log()
            self.append_log(header)
        self.reset_video_progress("Negatif")
        self._set_busy("neg", "● Negatif Topluyor...", "#f5f5f5")

        threading.Thread(
            target=self._run_process,
            args=(cmd, lambda: self._after_negative(out_dir, mode)),
            daemon=True,
        ).start()

    def _after_negative(self, out_dir: str, mode: str) -> None:
        if mode == "pure":
            self.append_log(f"\n★ Negatifler: {out_dir}\n")
        else:
            self.append_log(f"\n★ Adaylar: {os.path.join(out_dir, 'adaylar')}\n")

    def _run_process(
        self, cmd: list[str], on_success: Optional[Callable[[], None]] = None
    ) -> None:
        try:
            creationflags = (
                subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"
            env["PYTHONUNBUFFERED"] = "1"
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
                env=env,
            )
            self.process = proc

            if proc.stdout is not None:
                for line in proc.stdout:
                    self.after(0, self.handle_line, line)

            proc.wait()
            code = proc.returncode
            if code == 0:
                self.after(
                    0,
                    self._finish_ui,
                    "● Tamamlandı",
                    "#ffffff",
                    "\n✔ İşlem tamamlandı.\n",
                    on_success,
                )
            else:
                self.after(
                    0,
                    self._finish_ui,
                    f"● Durdu (kod {code})",
                    "#ffffff",
                    f"\n✖ Süreç sonlandı (kod {code}).\n",
                    None,
                )
        except FileNotFoundError:
            self.after(
                0,
                self._finish_ui,
                "● Hata",
                "#ffffff",
                "\n✖ Python/Ultralytics bulunamadı.\n",
                None,
            )
        except Exception as e:
            self.after(
                0, self._finish_ui, "● Hata", "#ffffff", f"\n✖ Hata: {e}\n", None
            )

    def _finish_ui(
        self,
        status_text: str,
        color: str,
        log_msg: str,
        next_step: Optional[Callable[[], None]] = None,
    ) -> None:
        finished_task = self.current_task
        self.is_training = False
        self.process = None
        self.current_task = None
        self.start_btn.configure(state="normal")
        self.test_vid_btn.configure(state="normal")
        self.neg_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.status_badge.configure(text=status_text, text_color=color)
        self.append_log(log_msg)

        if self._stop_requested:
            self.status_badge.configure(text="● Durduruldu", text_color="#bdbdbd")
            return
        if next_step is not None:
            self.after(200, next_step)
        elif finished_task is None:
            return

    def stop_training(self) -> None:
        if self.process is not None and self.is_training:
            self._stop_requested = True
            self.process.terminate()
            self.append_log("\n■ Kullanıcı tarafından durdurma istendi...\n")

    def on_close(self) -> None:
        self._live_stop_event.set()
        if self.process is not None and self.is_training:
            if messagebox.askyesno("Çıkış", "İşlem devam ediyor. Durdurup çıkılsın mı?"):
                self._stop_requested = True
                self.process.terminate()
                self.destroy()
        else:
            self.destroy()


if __name__ == "__main__":
    app = YoloTrainerApp()
    app.mainloop()