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


BG_COLOR = "#0e1014"
SIDEBAR_COLOR = "#14171d"
CARD_COLOR = "#171a21"
CARD_BORDER = "#252a34"
FIELD_COLOR = "#0f1216"
SOFT_COLOR = "#222732"
SOFT_HOVER = "#2d3341"
TEXT_COLOR = "#e8eaf0"
MUTED_TEXT = "#8b93a5"
ACCENT = "#ff8a3d"
ACCENT_HOVER = "#ff9e5e"
ACCENT_TEXT = "#1a0d02"
OK_COLOR = "#4ade80"
WARN_COLOR = "#fbbf24"
ERR_COLOR = "#f87171"
UI_FONT = "Segoe UI" if sys.platform == "win32" else None
MONO_FONT = "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"


def _app_theme() -> str:
    """customtkinter'in 'blue' temasini uygulama renklerine cevirip gecici dosyaya yazar."""
    colors = {
        "CTk": {"fg_color": BG_COLOR},
        "CTkToplevel": {"fg_color": BG_COLOR},
        "CTkFrame": {"fg_color": CARD_COLOR, "top_fg_color": CARD_COLOR,
                     "border_color": CARD_BORDER, "corner_radius": 12},
        "CTkButton": {"fg_color": SOFT_COLOR, "hover_color": SOFT_HOVER,
                      "text_color": TEXT_COLOR, "text_color_disabled": "#5b6272",
                      "corner_radius": 8},
        "CTkCheckBox": {"fg_color": ACCENT, "hover_color": ACCENT_HOVER,
                        "border_color": "#4a5263", "checkmark_color": ACCENT_TEXT,
                        "text_color": TEXT_COLOR},
        "CTkSwitch": {"progress_color": ACCENT, "fg_color": "#353b49",
                      "button_color": TEXT_COLOR, "text_color": TEXT_COLOR},
        "CTkEntry": {"fg_color": FIELD_COLOR, "border_color": CARD_BORDER,
                     "text_color": TEXT_COLOR, "placeholder_text_color": "#646c7e",
                     "corner_radius": 8, "border_width": 1},
        "CTkComboBox": {"fg_color": FIELD_COLOR, "border_color": CARD_BORDER,
                        "button_color": CARD_BORDER, "button_hover_color": SOFT_HOVER,
                        "text_color": TEXT_COLOR, "corner_radius": 8, "border_width": 1},
        "CTkProgressBar": {"fg_color": SOFT_COLOR, "progress_color": ACCENT},
        "CTkTextbox": {"fg_color": FIELD_COLOR, "border_color": CARD_BORDER,
                       "text_color": "#cdd2dd"},
        "CTkScrollbar": {"button_color": "#2f3542", "button_hover_color": "#434b5c"},
        "CTkLabel": {"text_color": TEXT_COLOR},
        "DropdownMenu": {"fg_color": CARD_COLOR, "hover_color": SOFT_HOVER,
                         "text_color": TEXT_COLOR},
    }
    try:
        base = os.path.join(os.path.dirname(ctk.__file__), "assets", "themes", "blue.json")
        with open(base, encoding="utf-8") as f:
            theme = json.load(f)
        for widget, values in colors.items():
            if widget in theme:
                theme[widget].update(values)
        if UI_FONT and "CTkFont" in theme:
            theme["CTkFont"]["Windows"]["family"] = UI_FONT
        path = os.path.join(tempfile.gettempdir(), "kadrone_ui_theme.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(theme, f)
        return path
    except Exception:
        return "blue"


ctk.set_default_color_theme(_app_theme())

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


def _read_gpu() -> Optional[list[tuple[int, str, str, str, str]]]:
    """nvidia-smi ile her ekran karti icin (sicaklik, kullanim, vram, vram_toplam, no) okur."""
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,index",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if out.returncode != 0:
            return None
        gpus = []
        for line in out.stdout.strip().splitlines():
            temp, util, used, total, index = [v.strip() for v in line.split(",")]
            gpus.append((int(temp), util, used, total, index))
        return gpus or None
    except Exception:
        return None


def _read_ram() -> Optional[tuple[float, float]]:
    """Sistem RAM'i (kullanilan_gb, toplam_gb). psutil yoksa Windows/Linux yedegi kullanilir."""
    gb = 1024 ** 3
    try:
        import psutil

        mem = psutil.virtual_memory()
        return (mem.total - mem.available) / gb, mem.total / gb
    except Exception:
        pass
    try:
        if os.name == "nt":
            import ctypes

            class MemStatus(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong)
                    for n in ("total", "avail", "tp", "ap", "tv", "av", "ext")
                ]

            st = MemStatus()
            st.length = ctypes.sizeof(st)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return None
            return (st.total - st.avail) / gb, st.total / gb
        with open("/proc/meminfo", encoding="utf-8") as f:
            info = {k: int(v.split()[0]) * 1024 for k, v in (l.split(":", 1) for l in f)}
        return (info["MemTotal"] - info["MemAvailable"]) / gb, info["MemTotal"] / gb
    except Exception:
        return None


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
SETTINGS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "kadrone_settings.json"
)
SETTING_FIELDS = (
    "data_entry", "model_var", "name_entry", "imgsz_var", "epochs_entry",
    "batch_entry", "patience_entry", "mosaic_entry", "device_entry",
    "workers_entry", "cache_var", "video_model_var", "test_video_var",
    "test_out_dir_var", "neg_out_dir_var", "conf_entry", "neg_min_conf_entry",
    "neg_max_conf_entry", "neg_cooldown_entry", "neg_preview_var",
    "neg_mode_var", "neg_bg_entry", "neg_enabled_var", "live_conf_entry",
)


def _nav_icon(kind: str, color: str) -> object:
    """Menu ikonunu kodla cizer (PIL gerekir)."""
    from PIL import Image, ImageDraw

    s = 8
    im = Image.new("RGBA", (24 * s, 24 * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = 2 * s

    def p(*v: int) -> list[int]:
        return [x * s for x in v]

    def line(*v: int) -> None:
        d.line(p(*v), fill=color, width=w, joint="curve")

    if kind == "train":
        line(13, 3, 6, 13, 12, 13, 11, 21, 18, 11, 12, 11, 13, 3)
    elif kind == "test":
        d.ellipse(p(5, 5, 19, 19), outline=color, width=w)
        for seg in ((12, 2, 12, 7), (12, 17, 12, 22), (2, 12, 7, 12), (17, 12, 22, 12)):
            line(*seg)
    elif kind == "live":
        d.rounded_rectangle(p(3, 5, 21, 19), 3 * s, outline=color, width=w)
        d.polygon(p(10, 9, 10, 15, 15, 12), fill=color)
    elif kind == "chart":
        line(4, 4, 4, 20, 20, 20)
        line(7, 15, 11, 10, 14, 13, 20, 6)
    else:
        d.rounded_rectangle(p(3, 4, 21, 20), 3 * s, outline=color, width=w)
        line(7, 9, 10, 12, 7, 15)
        line(12, 15, 17, 15)
    return im


def _app_mark() -> object:
    """Kendi logo dosyasi yoksa kullanilan drone isareti."""
    from PIL import Image, ImageDraw

    size = 256
    u = size / 40
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, size - 1, size - 1), 10 * u, fill=ACCENT)
    for x, y in ((11, 11), (29, 11), (11, 29), (29, 29)):
        d.line((20 * u, 20 * u, x * u, y * u), fill=ACCENT_TEXT, width=int(3 * u))
        d.ellipse(((x - 5) * u, (y - 5) * u, (x + 5) * u, (y + 5) * u),
                  outline=ACCENT_TEXT, width=int(2.5 * u))
    d.ellipse((15 * u, 15 * u, 25 * u, 25 * u), fill=ACCENT_TEXT)
    return im


def check_dataset(yaml_path: str) -> str:
    """data.yaml'daki train/val/test setlerini tarar, Turkce rapor dondurur."""
    import hashlib

    import yaml

    with open(yaml_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    yaml_dir = os.path.dirname(os.path.abspath(yaml_path))
    root = os.path.normpath(os.path.join(yaml_dir, str(cfg.get("path") or "")))
    if not os.path.isdir(root):
        root = yaml_dir
    names = cfg.get("names") or []
    if isinstance(names, list):
        names = dict(enumerate(names))
    nc = len(names) or int(cfg.get("nc") or 0)

    def resolve(entry: str) -> str:
        path = os.path.normpath(os.path.join(root, entry))
        if not os.path.exists(path) and entry.startswith("../"):
            path = os.path.normpath(os.path.join(root, entry[3:]))
        return path

    def list_images(entry: str) -> list[str]:
        path = resolve(entry)
        if os.path.isdir(path):
            return sorted(
                os.path.join(d, n)
                for d, _, files in os.walk(path)
                for n in files
                if os.path.splitext(n)[1].lower() in IMAGE_EXTS
            )
        if os.path.isfile(path) and path.endswith(".txt"):
            base = os.path.dirname(path)
            with open(path, encoding="utf-8") as f:
                return [os.path.normpath(os.path.join(base, l.strip())) for l in f if l.strip()]
        return []

    out = [f"=== VERİ SETİ KONTROLÜ: {yaml_path} ==="]
    hashes: dict[str, dict[str, str]] = {}
    problems = 0
    for split in ("train", "val", "test"):
        entry = cfg.get(split)
        if not entry:
            if split != "test":
                out.append(f"\n✖ '{split}' yolu data.yaml'da yok.")
                problems += 1
            continue
        entries = entry if isinstance(entry, list) else [entry]
        images = [img for e in entries for img in list_images(str(e))]
        if not images:
            out.append(f"\n✖ {split}: resim bulunamadı ({entry})")
            problems += 1
            continue

        missing, empty, unreadable = [], 0, []
        bad: list[str] = []
        counts: dict[int, int] = {}
        hashes[split] = {}
        for img in images:
            try:
                with open(img, "rb") as f:
                    hashes[split][hashlib.md5(f.read()).hexdigest()] = img
            except OSError:
                unreadable.append(img)
                continue
            parts = img.replace("\\", "/").rsplit("/images/", 1)
            label = os.path.splitext("/labels/".join(parts))[0] + ".txt"
            if not os.path.isfile(label):
                missing.append(img)
                continue
            try:
                with open(label, encoding="utf-8-sig") as f:
                    lines = [l.split() for l in f if l.strip()]
            except (OSError, UnicodeDecodeError):
                bad.append(f"{label}: dosya okunamadı")
                continue
            if not lines:
                empty += 1
            for no, vals in enumerate(lines, 1):
                try:
                    cls = int(vals[0])
                    coords = [float(v) for v in vals[1:]]
                except ValueError:
                    bad.append(f"{label} satır {no}: sayı olmayan değer")
                    continue
                # 4 deger: kutu; 6+ cift sayida deger: poligon
                if not (len(coords) == 4 or (len(coords) >= 6 and len(coords) % 2 == 0)):
                    bad.append(f"{label} satır {no}: eksik/fazla değer")
                elif not all(0.0 <= v <= 1.0 for v in coords):
                    bad.append(f"{label} satır {no}: koordinat 0-1 dışında")
                elif len(coords) == 4 and (coords[2] <= 0 or coords[3] <= 0):
                    bad.append(f"{label} satır {no}: genişlik/yükseklik sıfır")
                elif cls < 0 or (nc and cls >= nc):
                    bad.append(f"{label} satır {no}: geçersiz sınıf no {cls}")
                else:
                    counts[cls] = counts.get(cls, 0) + 1

        out.append(f"\n[{split}] {len(images)} resim")
        out.append(f"  Etiket dosyası olmayan: {len(missing)}   Boş etiket (arka plan): {empty}")
        for cls in sorted(set(counts) | set(range(nc))):
            out.append(f"  {names.get(cls, cls)}: {counts.get(cls, 0)} nesne")
        if not counts:
            out.append("  ✖ Hiç geçerli nesne etiketi yok.")
            problems += 1
        for title, items in (
            ("Etiketsiz resim", missing),
            ("Hatalı etiket", bad),
            ("Okunamayan resim", unreadable),
        ):
            if items:
                out.append(f"  ⚠ {title}: {len(items)} (ilk 5)")
                out.extend(f"     {i}" for i in items[:5])
        problems += len(bad) + len(unreadable)

    if "train" in hashes and "val" in hashes:
        same = set(hashes["train"]) & set(hashes["val"])
        if same:
            problems += len(same)
            out.append(f"\n⚠ Aynı resim hem train hem val'de: {len(same)} (ilk 5)")
            out.extend(f"     {hashes['val'][h]}" for h in list(same)[:5])
        else:
            out.append("\n✔ train ve val arasında birebir aynı resim yok.")
    out.append(
        "\n✔ Hata bulunmadı." if not problems else f"\n✖ Düzeltilmesi gereken {problems} sorun var."
    )
    return "\n".join(out) + "\n"


def read_results_csv(path: str) -> dict[int, dict[str, float]]:
    """Ultralytics results.csv dosyasini grafik verisine cevirir."""
    import csv

    columns = {
        "box": "train/box_loss", "cls": "train/cls_loss", "dfl": "train/dfl_loss",
        "map50": "metrics/mAP50(B)", "map": "metrics/mAP50-95(B)",
    }
    history: dict[int, dict[str, float]] = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for raw in csv.DictReader(f):
            row = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
            try:
                epoch = int(float(row["epoch"]))
            except (KeyError, ValueError):
                continue
            values = {}
            for key, column in columns.items():
                try:
                    values[key] = float(row[column])
                except (KeyError, ValueError):
                    pass
            if values:
                history[epoch] = values
    return history


class YoloTrainerApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("KADRONE YOLO Trainer")
        self.geometry("1100x780")
        self.minsize(960, 660)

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
        # CustomTkinter kendi ikonunu gecikmeli atar; bizimki ondan sonra gelmeli
        self.after(300, self._style_window)
        self.lift()
        self.attributes("-topmost", True)
        self.after(200, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def build_ui(self) -> None:
        self.configure(fg_color=BG_COLOR)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        side = ctk.CTkFrame(self, width=224, fg_color=SIDEBAR_COLOR, corner_radius=0)
        side.grid(row=0, column=0, sticky="nsew")
        side.pack_propagate(False)

        head = ctk.CTkFrame(side, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(20, 20))
        self._logo_img = self._load_logo()
        if self._logo_img is not None:
            ctk.CTkLabel(head, image=self._logo_img, text="").pack(side="left")
        names = ctk.CTkFrame(head, fg_color="transparent")
        names.pack(side="left", padx=10)
        ctk.CTkLabel(names, text="KADRONE", font=self._font(17, True), height=20).pack(anchor="w")
        ctk.CTkLabel(
            names, text="YOLO Trainer", text_color=MUTED_TEXT, font=self._font(12), height=16
        ).pack(anchor="w")

        for key, label in (
            ("train", "Eğitim"),
            ("test", "Test & Negatif"),
            ("live", "Önizleme"),
            ("chart", "Grafikler"),
            ("log", "Konsol"),
        ):
            btn = ctk.CTkButton(
                side, text=label, height=38, anchor="w", font=self._font(14),
                fg_color="transparent", command=lambda k=key: self.show_tab(k),
            )
            btn.pack(fill="x", padx=12, pady=2)
            self.nav_buttons[key] = btn
        self.nav_icons: dict[str, tuple[ctk.CTkImage, ctk.CTkImage]] = {}
        try:
            for key, btn in self.nav_buttons.items():
                idle, active = (
                    ctk.CTkImage(im, im, size=(18, 18))
                    for im in (_nav_icon(key, MUTED_TEXT), _nav_icon(key, ACCENT))
                )
                self.nav_icons[key] = (idle, active)
                btn.configure(image=idle, compound="left")
        except ImportError:
            pass  # PIL yoksa menu yalnizca yazi ile calisir

        # alttan yukari: durdur, durum, sistem bilgisi
        self.stop_btn = ctk.CTkButton(
            side, text="■  Durdur", height=36, state="disabled",
            font=self._font(13, True), command=self.stop_training,
        )
        self.stop_btn.pack(side="bottom", fill="x", padx=12, pady=(8, 16))
        self.status_badge = ctk.CTkLabel(
            side, text="● Hazır", text_color=OK_COLOR, anchor="w", font=self._font(13, True)
        )
        self.status_badge.pack(side="bottom", fill="x", padx=20)

        self.sync_btn = ctk.CTkButton(
            side, text="GitHub'a Gönder", height=36, font=self._font(13, True),
            command=self.sync_to_github,
        )
        self.sync_note_entry = ctk.CTkEntry(side, placeholder_text="Commit notu (isteğe bağlı)")
        sysbox = ctk.CTkFrame(side, fg_color=FIELD_COLOR)
        sysbox.pack(side="bottom", fill="x", padx=12, pady=(0, 12))
        self.sync_btn.pack(side="bottom", fill="x", padx=12, pady=(0, 12))
        self.sync_note_entry.pack(side="bottom", fill="x", padx=12, pady=(0, 6))
        sysbox.grid_columnconfigure(1, weight=1)
        self.sys_labels: dict[str, ctk.CTkLabel] = {}
        for row, (key, text) in enumerate(
            (("temp", "Sıcaklık"), ("util", "GPU"), ("vram", "VRAM"), ("ram", "RAM"))
        ):
            pady = (8 if row == 0 else 0, 8 if row == 3 else 0)
            ctk.CTkLabel(
                sysbox, text=text, text_color=MUTED_TEXT, font=self._font(12), height=22
            ).grid(row=row, column=0, padx=(10, 6), pady=pady, sticky="nw")
            value = ctk.CTkLabel(
                sysbox, text="...", font=self._font(12), height=22, justify="right"
            )
            value.grid(row=row, column=1, padx=(0, 10), pady=pady, sticky="e")
            self.sys_labels[key] = value

        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.grid(row=0, column=1, sticky="nsew", padx=(20, 14), pady=14)

        for key in ("train", "test", "live", "chart", "log"):
            self.tabs[key] = ctk.CTkFrame(self.content_area, fg_color="transparent")

        self._build_log_tab(self.tabs["log"])
        self._build_train_tab(self.tabs["train"])
        self._build_test_tab(self.tabs["test"])
        self._build_live_tab(self.tabs["live"])
        self._build_chart_tab(self.tabs["chart"])

        self._start_sys_monitor()
        self._load_settings()
        self.show_tab("train")
        self.update_preview()
        self._update_model_info()
        self._update_mode_hint()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _start_sys_monitor(self) -> None:
        self._sys_data: Optional[tuple] = None
        self._sys_stop = threading.Event()

        def worker() -> None:
            while not self._sys_stop.is_set():
                self._sys_data = (_read_gpu(), _read_ram())
                self._sys_stop.wait(2.0)

        threading.Thread(target=worker, daemon=True).start()
        self._refresh_sys_bar()

    def _refresh_sys_bar(self) -> None:
        if self._sys_data is not None:
            gpus, ram = self._sys_data
            labels = self.sys_labels
            if gpus:
                hottest = max(g[0] for g in gpus)
                color = ERR_COLOR if hottest >= 85 else WARN_COLOR if hottest >= 75 else TEXT_COLOR
                multi = len(gpus) > 1

                def join(fmt: Callable) -> str:
                    return "\n".join((f"#{g[4]}  " if multi else "") + fmt(g) for g in gpus)

                def vram(g: tuple) -> str:
                    try:
                        return f"{float(g[2]) / 1024:.1f} / {float(g[3]) / 1024:.1f} GB"
                    except ValueError:
                        return "-"

                labels["temp"].configure(text=join(lambda g: f"{g[0]} °C"), text_color=color)
                labels["util"].configure(text=join(lambda g: f"%{g[1]}"))
                labels["vram"].configure(text=join(vram))
            else:
                labels["temp"].configure(text="okunamadı", text_color=MUTED_TEXT)
                labels["util"].configure(text="-")
                labels["vram"].configure(text="-")
            if ram:
                labels["ram"].configure(text=f"{ram[0]:.1f} / {ram[1]:.1f} GB")
            else:
                labels["ram"].configure(text="okunamadı")
        self.after(1000, self._refresh_sys_bar)

    def _load_settings(self) -> None:
        try:
            with open(SETTINGS_PATH, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        for key in SETTING_FIELDS:
            field = getattr(self, key, None)
            if field is None or key not in data:
                continue
            try:
                if isinstance(field, ctk.CTkEntry):
                    # bos birakilan kutuda placeholder yazisi korunur
                    if data[key]:
                        field.delete(0, tk.END)
                        field.insert(0, data[key])
                else:
                    field.set(data[key])
            except (tk.TclError, TypeError, ValueError):
                pass

    def _save_settings(self) -> None:
        try:
            data = {
                key: getattr(self, key).get()
                for key in SETTING_FIELDS
                if hasattr(self, key)
            }
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except (OSError, tk.TclError) as exc:
            print(f"Ayarlar kaydedilemedi: {exc}")

    def resume_training(self) -> None:
        if self._busy_warning():
            return
        initial = None
        if self.last_run_dir:
            initial = os.path.join(self.last_run_dir, "weights")
        path = filedialog.askopenfilename(
            title="Yarım Kalan Eğitimin last.pt Dosyasını Seç",
            initialdir=initial if initial and os.path.isdir(initial) else None,
            filetypes=[("PyTorch Modeli", "*.pt")],
        )
        if not path:
            return
        # Diger ayarlar checkpoint'ten okunur
        cmd = [
            sys.executable,
            "-c",
            "from ultralytics.cfg import entrypoint; entrypoint()",
            "detect",
            "train",
            "resume=True",
            f"model={path}",
        ]
        self._launch_training(cmd, "Eğitime devam ediliyor")

    def run_dataset_check(self) -> None:
        path = self.data_entry.get().strip()
        if not path or not os.path.isfile(path):
            messagebox.showwarning("Eksik Dosya", "Lütfen geçerli bir data.yaml dosyası seç.")
            return
        self.check_btn.configure(state="disabled", text="Kontrol ediliyor...")
        self.append_log("\nVeri seti kontrol ediliyor...\n")

        def done(report: str) -> None:
            self.append_log(report)
            win = ctk.CTkToplevel(self)
            win.title("Veri Seti Kontrol Raporu")
            win.geometry("760x520")
            box = ctk.CTkTextbox(win, wrap="word")
            box.pack(fill="both", expand=True, padx=10, pady=10)
            box.insert("1.0", report)
            box.configure(state="disabled")
            # Windows'ta pencere ana pencerenin arkasinda kalmasin
            win.after(250, win.lift)
            self.check_btn.configure(state="normal", text="✓ Veri Kontrol")

        def worker() -> None:
            try:
                report = check_dataset(path)
            except Exception as exc:
                report = f"✖ Veri seti kontrol edilemedi: {exc}\n"
            self.after(0, done, report)

        threading.Thread(target=worker, daemon=True).start()

    def show_tab(self, key: str) -> None:
        self.active_tab = key
        for name, frame in self.tabs.items():
            if name == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for name, btn in self.nav_buttons.items():
            active = name == key
            btn.configure(
                fg_color=SOFT_COLOR if active else "transparent",
                text_color=ACCENT if active else MUTED_TEXT,
                font=self._font(14, active),
            )
            if name in self.nav_icons:
                btn.configure(image=self.nav_icons[name][active])

    def _logo_source(self) -> Optional[object]:
        """kadrone_logo.* dosyasi varsa onu, yoksa cizilen isareti verir."""
        try:
            from PIL import Image
        except ImportError:
            return None
        base = os.path.dirname(os.path.abspath(__file__))
        for ext in ("png", "jpg", "jpeg", "webp"):
            path = os.path.join(base, f"kadrone_logo.{ext}")
            if os.path.isfile(path):
                try:
                    return Image.open(path).convert("RGBA")
                except Exception:
                    break
        return _app_mark()

    def _load_logo(self) -> Optional[ctk.CTkImage]:
        img = self._logo_source()
        if img is None:
            return None
        scale = min(72 / img.width, 40 / img.height)
        size = (max(1, int(img.width * scale)), max(1, int(img.height * scale)))
        return ctk.CTkImage(light_image=img, dark_image=img, size=size)

    def _style_window(self) -> None:
        """Pencere ikonu ve (Windows 11'de) baslik cubugu rengi."""
        img = self._logo_source()
        if img is None:
            return
        try:
            from PIL import Image, ImageTk

            side = max(img.size)
            square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
            if sys.platform == "win32":
                import ctypes

                ico = os.path.join(tempfile.gettempdir(), "kadrone_icon.ico")
                square.save(ico, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
                self.iconbitmap(ico)
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
                rgb = SIDEBAR_COLOR.lstrip("#")
                color = ctypes.c_int(int(rgb[4:] + rgb[2:4] + rgb[:2], 16))  # BGR
                # 35 = DWMWA_CAPTION_COLOR; Windows 10'da sessizce yok sayilir
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 35, ctypes.byref(color), ctypes.sizeof(color)
                )
            else:
                self._icon_photo = ImageTk.PhotoImage(square.resize((64, 64)))
                self.iconphoto(True, self._icon_photo)
        except Exception as exc:
            print(f"Pencere stili uygulanamadı: {exc}")

    @staticmethod
    def _font(size: int = 13, bold: bool = False) -> ctk.CTkFont:
        return ctk.CTkFont(size=size, weight="bold" if bold else "normal")

    def _card(self, parent: ctk.CTkFrame, title: str = "") -> ctk.CTkFrame:
        """Cerceveli kart; icerik donen ic cerceveye yerlestirilir."""
        card = ctk.CTkFrame(parent, border_width=1)
        card.pack(fill="x", pady=(0, 12))
        if title:
            ctk.CTkLabel(card, text=title, font=self._font(14, True), height=20).pack(
                anchor="w", padx=16, pady=(14, 0)
            )
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=12)
        return body

    def _page_title(self, parent: ctk.CTkFrame, title: str, subtitle: str) -> None:
        ctk.CTkLabel(parent, text=title, font=self._font(24, True), height=30).pack(anchor="w")
        ctk.CTkLabel(
            parent, text=subtitle, text_color=MUTED_TEXT, font=self._font(13), height=18
        ).pack(anchor="w", pady=(0, 12))

    def _scroll_page(self, parent: ctk.CTkFrame) -> ctk.CTkScrollableFrame:
        page = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        page.pack(fill="both", expand=True)
        return page

    def _collapsible(self, parent: ctk.CTkFrame, title: str) -> ctk.CTkFrame:
        """Tiklayinca acilan bolum; nadiren degisen ayarlar icin."""
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        body = ctk.CTkFrame(wrap, fg_color="transparent")

        def toggle() -> None:
            if body.winfo_manager():
                body.pack_forget()
                button.configure(text="▸  " + title)
            else:
                body.pack(fill="x", pady=(6, 0))
                button.configure(text="▾  " + title)

        button = ctk.CTkButton(
            wrap, text="▸  " + title, command=toggle, fg_color="transparent",
            text_color=MUTED_TEXT, anchor="w", width=10, height=26,
        )
        button.pack(anchor="w")
        body.wrap = wrap  # type: ignore[attr-defined]
        return body

    def _primary_button(self, parent: ctk.CTkFrame, text: str, command: Callable) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent, text=text, command=command, height=40, font=self._font(14, True),
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=ACCENT_TEXT,
        )

    def _path_row(
        self, parent: ctk.CTkFrame, row: int, label: str, widget: ctk.CTkBaseClass,
        buttons: list[tuple[str, Callable]],
    ) -> None:
        ctk.CTkLabel(parent, text=label, anchor="w", width=110, text_color=MUTED_TEXT).grid(
            row=row, column=0, padx=(0, 8), pady=4, sticky="w"
        )
        widget.grid(row=row, column=1, pady=4, sticky="ew")
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=2, padx=(8, 0), pady=4, sticky="w")
        for text, command in buttons:
            ctk.CTkButton(box, text=text, width=64, command=command).pack(side="left", padx=(0, 4))

    def _update_mode_hint(self, *_args: object) -> None:
        if self.neg_mode_var.get() == self.MODE_PURE:
            text = "Videoda hiç İHA olmamalı: her tespit boş etiketle negatif olarak kaydedilir."
        else:
            text = "Kareler adaylar/ klasörüne etiketsiz kaydedilir; previews/ üzerinden elle ayıkla."
        self.mode_hint.configure(text=text)


    def _build_chart_tab(self, parent: ctk.CTkFrame) -> None:
        self.history: dict[int, dict[str, float]] = {}
        self.charts: list[tuple[tk.Canvas, str, list[tuple[str, str, str]]]] = []
        self._page_title(parent, "Grafikler", "Loss ve doğruluk değerleri, epoch bazında")
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x", pady=(0, 8))
        ctk.CTkButton(top, text="results.csv aç", command=self.open_old_results).pack(side="left")
        self.chart_source = ctk.CTkLabel(
            top, text="Gösterilen: bu oturumdaki eğitim", text_color=MUTED_TEXT
        )
        self.chart_source.pack(side="left", padx=12)
        for title, series in (
            ("Loss", [("box", "box_loss", "#4ea1ff"), ("cls", "cls_loss", "#ffb347"),
                      ("dfl", "dfl_loss", "#7ddc7d")]),
            ("Doğruluk", [("map50", "mAP50", "#ff6b9d"), ("map", "mAP50-95", "#c59bff")]),
        ):
            card = ctk.CTkFrame(parent, border_width=1)
            card.pack(fill="both", expand=True, pady=(0, 10))
            canvas = tk.Canvas(card, bg=CARD_COLOR, highlightthickness=0, height=150)
            canvas.pack(fill="both", expand=True, padx=10, pady=10)
            canvas.bind("<Configure>", lambda _e: self._draw_charts())
            self.charts.append((canvas, title, series))

    def open_old_results(self) -> None:
        if self.current_task == "train":
            messagebox.showwarning(
                "Eğitim Sürüyor", "Eski grafikleri eğitim bitince veya durunca açabilirsin."
            )
            return
        path = filedialog.askopenfilename(
            title="Eski eğitimin results.csv dosyasını seç",
            filetypes=[("Eğitim Sonuçları", "*.csv")],
        )
        if not path:
            return
        try:
            history = read_results_csv(path)
        except (OSError, UnicodeDecodeError) as exc:
            messagebox.showerror("Okunamadı", f"Dosya okunamadı:\n{exc}")
            return
        if not history:
            messagebox.showerror("Veri Yok", "Bu dosyada eğitim sonucu bulunamadı.")
            return
        self.history = history
        run = os.path.basename(os.path.dirname(os.path.abspath(path)))
        best = max((e.get("map50", 0.0), ep) for ep, e in history.items())
        self.chart_source.configure(
            text=f"Gösterilen: {run}   |   en iyi mAP50: {best[0]:.3f} (epoch {best[1]})"
        )
        self._draw_charts()

    def _draw_charts(self) -> None:
        for canvas, title, series in self.charts:
            canvas.delete("all")
            w, h = canvas.winfo_width(), canvas.winfo_height()
            left, right, top, bottom = 55, 15, 30, 25
            canvas.create_text(8, 10, text=title, fill=TEXT_COLOR, anchor="w",
                               font=(UI_FONT or "TkDefaultFont", 11, "bold"))
            values = [e[k] for e in self.history.values() for k, _, _ in series if k in e]
            if not values:
                canvas.create_text(w / 2, h / 2, fill=MUTED_TEXT,
                                   text="İlk epoch bitince grafik burada görünecek")
                continue
            x_min, x_max = min(self.history), max(self.history)
            y_max = max(values) * 1.05 or 1.0

            def px(epoch: int) -> float:
                return left + (w - left - right) * (epoch - x_min) / max(1, x_max - x_min)

            def py(v: float) -> float:
                return h - bottom - (h - top - bottom) * v / y_max

            for i in range(5):
                v = y_max * i / 4
                canvas.create_line(left, py(v), w - right, py(v), fill=CARD_BORDER)
                canvas.create_text(left - 6, py(v), text=f"{v:.2f}", fill=MUTED_TEXT, anchor="e")
            for epoch in sorted({x_min, (x_min + x_max) // 2, x_max}):
                canvas.create_text(px(epoch), h - 10, text=str(epoch), fill=MUTED_TEXT)

            legend_x = 110
            for key, label, color in series:
                points = [(px(ep), py(e[key])) for ep, e in sorted(self.history.items()) if key in e]
                last = next((e[key] for _, e in sorted(self.history.items(), reverse=True) if key in e), None)
                text = label if last is None else f"{label}: {last:.3f}"
                item = canvas.create_text(legend_x, 10, text="● " + text, fill=color, anchor="w")
                legend_x = canvas.bbox(item)[2] + 18
                if len(points) > 1:
                    canvas.create_line(*[c for pt in points for c in pt], fill=color, width=2)
                if points:
                    x, y = points[-1]
                    canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color, outline=color)

    def _build_train_tab(self, parent: ctk.CTkFrame) -> None:
        page = self._scroll_page(parent)
        self._page_title(page, "Eğitim", "Veri setini ve modeli seç, başlat")

        card = self._card(page)
        card.grid_columnconfigure(1, weight=1)
        self.data_entry = ctk.CTkEntry(card, placeholder_text="data.yaml dosyasını seç...")
        self._path_row(card, 0, "Veri seti", self.data_entry, [("Gözat", self.browse_data)])
        self.model_var = ctk.StringVar(value="yolo11s.pt")
        self.model_combo = ctk.CTkComboBox(card, variable=self.model_var, values=STOCK_MODELS)
        self._path_row(card, 1, "Temel model", self.model_combo, [("Gözat", self.browse_model)])

        basic = ctk.CTkFrame(card, fg_color="transparent")
        basic.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(10, 4))
        for col in range(3):
            basic.grid_columnconfigure(col, weight=1, uniform="basic")
        self.imgsz_var = ctk.StringVar(value="768")
        for col, text in enumerate(("Görüntü boyutu (imgsz)", "Epoch", "Batch")):
            ctk.CTkLabel(basic, text=text, text_color=MUTED_TEXT, font=self._font(12)).grid(
                row=0, column=col, sticky="w", padx=(0, 8)
            )
        ctk.CTkComboBox(
            basic, variable=self.imgsz_var,
            values=["640", "768", "832", "960", "1024", "1280"],
        ).grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self.epochs_entry = ctk.CTkEntry(basic)
        self.epochs_entry.insert(0, "100")
        self.epochs_entry.grid(row=1, column=1, sticky="ew", padx=(0, 8))
        self.batch_entry = ctk.CTkEntry(basic)
        self.batch_entry.insert(0, "16")
        self.batch_entry.grid(row=1, column=2, sticky="ew")

        adv = self._collapsible(card, "Gelişmiş ayarlar")
        adv.wrap.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        params = ctk.CTkFrame(adv, fg_color="transparent")
        params.pack(fill="x")
        self.name_entry = self._add_param(params, 0, 0, "Koşu adı", "KADRONE_S_768")
        self.patience_entry = self._add_param(params, 0, 2, "Patience", "20")
        self.mosaic_entry = self._add_param(params, 1, 0, "close_mosaic", "10")
        self.device_entry = self._add_param(params, 1, 2, "Device", "0")
        self.workers_entry = self._add_param(params, 2, 0, "Workers", "4")
        self.cache_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(params, text="cache=ram", variable=self.cache_var).grid(
            row=2, column=2, columnspan=2, padx=(16, 0), pady=4, sticky="w"
        )
        cmd_row = ctk.CTkFrame(adv, fg_color="transparent")
        cmd_row.pack(fill="x", pady=(6, 0))
        ctk.CTkButton(cmd_row, text="Komutu önizle", command=self.update_preview).pack(
            side="left", padx=(0, 8)
        )
        self.cmd_label = ctk.CTkEntry(cmd_row, font=ctk.CTkFont(family=MONO_FONT, size=11))
        self.cmd_label.pack(side="left", fill="x", expand=True)

        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.pack(fill="x", pady=(0, 12))
        self.start_btn = self._primary_button(actions, "▶  Eğitimi başlat", self.start_training)
        self.start_btn.pack(side="left", fill="x", expand=True)
        self.resume_btn = ctk.CTkButton(
            actions, text="Devam et", height=40, width=100, command=self.resume_training
        )
        self.check_btn = ctk.CTkButton(
            actions, text="✓ Veri Kontrol", height=40, width=120, command=self.run_dataset_check
        )
        self.open_runs_btn = ctk.CTkButton(
            actions, text="runs klasörü", height=40, width=110, command=self.open_runs_folder
        )
        for button in (self.resume_btn, self.check_btn, self.open_runs_btn):
            button.pack(side="left", padx=(8, 0))

        metrics = self._card(page)
        top = ctk.CTkFrame(metrics, fg_color="transparent")
        top.pack(fill="x", pady=(0, 6))
        self.epoch_label = ctk.CTkLabel(top, text="Epoch: 0 / 100", font=self._font(14, True))
        self.epoch_label.pack(side="left")
        self.progress_bar = ctk.CTkProgressBar(metrics, height=6)
        self.progress_bar.pack(fill="x", pady=(0, 6))
        self.progress_bar.set(0.0)
        self.metric_summary = ctk.CTkLabel(
            metrics, text="box_loss: -   |   cls_loss: -   |   dfl_loss: -   |   mAP50: -",
            font=ctk.CTkFont(family=MONO_FONT, size=12), text_color=MUTED_TEXT,
        )
        self.metric_summary.pack(anchor="w", pady=(0, 8))

        scale = self._get_window_scaling()
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Dark.Treeview", background=CARD_COLOR, foreground=TEXT_COLOR,
            fieldbackground=CARD_COLOR, rowheight=int(26 * scale), borderwidth=0,
        )
        style.layout("Dark.Treeview", [("Dark.Treeview.treearea", {"sticky": "nswe"})])
        style.configure(
            "Dark.Treeview.Heading", background=CARD_COLOR, foreground=MUTED_TEXT,
            relief="flat", borderwidth=0, padding=(0, 5),
        )
        style.map("Dark.Treeview.Heading", background=[("active", SOFT_COLOR)])
        style.map("Dark.Treeview", background=[("selected", SOFT_HOVER)])

        headings = {
            "epoch": "Epoch", "box": "box_loss", "cls": "cls_loss", "dfl": "dfl_loss",
            "precision": "Precision", "recall": "Recall", "map50": "mAP50",
            "map50_95": "mAP50-95",
        }
        self.epoch_tree = ttk.Treeview(
            metrics, columns=tuple(headings), show="headings", height=6, style="Dark.Treeview"
        )
        for col, text in headings.items():
            self.epoch_tree.heading(col, text=text)
            self.epoch_tree.column(col, width=70, minwidth=55, anchor="center")
        self.epoch_tree.tag_configure("odd", background="#1b1f27")
        self.epoch_tree.tag_configure("even", background=CARD_COLOR)
        self.epoch_tree.pack(fill="x")

    def _build_log_tab(self, parent: ctk.CTkFrame) -> None:
        self._page_title(parent, "Konsol", "Çalışan işlemin canlı çıktısı")
        ctk.CTkButton(parent, text="Temizle", width=80, command=self.clear_log).pack(
            anchor="e", pady=(0, 8)
        )
        self.log_box = ctk.CTkTextbox(
            parent, font=ctk.CTkFont(family=MONO_FONT, size=12), border_width=1
        )
        self.log_box.pack(fill="both", expand=True)

    def _build_test_tab(self, parent: ctk.CTkFrame) -> None:
        page = self._scroll_page(parent)
        self._page_title(page, "Test & Negatif", "Eğitilmiş modeli videoda dene, yanlış alarmları topla")

        src = self._card(page)
        src.grid_columnconfigure(1, weight=1)
        self.video_model_var = ctk.StringVar(value="")
        self._path_row(
            src, 0, "Model (best.pt)",
            ctk.CTkEntry(src, textvariable=self.video_model_var),
            [("Seç", self.browse_video_model), ("Son eğitim", self.use_last_best),
             ("✕", self.clear_video_model)],
        )
        self.video_model_info = ctk.CTkLabel(
            src, text="", anchor="w", justify="left", wraplength=520, font=self._font(12)
        )
        self.video_model_info.grid(row=1, column=1, columnspan=2, sticky="w")
        self.video_model_var.trace_add("write", self._update_model_info)
        self.test_video_var = ctk.StringVar()
        self._path_row(
            src, 2, "Video", ctk.CTkEntry(src, textvariable=self.test_video_var),
            [("Seç", self.browse_test_video)],
        )

        folders = self._collapsible(src, "Çıktı klasörleri")
        folders.wrap.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(4, 0))
        folders.grid_columnconfigure(1, weight=1)
        self.test_out_dir_var = ctk.StringVar(value=os.path.join(os.getcwd(), "test_ciktilari"))
        self._path_row(
            folders, 0, "Test çıktısı",
            ctk.CTkEntry(folders, textvariable=self.test_out_dir_var),
            [("Seç", self.browse_test_out_dir), ("Aç", self.open_test_out_folder)],
        )
        self.neg_out_dir_var = ctk.StringVar(value=os.path.join(os.getcwd(), "hard_negatives"))
        self._path_row(
            folders, 1, "Negatifler",
            ctk.CTkEntry(folders, textvariable=self.neg_out_dir_var),
            [("Seç", self.browse_neg_out_dir), ("Aç", self.open_neg_folder)],
        )

        neg = self._card(page, "Negatif toplama")
        self.MODE_PURE = "Saf Negatif Video (içinde İHA YOK)"
        self.MODE_CAND = "İHA'lı Video: sadece aday (manuel ayıkla)"
        self.neg_mode_var = ctk.StringVar(value=self.MODE_PURE)
        ctk.CTkComboBox(
            neg, variable=self.neg_mode_var, width=330,
            values=[self.MODE_PURE, self.MODE_CAND], state="readonly",
        ).pack(anchor="w")
        self.mode_hint = ctk.CTkLabel(
            neg, text="", text_color=MUTED_TEXT, font=self._font(12), anchor="w"
        )
        self.mode_hint.pack(anchor="w", pady=(2, 4))
        self.neg_mode_var.trace_add("write", self._update_mode_hint)
        self.neg_enabled_var = ctk.BooleanVar(value=False)
        ctk.CTkSwitch(
            neg, text="Test videosu bitince otomatik negatif topla", variable=self.neg_enabled_var
        ).pack(anchor="w", pady=(2, 6))

        adv = self._collapsible(neg, "Eşik ayarları")
        adv.wrap.pack(fill="x")
        opts = ctk.CTkFrame(adv, fg_color="transparent")
        opts.pack(anchor="w")
        self.conf_entry = self._add_param(opts, 0, 0, "Test videosu conf", "0.55")
        self.neg_cooldown_entry = self._add_param(opts, 0, 2, "Cooldown (kare)", "30")
        self.neg_min_conf_entry = self._add_param(opts, 1, 0, "Negatif min conf", "0.25")
        self.neg_max_conf_entry = self._add_param(opts, 1, 2, "Negatif max conf", "0.85")
        self.neg_bg_entry = self._add_param(opts, 2, 0, "Arka plan: her N kare (0=kapalı)", "90")
        self.neg_preview_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(opts, text="Önizleme kaydet", variable=self.neg_preview_var).grid(
            row=2, column=2, columnspan=2, padx=(16, 0), pady=4, sticky="w"
        )

        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.pack(fill="x", pady=(0, 12))
        self.test_vid_btn = self._primary_button(
            actions, "▶  Test videosu oluştur", self.create_test_video
        )
        self.test_vid_btn.pack(side="left", fill="x", expand=True)
        self.neg_btn = ctk.CTkButton(
            actions, text="Negatif topla", height=40, width=140,
            command=self.start_negative_collection,
        )
        self.neg_btn.pack(side="left", padx=(8, 0))
        ctk.CTkButton(
            actions, text="Canlı izle", height=40, width=110, command=self._go_and_start_live
        ).pack(side="left", padx=(8, 0))

        prog = self._card(page)
        top = ctk.CTkFrame(prog, fg_color="transparent")
        top.pack(fill="x", pady=(0, 6))
        self.neg_progress_label = ctk.CTkLabel(
            top, text="Negatif / Test: Hazır", font=self._font(13, True)
        )
        self.neg_progress_label.pack(side="left")
        self.neg_saved_label = ctk.CTkLabel(top, text="Kaydedilen: 0", text_color=MUTED_TEXT)
        self.neg_saved_label.pack(side="right")
        self.neg_progress_bar = ctk.CTkProgressBar(prog, height=6)
        self.neg_progress_bar.pack(fill="x")
        self.neg_progress_bar.set(0.0)

    def _build_live_tab(self, parent: ctk.CTkFrame) -> None:
        self._page_title(parent, "Önizleme", "Seçili model ve videoyu anlık tespit kutularıyla izle")
        row = self._card(parent)
        self.live_start_btn = self._primary_button(row, "▶  Başlat", self.start_live_preview)
        self.live_start_btn.configure(width=130)
        self.live_start_btn.pack(side="left")
        self.live_stop_btn = ctk.CTkButton(
            row, text="■  Durdur", height=40, width=100, state="disabled",
            command=self.stop_live_preview,
        )
        self.live_stop_btn.pack(side="left", padx=(8, 16))
        ctk.CTkLabel(row, text="conf", text_color=MUTED_TEXT).pack(side="left", padx=(0, 6))
        self.live_conf_entry = ctk.CTkEntry(row, width=65)
        self.live_conf_entry.insert(0, "0.35")
        self.live_conf_entry.pack(side="left")

        self.live_status_label = ctk.CTkLabel(
            parent, text="FPS: -  |  Kare: -  |  Tespit: -", text_color=MUTED_TEXT,
            font=ctk.CTkFont(family=MONO_FONT, size=12),
        )
        self.live_status_label.pack(anchor="w", pady=(0, 6))
        canvas_card = ctk.CTkFrame(parent, border_width=1, fg_color=FIELD_COLOR)
        canvas_card.pack(fill="both", expand=True)
        canvas_card.pack_propagate(False)
        self.live_image_label = ctk.CTkLabel(
            canvas_card,
            text="Test & Negatif sayfasından model ve video seç,\nsonra Başlat'a bas.",
            text_color=MUTED_TEXT,
        )
        self.live_image_label.pack(fill="both", expand=True, padx=8, pady=8)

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
        self, parent: ctk.CTkFrame, row: int, col: int, label: str, default: str, width: int = 120
    ) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, anchor="w", text_color=MUTED_TEXT).grid(
            row=row, column=col, padx=(0 if col == 0 else 16, 8), pady=4, sticky="w"
        )
        entry = ctk.CTkEntry(parent, width=width)
        entry.insert(0, default)
        entry.grid(row=row, column=col + 1, pady=4, sticky="w")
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
                text_color=WARN_COLOR,
            )
        elif os.path.isfile(path):
            size_mb = os.path.getsize(path) / (1024 * 1024)
            self.video_model_info.configure(
                text=f"✔ Kullanılacak model: {os.path.basename(path)}  ({size_mb:.1f} MB)   {os.path.dirname(path)}",
                text_color=OK_COLOR,
            )
        else:
            self.video_model_info.configure(
                text=f"✖ Dosya bulunamadı: {path}", text_color=ERR_COLOR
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
        self.history.clear()
        self.chart_source.configure(text="Gösterilen: bu oturumdaki eğitim")
        self._draw_charts()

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
            self.history.setdefault(cur, {}).update(
                box=float(box_l), cls=float(cls_l), dfl=float(dfl_l)
            )
            self._draw_charts()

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
            self.history.setdefault(self.current_epoch, {}).update(
                map50=float(map50), map=float(map50_95)
            )
            self._draw_charts()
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
        self.resume_btn.configure(state="disabled")
        self.test_vid_btn.configure(state="disabled")
        self.neg_btn.configure(state="disabled")
        self.sync_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_badge.configure(text=status_text, text_color=ACCENT)

    def sync_to_github(self) -> None:
        if self._busy_warning():
            return
        note = self.sync_note_entry.get().strip()
        self.append_log("\n> GitHub'a gönderiliyor...\n")
        self._set_busy("sync", "● Gönderiliyor...", ACCENT)
        self.stop_btn.configure(state="disabled")  # git islemi yarida kesilmez
        self.show_tab("log")
        threading.Thread(target=self._sync_worker, args=(note,), daemon=True).start()

    def _sync_worker(self, note: str) -> None:
        def log(text: str) -> None:
            self.after(0, self.append_log, text + "\n")

        status, message = "● Hata", "\n✖ Gönderim başarısız.\n"
        try:
            import git_sync

            config = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), git_sync.CONFIG_NAME
            )
            results = git_sync.sync_to_repos(config, note=note, log=log)
            sent = sum(r.ok for r in results)
            if sent == len(results):
                status, message = "● Tamamlandı", "\n✔ Tüm repolar güncel.\n"
            elif sent:
                status, message = "● Kısmen gönderildi", "\n⚠ Bazı repolar gönderilemedi.\n"
        except Exception as exc:
            log(f"✖ {exc}")
        self.after(0, self._finish_ui, status, TEXT_COLOR, message, None)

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

        self.update_preview()
        self._launch_training(self.build_command(), "Eğitim başlatılıyor")

    def _launch_training(self, cmd: list[str], title: str) -> None:
        self._save_settings()
        self.clear_log()
        self.reset_metrics()
        self.last_run_dir = None
        self.append_log(f"> {title}: {' '.join(cmd)}\n\n")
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
        self.resume_btn.configure(state="normal")
        self.test_vid_btn.configure(state="normal")
        self.neg_btn.configure(state="normal")
        self.sync_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        failed = not status_text.endswith("Tamamlandı")
        self.status_badge.configure(
            text=status_text, text_color=ERR_COLOR if failed else OK_COLOR
        )
        self.append_log(log_msg)

        if self._stop_requested:
            self.status_badge.configure(text="● Durduruldu", text_color=MUTED_TEXT)
            return
        if failed:
            self.show_tab("log")  # hata ciktisi gorunsun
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
        self._save_settings()
        self._live_stop_event.set()
        if self.current_task == "sync":
            messagebox.showinfo("Gönderim Sürüyor", "GitHub'a gönderim bitince kapatabilirsin.")
            return
        if self.process is not None and self.is_training:
            if messagebox.askyesno("Çıkış", "İşlem devam ediyor. Durdurup çıkılsın mı?"):
                self._stop_requested = True
                self.process.terminate()
                self.destroy()
        else:
            self.destroy()


if __name__ == "__main__":
    if sys.platform == "win32":
        # gorev cubugunda Python yerine uygulamanin ikonu gorunsun
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("kadrone.yolotrainer")
    app = YoloTrainerApp()
    app.mainloop()