import os
import json
import shutil
import argparse
import numpy as np
from sklearn.model_selection import GroupShuffleSplit

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(os.path.dirname(BASE_DIR))

# Keep Ultralytics config in a writable local dir
YOLO_CFG_DIR = os.path.join(BASE_DIR, "dataset", ".ultralytics")
os.makedirs(YOLO_CFG_DIR, exist_ok=True)
os.environ.setdefault("YOLO_CONFIG_DIR", YOLO_CFG_DIR)

from ultralytics import YOLO

CLASS_NAMES = ["aadhaar_number", "dob", "gender", "name", "address"]


def prepare_yolo_dataset(out_dir: str, max_train_per_group: int = 2) -> str:
    """
    Collects all labeled Aadhaar image/label pairs, splits 80/10/10 by base
    card prefix via GroupShuffleSplit (zero cross-split leakage), and writes
    a YOLOv8 data.yaml with semantic field names.
    """
    yaml_path = os.path.join(out_dir, "data.yaml")

    pairs = []
    for split in ["train", "test"]:
        img_dir = os.path.join(BASE_DIR, "dataset", "real", split, "images")
        lbl_dir = os.path.join(REPO_ROOT, "dataset", "real", split, "labels")
        if not os.path.exists(img_dir) or not os.path.exists(lbl_dir):
            continue
        for fname in sorted(os.listdir(lbl_dir)):
            if not fname.endswith(".txt"):
                continue
            stem = os.path.splitext(fname)[0]
            img_path = os.path.join(img_dir, stem + ".jpg")
            lbl_path = os.path.join(lbl_dir, fname)
            if os.path.exists(img_path) and os.path.getsize(lbl_path) > 0:
                group_id = stem.split(".rf.")[0]
                pairs.append((group_id, img_path, lbl_path))

    if not pairs:
        raise RuntimeError("No labeled Aadhaar image/label pairs found.")

    indices = np.arange(len(pairs))
    groups = np.array([p[0] for p in pairs])

    gss_outer = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, temp_idx = next(gss_outer.split(indices, groups=groups))

    temp_groups = groups[temp_idx]
    gss_inner = GroupShuffleSplit(n_splits=1, test_size=0.5, random_state=42)
    val_rel, test_rel = next(gss_inner.split(temp_idx, groups=temp_groups))

    raw_train = [pairs[i] for i in train_idx]
    if max_train_per_group > 0:
        # Cap redundant Roboflow copies per card group while prioritizing rare class 4 (address)
        grouped = {}
        for g, ip, lp in raw_train:
            grouped.setdefault(g, []).append((g, ip, lp))
        dedup_train = []
        for g, items in grouped.items():
            has_addr = []
            other = []
            for item in items:
                with open(item[2], "r", encoding="utf-8") as lf:
                    cids = {ln.split()[0] for ln in lf if ln.strip()}
                if "4" in cids:
                    has_addr.append(item)
                else:
                    other.append(item)
            limit = max(max_train_per_group, 4) if has_addr else max_train_per_group
            dedup_train.extend((has_addr + other)[:limit])
        train_items = dedup_train
    else:
        train_items = raw_train

    splits = {
        "train": train_items,
        "valid": [pairs[temp_idx[i]] for i in val_rel],
        "test": [pairs[temp_idx[i]] for i in test_rel],
    }

    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)

    for split_name, items in splits.items():
        img_out = os.path.join(out_dir, split_name, "images")
        lbl_out = os.path.join(out_dir, split_name, "labels")
        os.makedirs(img_out, exist_ok=True)
        os.makedirs(lbl_out, exist_ok=True)
        for _, img_src, lbl_src in items:
            img_dst = os.path.join(img_out, os.path.basename(img_src))
            lbl_dst = os.path.join(lbl_out, os.path.basename(lbl_src))
            try:
                os.link(img_src, img_dst)
            except OSError:
                shutil.copy2(img_src, img_dst)
            try:
                os.link(lbl_src, lbl_dst)
            except OSError:
                shutil.copy2(lbl_src, lbl_dst)

        uniq = len(set(g for g, _, _ in items))
        print(f"[YOLO Dataset] {split_name}: {len(items)} images ({uniq} unique card groups)")

    yaml_content = (
        f"path: {out_dir.replace(os.sep, '/')}\n"
        f"train: train/images\n"
        f"val: valid/images\n"
        f"test: test/images\n\n"
        f"nc: {len(CLASS_NAMES)}\n"
        f"names: {CLASS_NAMES}\n"
    )
    with open(yaml_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)

    return yaml_path


def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8n Aadhaar layout detector")
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--patience", type=int, default=7)
    parser.add_argument("--max-per-group", type=int, default=2)
    args = parser.parse_args()

    yolo_data_dir = os.path.join(BASE_DIR, "dataset", "yolo_aadhaar")
    yaml_path = prepare_yolo_dataset(yolo_data_dir, max_train_per_group=args.max_per_group)

    base_weights = os.path.join(BASE_DIR, "yolov8n.pt")
    model = YOLO(base_weights if os.path.exists(base_weights) else "yolov8n.pt")

    runs_project = os.path.join(BASE_DIR, "detector", "runs")
    results = model.train(
        data=yaml_path,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        patience=args.patience,
        project=runs_project,
        name="aadhaar_layout",
        exist_ok=True,
        workers=0,
        cache="ram",
        fliplr=0.0,
        flipud=0.0,
        plots=True,
    )

    run_dir = os.path.join(runs_project, "aadhaar_layout")
    best_src = os.path.join(run_dir, "weights", "best.pt")
    weights_dir = os.path.join(BASE_DIR, "weights")
    os.makedirs(weights_dir, exist_ok=True)
    best_dst = os.path.join(weights_dir, "best.pt")
    shutil.copy2(best_src, best_dst)
    for artifact in ["results.csv", "results.png"]:
        art_src = os.path.join(run_dir, artifact)
        if os.path.exists(art_src):
            shutil.copy2(art_src, os.path.join(weights_dir, f"yolo_{artifact}"))
    print(f"[YOLO] Saved best weights to {best_dst}")

    # Evaluate on held-out leak-free test split
    best_model = YOLO(best_dst)
    test_metrics = best_model.val(
        data=yaml_path,
        split="test",
        imgsz=args.imgsz,
        batch=args.batch,
        project=runs_project,
        name="aadhaar_layout_test",
        exist_ok=True,
        workers=0,
        plots=True,
    )
    test_cm = os.path.join(runs_project, "aadhaar_layout_test", "confusion_matrix.png")
    if os.path.exists(test_cm):
        shutil.copy2(test_cm, os.path.join(weights_dir, "yolo_confusion_matrix.png"))

    summary = {
        "model": "yolov8n",
        "imgsz": args.imgsz,
        "epochs_configured": args.epochs,
        "classes": CLASS_NAMES,
        "test_metrics": {
            "precision": round(float(test_metrics.box.mp), 4),
            "recall": round(float(test_metrics.box.mr), 4),
            "mAP50": round(float(test_metrics.box.map50), 4),
            "mAP50_95": round(float(test_metrics.box.map), 4),
            "per_class_ap50": {
                name: round(float(ap), 4)
                for name, ap in zip(CLASS_NAMES, test_metrics.box.ap50)
            },
        },
    }

    metrics_path = os.path.join(weights_dir, "yolo_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("[YOLO] Held-out Test Metrics:")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
