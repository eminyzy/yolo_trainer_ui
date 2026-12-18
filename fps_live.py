import argparse
import os
import sys
import time
import cv2
from ultralytics import YOLO


def parse_args():
    parser = argparse.ArgumentParser(description="YOLO video test ve canli FPS olcumu")
    parser.add_argument("--model", type=str, required=True, help="Egitilmis .pt model yolu")
    parser.add_argument("--source", type=str, required=True, help="Giris videosu yolu")
    parser.add_argument("--output", type=str, required=True, help="Cikti klasoru")
    parser.add_argument("--imgsz", type=int, default=768, help="Cikarim goruntu boyutu")
    parser.add_argument("--conf", type=float, default=0.35, help="Guven esigi")
    return parser.parse_args()


def main():
    args = parse_args()

    if not os.path.isfile(args.model):
        print(f"[HATA] Model dosyasi bulunamadi: {args.model}", flush=True)
        sys.exit(1)

    if not os.path.isfile(args.source):
        print(f"[HATA] Giris videosu bulunamadi: {args.source}", flush=True)
        sys.exit(1)

    os.makedirs(args.output, exist_ok=True)

    model = YOLO(args.model)
    cap = cv2.VideoCapture(args.source)
    if not cap.isOpened():
        print(f"[HATA] Video acilamadi: {args.source}", flush=True)
        sys.exit(1)

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    src_fps = cap.get(cv2.CAP_PROP_FPS)
    out_fps = src_fps if src_fps and src_fps > 1 else 30.0

    base_name = os.path.splitext(os.path.basename(args.source))[0]
    out_path = os.path.join(args.output, f"{base_name}_fps_test.mp4")

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_path, fourcc, out_fps, (width, height))

    frame_idx = 0
    fps_smooth = 0.0
    t_start = time.perf_counter()

    print(f"[BASLADI] Cikti: {out_path}", flush=True)

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            t0 = time.perf_counter()
            results = model.predict(
                source=frame,
                imgsz=args.imgsz,
                conf=args.conf,
                verbose=False,
            )
            dt = max(time.perf_counter() - t0, 1e-6)
            inst_fps = 1.0 / dt
            fps_smooth = inst_fps if fps_smooth == 0.0 else (0.85 * fps_smooth + 0.15 * inst_fps)

            annotated = results[0].plot()
            cv2.putText(
                annotated,
                f"FPS: {fps_smooth:.1f}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (0, 255, 0),
                2,
                cv2.LINE_AA,
            )

            writer.write(annotated)
            frame_idx += 1

            if frame_idx % 30 == 0:
                print(f"Frame {frame_idx} | Anlik FPS: {inst_fps:.1f} | Ort. FPS: {fps_smooth:.1f}", flush=True)
    finally:
        cap.release()
        writer.release()

    elapsed = max(time.perf_counter() - t_start, 1e-6)
    avg_total_fps = frame_idx / elapsed
    print(f"[TAMAMLANDI] Toplam kare: {frame_idx} | Genel FPS: {avg_total_fps:.1f} | Dosya: {out_path}", flush=True)


if __name__ == "__main__":
    main()