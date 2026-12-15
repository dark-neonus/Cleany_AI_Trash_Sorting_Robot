"""Material of an item crop from a frozen DINO encoder: metal, plastic or other.

No training: the encoder turns a crop into an embedding, and the crop is compared with a stored
gallery of labelled crops (scripts/tools/build_gallery.sh). Unknown items are the ones far from
everything known, so the open-ended `other` class needs no examples (examples help, though: a
gallery may also hold `other` crops).

Decision rule (cost-aware: a wrong item in a bin contaminates it, a recyclable in the mixed bin
only loses one item):

    d_c    = mean cosine distance to the k nearest gallery crops of class c
    best   = the class with the smallest d_c
    metal or plastic only if best is one of them, d_best < max_distance and the runner-up
    class is at least min_margin farther; otherwise other.

Softmax confidence is not used for rejection: it stays high on unknown inputs.

The backbone is a config entry. DINOv3 is gated on the Hugging Face Hub (accept its licence on
the model page while logged in); if it cannot be downloaded, the fallback (DINOv2 with
registers, same size) is used and a warning says so. A gallery only works with the backbone it
was built with, which is stored in it.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from box_logic import SORTABLE


class Embedder:
    """Frozen DINO ViT: RGB crops -> L2-normalised embeddings.

    pooling "cls": the class token; "mean": the mean of the patch tokens (no class or register
    tokens). `backbone` names both (e.g. "facebook/dinov3-vitb16-pretrain-lvd1689m+mean"), so a
    gallery built one way is refused by an embedder of the other.
    """

    def __init__(self, backbone: str, fallback: str | None = None, device: str = "cpu", pooling: str = "cls"):
        import torch
        from transformers import AutoImageProcessor, AutoModel

        self.torch = torch
        self.device = device
        try:
            self.processor = AutoImageProcessor.from_pretrained(backbone)
            self.model = AutoModel.from_pretrained(backbone)
            self.backbone = backbone
        except OSError as error:  # gated (401/403), offline, or no such repo
            if not fallback:
                raise
            warnings.warn(f"Cannot load {backbone} ({str(error).splitlines()[0][:120]}). Using {fallback}. "
                          f"For DINOv3, accept its licence at https://huggingface.co/{backbone} "
                          f"and log in with `hf auth login`.", stacklevel=2)
            self.processor = AutoImageProcessor.from_pretrained(fallback)
            self.model = AutoModel.from_pretrained(fallback)
            self.backbone = fallback
        self.model = self.model.to(device).eval()
        if pooling not in ("cls", "mean"):
            raise ValueError(f"pooling must be cls or mean, not {pooling!r}")
        self.pooling = pooling
        if pooling == "mean":
            self.backbone += "+mean"

    @classmethod
    def from_config(cls, config: dict, device: str) -> "Embedder":
        """From the classifier: section of config/box_pipeline.yaml."""
        return cls(config["backbone"], config.get("fallback_backbone"), device, config.get("pooling", "cls"))

    def __call__(self, crops_rgb: list[np.ndarray], batch_size: int = 32) -> np.ndarray:
        if not crops_rgb:
            return np.zeros((0, self.model.config.hidden_size), dtype=np.float32)
        out = []
        with self.torch.inference_mode():
            for i in range(0, len(crops_rgb), batch_size):
                inputs = self.processor(images=list(crops_rgb[i:i + batch_size]), return_tensors="pt").to(self.device)
                outputs = self.model(**inputs)
                if self.pooling == "mean":
                    first_patch = 1 + getattr(self.model.config, "num_register_tokens", 0)
                    pooled = outputs.last_hidden_state[:, first_patch:].mean(dim=1)
                elif getattr(outputs, "pooler_output", None) is not None:
                    pooled = outputs.pooler_output
                else:
                    pooled = outputs.last_hidden_state[:, 0]
                out.append(pooled.float().cpu().numpy())
        return normalise(np.concatenate(out))


def normalise(x: np.ndarray) -> np.ndarray:
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


@dataclass
class Gallery:
    embeddings: np.ndarray  # (N, D), L2-normalised
    labels: np.ndarray  # (N,) class names
    groups: np.ndarray  # (N,) where each crop came from (episode or item), for held-out evaluation
    backbone: str
    # Optional L2-regularised linear probe trained on the gallery embeddings (pure NumPy inference).
    # When present, decide() uses it instead of k-NN; older galleries without it keep using k-NN.
    probe_weights: np.ndarray | None = None  # (C, D)
    probe_bias: np.ndarray | None = None  # (C,)
    probe_classes: np.ndarray | None = None  # (C,) class names
    probe_threshold: float | None = None  # default min confidence for metal/plastic

    def save(self, path: Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        arrays = {"embeddings": self.embeddings, "labels": self.labels, "groups": self.groups,
                  "backbone": np.array(self.backbone)}
        if self.probe_weights is not None and self.probe_bias is not None and self.probe_classes is not None:
            arrays["probe_weights"] = self.probe_weights.astype(np.float32)
            arrays["probe_bias"] = self.probe_bias.astype(np.float32)
            arrays["probe_classes"] = np.asarray(self.probe_classes)
            if self.probe_threshold is not None:
                arrays["probe_threshold"] = np.array(float(self.probe_threshold), dtype=np.float32)
        np.savez_compressed(path, **arrays)

    @classmethod
    def load(cls, path: Path) -> "Gallery":
        data = np.load(Path(path), allow_pickle=False)
        probe_weights = data["probe_weights"] if "probe_weights" in data else None
        probe_bias = data["probe_bias"] if "probe_bias" in data else None
        probe_classes = data["probe_classes"] if "probe_classes" in data else None
        probe_threshold = float(data["probe_threshold"]) if "probe_threshold" in data else None
        return cls(data["embeddings"], data["labels"], data["groups"], str(data["backbone"]),
                   probe_weights, probe_bias, probe_classes, probe_threshold)

    def subset(self, mask: np.ndarray) -> "Gallery":
        return Gallery(self.embeddings[mask], self.labels[mask], self.groups[mask], self.backbone)


def fit_probe(embeddings: np.ndarray, labels: np.ndarray, c: float = 3.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit an L2-regularised balanced multinomial linear probe in PyTorch (no sklearn dependency).

    Minimises sum_i w_{y_i} * CE(W x_i + b, y_i) + 1/(2c) * ||W||_F^2 via L-BFGS (convex global optimum).
    Returns (weights (C, D), bias (C,), classes (C,)).
    """
    import torch

    classes, y_idx = np.unique(labels, return_inverse=True)
    x = torch.as_tensor(np.asarray(embeddings, dtype=np.float32))
    y = torch.as_tensor(y_idx, dtype=torch.long)
    counts = torch.bincount(y, minlength=len(classes)).float().clamp(min=1.0)
    sample_w = (len(y) / (len(classes) * counts))[y]

    d, n_cls = x.shape[1], len(classes)
    w = torch.zeros((n_cls, d), dtype=torch.float32, requires_grad=True)
    b = torch.zeros(n_cls, dtype=torch.float32, requires_grad=True)
    opt = torch.optim.LBFGS([w, b], lr=1.0, max_iter=200, line_search_fn="strong_wolfe")

    def closure():
        opt.zero_grad()
        logits = x @ w.T + b
        ce = torch.nn.functional.cross_entropy(logits, y, reduction="none")
        loss = (ce * sample_w).sum() + (0.5 / c) * (w * w).sum()
        loss.backward()
        return loss

    opt.step(closure)
    return w.detach().numpy().astype(np.float32), b.detach().numpy().astype(np.float32), classes


@dataclass
class Decision:
    cls: str
    distances: dict[str, float]
    reason: str


def decide(embedding: np.ndarray, gallery: Gallery, k: int, max_distance: float, min_margin: float,
           min_confidence: float | None = None) -> Decision:
    """Classify one (averaged) embedding: linear probe when stored in the gallery, else k-NN."""
    embedding = normalise(np.asarray(embedding, dtype=np.float32))
    if gallery.probe_weights is not None and gallery.probe_bias is not None and gallery.probe_classes is not None:
        logits = gallery.probe_weights @ embedding + gallery.probe_bias
        logits = logits - float(np.max(logits))
        exp = np.exp(logits)
        probs = exp / float(exp.sum())
        # 1 - p keeps the "smaller is closer" convention of Decision.distances for logs and UIs
        distances = {str(cls): round(float(1.0 - p), 4) for cls, p in zip(gallery.probe_classes, probs)}
        best_idx = int(np.argmax(probs))
        best = str(gallery.probe_classes[best_idx])
        p_best = float(probs[best_idx])
        threshold = min_confidence if min_confidence is not None else (gallery.probe_threshold or 0.60)
        if best not in SORTABLE:
            return Decision("other", distances, f"closest to {best} ({p_best:.2f})")
        if p_best < threshold:
            return Decision("other", distances, f"low confidence ({best} {p_best:.2f} < {threshold})")
        return Decision(best, distances, f"ok ({p_best:.2f})")

    distances = {}
    for cls in np.unique(gallery.labels):
        sims = gallery.embeddings[gallery.labels == cls] @ embedding
        nearest = np.sort(1.0 - sims)[:k]
        distances[str(cls)] = round(float(nearest.mean()), 4)
    if not distances:
        return Decision("other", distances, "empty gallery")
    ranked = sorted(distances, key=distances.get)
    best = ranked[0]
    if best not in SORTABLE:
        return Decision("other", distances, f"closest to {best}")
    if distances[best] >= max_distance:
        return Decision("other", distances, f"unlike anything known ({distances[best]:.3f} >= {max_distance})")
    if len(ranked) > 1 and distances[ranked[1]] - distances[best] < min_margin:
        return Decision("other", distances, f"{best} vs {ranked[1]} too close")
    return Decision(best, distances, "ok")


class Classifier:
    """Embedder + gallery + rule, with settings from config/box_pipeline.yaml (classifier:)."""

    def __init__(self, config: dict, device: str, project_root: Path):
        self.gallery = Gallery.load(project_root / config["gallery"])
        self.embedder = Embedder.from_config(config, device)
        if self.embedder.backbone != self.gallery.backbone:
            raise ValueError(f"The gallery was built with {self.gallery.backbone} but {self.embedder.backbone} "
                             f"is loaded: rebuild it with scripts/tools/build_gallery.sh")
        self.k = config.get("k", 5)
        self.max_distance = config["max_distance"]
        self.min_margin = config["min_margin"]
        self.min_confidence = config.get("min_confidence")

    def classify(self, crops_rgb: list[np.ndarray]) -> Decision:
        """One decision from all crops of one item (the settled frames): embeddings averaged."""
        if not crops_rgb:
            return Decision("other", {}, "no crop")
        mean = self.embedder(crops_rgb).mean(axis=0)
        return decide(mean, self.gallery, self.k, self.max_distance, self.min_margin, self.min_confidence)
