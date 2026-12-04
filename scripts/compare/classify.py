"""Three classifiers for the item's material (metal / plastic / other), trained and scored the same way.

  yolo   Ultralytics YOLO classifier (yolo11n-cls), trained end to end on the crops.
  dino   the pipeline's classifier: frozen DINOv3 ViT-B patch-mean embeddings + a gallery of labelled crops and
         the pipeline's rule (k nearest, max_distance, min_margin; scripts/common/dino_classifier.py). "Training"
         is filling the gallery; the augmented copies of the crops go into it too.
  vit    a supervised transformer: google/vit-base-patch16-224 with a new 3-class head, all of it fine-tuned.

All three see the same crops (the box plus 15 %) and the same colour/geometry augmentation (`augment`), so the
difference is the model. `evaluate(...)` trains each on `train` and returns its predictions on `evaluate`.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

from data import CLASSES, Sample, crop

SORTABLE = (0, 1)


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    """accuracy; wrong bin = put into the metal or plastic bin when it is not that (the costly mistake);
    sorted right = a metal/plastic item that reached its own bin; macro F1."""
    from sklearn.metrics import f1_score

    y, p = np.asarray(y), np.asarray(p)
    bin_items = np.isin(y, SORTABLE)
    return {
        "n": int(len(y)),
        "accuracy": float(np.mean(y == p)),
        "wrong_bin": float(np.mean(np.isin(p, SORTABLE) & (p != y))),
        "sorted_right": float(np.mean(p[bin_items] == y[bin_items])) if bin_items.any() else None,
        "other_kept_out": float(np.mean(p[y == 2] == 2)) if (y == 2).any() else None,
        "macro_f1": float(f1_score(y, p, average="macro", labels=[0, 1, 2], zero_division=0)),
    }


def augment(seed: int | None = None):
    """The augmentation of all three classifiers (PIL in, PIL out): colour like the ACT training (brightness,
    contrast, saturation, hue, grayscale), plus what a crop can tolerate: scale, shift, rotation, flips, blur."""
    import torchvision.transforms as T

    return T.Compose([
        T.RandomResizedCrop(224, scale=(0.55, 1.0), ratio=(0.6, 1.6)),
        T.RandomHorizontalFlip(), T.RandomVerticalFlip(), T.RandomRotation(25),
        T.ColorJitter(0.35, 0.35, 0.5, 0.15), T.RandomGrayscale(0.12),
        T.RandomApply([T.GaussianBlur(5, (0.1, 1.5))], p=0.2),
    ])


def to_pil(crops):
    from PIL import Image

    return [Image.fromarray(c) for c in crops]


# ---------------------------------------------------------------- DINO gallery
class DinoKnn:
    def __init__(self, device: str, backbone: str, fallback: str | None, k=3, max_distance=0.4, min_margin=0.03,
                 aug_copies=4):
        from dino_classifier import Embedder

        self.embedder = Embedder(backbone, fallback, device, "mean")
        self.k, self.max_distance, self.min_margin, self.aug_copies = k, max_distance, min_margin, aug_copies
        self.cache: dict = {}  # sample -> (embedding, embeddings of the augmented copies or None)

    def embed(self, sample: Sample, with_aug: bool):
        key = (sample.path, tuple(sample.box or ()))
        plain, copies = self.cache.get(key, (None, None))
        if plain is None or (with_aug and copies is None):
            image = crop(sample)
            plain = self.embedder([image])[0]
            if with_aug:
                tf = augment()
                pil = to_pil([image])[0]
                copies = self.embedder([np.array(tf(pil)) for _ in range(self.aug_copies)])
            self.cache[key] = (plain, copies)
        return plain, copies

    def fit_predict(self, train: list[Sample], eval_samples: list[Sample]) -> np.ndarray:
        from dino_classifier import Gallery, decide

        embs, labels = [], []
        for s in train:
            plain, copies = self.embed(s, True)
            for e in [plain, *copies]:
                embs.append(e)
                labels.append(CLASSES[s.label])
        gallery = Gallery(np.array(embs), np.array(labels), np.array(labels), self.embedder.backbone)
        return np.array([CLASSES.index(decide(self.embed(s, False)[0], gallery, self.k, self.max_distance,
                                              self.min_margin).cls) for s in eval_samples])


# ---------------------------------------------------------------- fine-tuned ViT
def vit_fit_predict(train_imgs, train_y, eval_imgs, device, epochs=6, batch=32, lr=3e-5, seed=0,
                    name="google/vit-base-patch16-224") -> np.ndarray:
    import torch
    import torchvision.transforms as T
    from transformers import AutoModelForImageClassification

    torch.manual_seed(seed)
    model = AutoModelForImageClassification.from_pretrained(
        name, num_labels=3, ignore_mismatched_sizes=True, id2label=dict(enumerate(CLASSES)),
        label2id={c: i for i, c in enumerate(CLASSES)}).to(device)
    norm = T.Compose([T.ToTensor(), T.Normalize([0.5] * 3, [0.5] * 3)])
    tf_train = T.Compose([augment(), norm])
    tf_eval = T.Compose([T.Resize((224, 224)), norm])
    y = torch.tensor(train_y)
    counts = torch.bincount(y, minlength=3).float().clamp(min=1)
    loss_fn = torch.nn.CrossEntropyLoss(weight=(counts.sum() / (3 * counts)).to(device), label_smoothing=0.1)
    steps = epochs * int(np.ceil(len(train_imgs) / batch))
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.05)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=steps, pct_start=0.1)
    scaler = torch.amp.GradScaler(enabled=device == "cuda")
    model.train()
    for _ in range(epochs):
        order = np.random.default_rng(seed + _).permutation(len(train_imgs))
        for i in range(0, len(order), batch):
            idx = order[i:i + batch]
            x = torch.stack([tf_train(train_imgs[j]) for j in idx]).to(device)
            with torch.autocast(device, dtype=torch.float16, enabled=device == "cuda"):
                loss = loss_fn(model(pixel_values=x).logits.float(), y[idx].to(device))
            opt.zero_grad()
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            sched.step()
    model.eval()
    out = []
    with torch.inference_mode():
        for i in range(0, len(eval_imgs), 64):
            x = torch.stack([tf_eval(im) for im in eval_imgs[i:i + 64]]).to(device)
            out.append(model(pixel_values=x).logits.argmax(-1).cpu().numpy())
    del model
    torch.cuda.empty_cache()
    return np.concatenate(out)


# ---------------------------------------------------------------- YOLO classifier
def yolo_fit_predict(train_imgs, train_y, eval_imgs, workdir: Path, epochs=30, base="yolo11n-cls.pt") -> np.ndarray:
    from ultralytics import YOLO

    if workdir.exists():
        shutil.rmtree(workdir)
    for split, imgs, ys in (("train", train_imgs, train_y), ("val", train_imgs[:0], train_y[:0])):
        for c in CLASSES:
            (workdir / split / c).mkdir(parents=True, exist_ok=True)
        for i, (im, y) in enumerate(zip(imgs, ys)):
            im.save(workdir / split / CLASSES[y] / f"{i}.jpg", quality=95)
    # Ultralytics needs a val split to exist: a few training crops stand in, it is not used for any choice
    for i in range(min(len(train_imgs), 12)):
        train_imgs[i].save(workdir / "val" / CLASSES[train_y[i]] / f"{i}.jpg", quality=95)
    model = YOLO(base)
    model.train(data=str(workdir), epochs=epochs, imgsz=224, batch=32, project=str(workdir / "runs"), name="r",
                hsv_h=0.1, hsv_s=0.6, hsv_v=0.4, degrees=25, fliplr=0.5, flipud=0.5, scale=0.4, erasing=0.2,
                auto_augment="randaugment", patience=0, plots=False, verbose=False, workers=2, exist_ok=True)
    best = YOLO(str(workdir / "runs" / "r" / "weights" / "last.pt"))
    out = []
    for i in range(0, len(eval_imgs), 64):
        for r in best.predict([np.array(im)[:, :, ::-1] for im in eval_imgs[i:i + 64]], imgsz=224, verbose=False):
            out.append(CLASSES.index(best.names[int(r.probs.top1)]))
    del model, best
    return np.array(out)


def evaluate(models: list[str], train: list[Sample], evaluate_on: list[Sample], device: str, workdir: Path,
             dino: DinoKnn | None, epochs: dict) -> dict[str, np.ndarray]:
    """Predictions of each model, trained on `train`, on `evaluate_on`."""
    train_y = [s.label for s in train]
    out = {}
    for name in models:
        if name == "dino":
            out[name] = dino.fit_predict(train, evaluate_on)
            continue
        train_imgs = to_pil([crop(s) for s in train])
        eval_imgs = to_pil([crop(s) for s in evaluate_on])
        if name == "vit":
            out[name] = vit_fit_predict(train_imgs, train_y, eval_imgs, device, epochs=epochs.get("vit", 6))
        elif name == "yolo":
            out[name] = yolo_fit_predict(train_imgs, train_y, eval_imgs, workdir / "yolo_cls", epochs.get("yolo", 30))
    return out
