import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional
import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\[\?[0-9;]*[a-zA-Z]|\[K")
EPOCH_LINE_RE = re.compile(
    r"^\s*(\d+)\s*/\s*(\d+)\s+\S+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
)
VAL_LINE_RE = re.compile(
    r"^\s*all\s+\d+\s+\d+\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
)


class YoloTrainerApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("KADRONE YOLO Trainer")
        self.geometry("980x880")
        self.minsize(860, 720)

        self.process: Optional[subprocess.Popen[str]] = None
        self.is_training: bool = False
        self.current_epoch: int = 0
        self.total_epochs: int = 100
        self.last_losses: tuple[str, str, str] = ("-", "-", "-")

        self.build_ui()
        self.lift()
        self.attributes("-topmost", True)
        self.after(200, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(14, 6))

        ctk.CTkLabel(
            header,
            text="KADRONE YOLO Eğitim Paneli",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(side="left")

        self.status_badge = ctk.CTkLabel(
            header,
            text="● Hazır",
            text_color="#2ecc71",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.status_badge.pack(side="right")

        files_frame = ctk.CTkFrame(self)
        files_frame.pack(fill="x", padx=20, pady=6)

        ctk.CTkLabel(files_frame, text="data.yaml:", width=115, anchor="w").grid(
            row=0, column=0, padx=(14, 6), pady=(10, 5), sticky="w"
        )
        self.data_entry = ctk.CTkEntry(
            files_frame, placeholder_text="data.yaml dosyasını seç..."
        )
        self.data_entry.grid(row=0, column=1, padx=6, pady=(10, 5), sticky="ew")
        ctk.CTkButton(
            files_frame, text="Gözat", width=95, command=self.browse_data
        ).grid(row=0, column=2, padx=(6, 14), pady=(10, 5))

        ctk.CTkLabel(files_frame, text="Model (.pt):", width=115, anchor="w").grid(
            row=1, column=0, padx=(14, 6), pady=5, sticky="w"
        )
        self.model_var = ctk.StringVar(value="yolo11s.pt")
        self.model_combo = ctk.CTkComboBox(
            files_frame,
            variable=self.model_var,
            values=[
                "yolo11s.pt",
                "yolo11n.pt",
                "yolo11m.pt",
                "yolo26s.pt",
                "yolo26n.pt",
                "yolov8s.pt",
                "yolov8n.pt",
            ],
        )
        self.model_combo.grid(row=1, column=1, padx=6, pady=5, sticky="ew")
        ctk.CTkButton(
            files_frame, text="Seç (.pt)", width=95, command=self.browse_model
        ).grid(row=1, column=2, padx=(6, 14), pady=5)

        ctk.CTkLabel(files_frame, text="Giriş Videosu:", width=115, anchor="w").grid(
            row=2, column=0, padx=(14, 6), pady=5, sticky="w"
        )
        self.test_video_var = ctk.StringVar()
        self.test_video_entry = ctk.CTkEntry(
            files_frame,
            textvariable=self.test_video_var,
            placeholder_text="Test edilecek videoyu seç...",
        )
        self.test_video_entry.grid(row=2, column=1, padx=6, pady=5, sticky="ew")
        ctk.CTkButton(
            files_frame, text="Video Seç", width=95, command=self.browse_test_video
        ).grid(row=2, column=2, padx=(6, 14), pady=5)

        ctk.CTkLabel(files_frame, text="Çıktı Klasörü:", width=115, anchor="w").grid(
            row=3, column=0, padx=(14, 6), pady=(5, 10), sticky="w"
        )
        self.test_out_dir_var = ctk.StringVar(
            value=os.path.join(os.getcwd(), "test_ciktilari")
        )
        self.test_out_entry = ctk.CTkEntry(
            files_frame,
            textvariable=self.test_out_dir_var,
            placeholder_text="Çıktı videosunun kaydedileceği klasör...",
        )
        self.test_out_entry.grid(row=3, column=1, padx=6, pady=(5, 10), sticky="ew")
        ctk.CTkButton(
            files_frame, text="Klasör Seç", width=95, command=self.browse_test_out_dir
        ).grid(row=3, column=2, padx=(6, 14), pady=(5, 10))

        files_frame.columnconfigure(1, weight=1)

        params_frame = ctk.CTkFrame(self)
        params_frame.pack(fill="x", padx=20, pady=6)

        self.name_entry = self._add_param(params_frame, 0, 0, "Koşu Adı:", "KADRONE_S_768")
        self.imgsz_var = ctk.StringVar(value="768")
        ctk.CTkLabel(params_frame, text="imgsz:", anchor="w").grid(
            row=0, column=2, padx=(16, 4), pady=8, sticky="w"
        )
        ctk.CTkComboBox(
            params_frame,
            variable=self.imgsz_var,
            values=["640", "768", "832", "960", "1024", "1280"],
            width=110,
        ).grid(row=0, column=3, padx=4, pady=8, sticky="w")
        self.epochs_entry = self._add_param(params_frame, 0, 4, "Epochs:", "100", width=90)

        self.batch_entry = self._add_param(params_frame, 1, 0, "Batch:", "16")
        self.patience_entry = self._add_param(params_frame, 1, 2, "Patience:", "20", width=110)
        self.mosaic_entry = self._add_param(params_frame, 1, 4, "close_mosaic:", "10", width=90)

        self.device_entry = self._add_param(params_frame, 2, 0, "Device:", "0")
        self.workers_entry = self._add_param(params_frame, 2, 2, "Workers:", "4", width=110)
        self.conf_entry = self._add_param(params_frame, 2, 4, "FPS conf:", "0.35", width=90)

        self.cache_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            params_frame, text="cache=ram", variable=self.cache_var
        ).grid(row=3, column=0, columnspan=2, padx=14, pady=(4, 10), sticky="w")

        cmd_frame = ctk.CTkFrame(self)
        cmd_frame.pack(fill="x", padx=20, pady=4)

        self.preview_btn = ctk.CTkButton(
            cmd_frame,
            text="Komutu Önizle",
            width=120,
            fg_color="#34495e",
            hover_color="#2c3e50",
            command=self.update_preview,
        )
        self.preview_btn.pack(side="left", padx=10, pady=6)

        self.cmd_label = ctk.CTkEntry(cmd_frame)
        self.cmd_label.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=6)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=4)

        self.start_btn = ctk.CTkButton(
            btn_frame,
            text="▶ Eğitimi Başlat",
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#27ae60",
            hover_color="#219150",
            command=self.start_training,
        )
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.test_vid_btn = ctk.CTkButton(
            btn_frame,
            text="Test Videosu Oluştur",
            height=38,
            width=175,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#8e44ad",
            hover_color="#732d91",
            command=self.create_test_video,
        )
        self.test_vid_btn.pack(side="left", padx=6)

        self.stop_btn = ctk.CTkButton(
            btn_frame,
            text="■ Durdur",
            height=38,
            width=115,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#c0392b",
            hover_color="#962d22",
            state="disabled",
            command=self.stop_training,
        )
        self.stop_btn.pack(side="left", padx=6)

        self.open_runs_btn = ctk.CTkButton(
            btn_frame,
            text="runs Klasörünü Aç",
            height=38,
            width=145,
            fg_color="#2980b9",
            hover_color="#1f6391",
            command=self.open_runs_folder,
        )
        self.open_runs_btn.pack(side="left", padx=(6, 0))

        metrics_frame = ctk.CTkFrame(self)
        metrics_frame.pack(fill="x", padx=20, pady=6)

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
            text_color="#a3e4d7",
        )
        self.metric_summary.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(metrics_frame, height=10)
        self.progress_bar.pack(fill="x", padx=12, pady=(0, 8))
        self.progress_bar.set(0.0)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Dark.Treeview",
            background="#141820",
            foreground="#e5e7eb",
            fieldbackground="#141820",
            rowheight=24,
            borderwidth=0,
        )
        style.configure(
            "Dark.Treeview.Heading",
            background="#222938",
            foreground="#f9fafb",
            relief="flat",
        )
        style.map("Dark.Treeview", background=[("selected", "#2563eb")])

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

        self.epoch_tree.pack(fill="x", padx=12, pady=(0, 10))

        log_label_frame = ctk.CTkFrame(self, fg_color="transparent")
        log_label_frame.pack(fill="x", padx=20, pady=(4, 2))
        ctk.CTkLabel(
            log_label_frame,
            text="Canlı Konsol Çıktısı",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="left")
        ctk.CTkButton(
            log_label_frame,
            text="Temizle",
            width=70,
            height=24,
            fg_color="#34495e",
            command=self.clear_log,
        ).pack(side="right")

        self.log_box = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color="#0f1115",
            text_color="#d4d4d4",
        )
        self.log_box.pack(fill="both", expand=True, padx=20, pady=(0, 14))

        self.update_preview()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _add_param(
        self, parent: ctk.CTkFrame, row: int, col: int, label: str, default: str, width: int = 140
    ) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, anchor="w").grid(
            row=row, column=col, padx=(14 if col == 0 else 16, 4), pady=7, sticky="w"
        )
        entry = ctk.CTkEntry(parent, width=width)
        entry.insert(0, default)
        entry.grid(row=row, column=col + 1, padx=4, pady=7, sticky="w")
        return entry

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
            title="Model Ağırlığı Seç",
            filetypes=[("PyTorch Modeli", "*.pt"), ("Tüm Dosyalar", "*.*")],
        )
        if path:
            self.model_var.set(path)
            self.update_preview()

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

    def handle_line(self, line: str) -> None:
        cleaned_raw = ANSI_ESCAPE_RE.sub("", line)
        last_segment = cleaned_raw.split("\r")[-1]
        self.append_log(last_segment if last_segment.endswith("\n") else last_segment + "\n")

        clean = last_segment.strip()
        if not clean:
            return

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
                self.epoch_tree.insert("", "end", iid=row_id, values=vals)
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

    def append_log(self, text: str) -> None:
        self.log_box.insert(tk.END, text)
        self.log_box.see(tk.END)

    def clear_log(self) -> None:
        self.log_box.delete("1.0", tk.END)

    def start_training(self) -> None:
        if self.is_training:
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
        self.append_log(f"> Başlatılıyor: {' '.join(cmd)}\n\n")

        self.is_training = True
        self.start_btn.configure(state="disabled")
        self.test_vid_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_badge.configure(text="● Eğitimde...", text_color="#f39c12")

        thread = threading.Thread(target=self._run_process, args=(cmd,), daemon=True)
        thread.start()

    def create_test_video(self) -> None:
        if self.is_training:
            messagebox.showwarning(
                "İşlem Devam Ediyor",
                "Yeni işleme başlamadan önce mevcut işlemin bitmesini veya durmasını bekle.",
            )
            return

        video_path = self.test_video_var.get().strip()
        if not video_path or not os.path.isfile(video_path):
            messagebox.showwarning("Eksik Video", "Lütfen geçerli bir giriş videosu seç.")
            return

        out_dir = self.test_out_dir_var.get().strip()
        if not out_dir:
            messagebox.showwarning("Eksik Klasör", "Lütfen çıktı klasörü seç.")
            return
        os.makedirs(out_dir, exist_ok=True)

        model_path = self.model_var.get().strip() or "yolo11s.pt"
        imgsz = self.imgsz_var.get().strip() or "768"
        conf = self.conf_entry.get().strip() or "0.35"

        script_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "fps_live.py"
        )
        if not os.path.isfile(script_path):
            messagebox.showerror(
                "Dosya Bulunamadı", f"fps_live.py bulunamadı:\n{script_path}"
            )
            return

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

        self.clear_log()
        self.append_log(
            f"> FPS Testi Başlatılıyor:\n  Model : {model_path}\n  Video : {video_path}\n  Çıktı : {out_dir}\n  conf  : {conf}\n\n"
        )

        self.is_training = True
        self.start_btn.configure(state="disabled")
        self.test_vid_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_badge.configure(text="● FPS Testi...", text_color="#9b59b6")

        thread = threading.Thread(target=self._run_process, args=(cmd,), daemon=True)
        thread.start()

    def _run_process(self, cmd: list[str]) -> None:
        try:
            creationflags = (
                subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
            self.process = proc

            if proc.stdout is not None:
                for line in proc.stdout:
                    self.after(0, self.handle_line, line)

            proc.wait()
            code = proc.returncode
            if code == 0:
                self.after(
                    0, self._finish_ui, "● Tamamlandı", "#2ecc71", "\n✔ İşlem tamamlandı.\n"
                )
            else:
                self.after(
                    0,
                    self._finish_ui,
                    f"● Durdu (kod {code})",
                    "#e74c3c",
                    f"\n✖ Süreç sonlandı (kod {code}).\n",
                )
        except FileNotFoundError:
            self.after(
                0,
                self._finish_ui,
                "● Hata",
                "#e74c3c",
                "\n✖ Python/Ultralytics bulunamadı. Sanal ortamı kontrol et.\n",
            )
        except Exception as e:
            self.after(0, self._finish_ui, "● Hata", "#e74c3c", f"\n✖ Hata: {e}\n")

    def _finish_ui(self, status_text: str, color: str, log_msg: str) -> None:
        self.is_training = False
        self.process = None
        self.start_btn.configure(state="normal")
        self.test_vid_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.status_badge.configure(text=status_text, text_color=color)
        self.append_log(log_msg)

    def stop_training(self) -> None:
        if self.process is not None and self.is_training:
            self.process.terminate()
            self.append_log("\n■ Kullanıcı tarafından durdurma istendi...\n")

    def open_runs_folder(self) -> None:
        runs_dir = os.path.join(os.getcwd(), "runs", "detect")
        os.makedirs(runs_dir, exist_ok=True)
        if sys.platform == "win32":
            startfile = getattr(os, "startfile", None)
            if callable(startfile):
                startfile(runs_dir)
        else:
            subprocess.Popen(["xdg-open", runs_dir])

    def on_close(self) -> None:
        if self.process is not None and self.is_training:
            if messagebox.askyesno("Çıkış", "İşlem devam ediyor. Durdurup çıkılsın mı?"):
                self.process.terminate()
                self.destroy()
        else:
            self.destroy()


if __name__ == "__main__":
    app = YoloTrainerApp()
    app.mainloop()