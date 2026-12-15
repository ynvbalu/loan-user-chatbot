"""Optional CPU reranking for verified policy passages."""

import hashlib
import math
from pathlib import Path
from threading import Lock

from src.core.turn_deadline import remaining
from .strategy import StrategyUnavailable

MODEL_DIR = Path(__file__).resolve().parents[2] / "var" / "minilm"
# cross-encoder/ms-marco-MiniLM-L6-v2 at 233902d25c440f23af6f7d6e94d2946bac0bee0a
ASSETS = {
    "model.onnx": "5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}


class MiniLM:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        for name, expected in ASSETS.items():
            with (MODEL_DIR / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Unexpected model file")
        self.tokenizer = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
        self.tokenizer.enable_padding()
        self.tokenizer.no_truncation()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.session = ort.InferenceSession(str(MODEL_DIR / "model.onnx"), options,
                                            providers=["CPUExecutionProvider"])

    def __call__(self, question: str, pool: list[dict]) -> list[float]:
        import numpy as np

        scores = []
        for start in range(0, len(pool), 8):
            remaining()
            pairs = [(question, " ".join(hit[field] for field in ("document_id", "title", "heading", "text")))
                     for hit in pool[start:start + 8]]
            batch = self.tokenizer.encode_batch(pairs)
            if any(len(item.ids) > 512 for item in batch):
                raise ValueError("Model context exceeded")
            inputs = {
                "input_ids": np.asarray([item.ids for item in batch], dtype=np.int64),
                "attention_mask": np.asarray([item.attention_mask for item in batch], dtype=np.int64),
                "token_type_ids": np.asarray([item.type_ids for item in batch], dtype=np.int64),
            }
            remaining()
            logits = self.session.run(None, inputs)[0]
            if logits.shape != (len(batch), 1):
                raise ValueError("Unexpected model output")
            scores.extend(logits[:, 0].tolist())
        return scores


_load_lock = Lock()
_scorer: MiniLM | None = None


def load_scorer() -> MiniLM:
    """Load once per process on demand, before spending a query embedding."""
    global _scorer
    with _load_lock:
        remaining()
        if _scorer is None:
            try:
                _scorer = MiniLM()
            except TimeoutError:
                raise
            except Exception as exc:
                raise StrategyUnavailable("Local reranker could not be loaded") from exc
    remaining()
    return _scorer


def rerank(question: str, pool: list[dict], scorer: MiniLM) -> list[dict]:
    """Return a stable permutation of the verified union. Ties keep fusion order."""
    scores = scorer(question, pool)
    if len(scores) != len(pool) or not all(math.isfinite(s) for s in scores):
        raise ValueError("Invalid reranking scores")
    order = sorted(range(len(pool)), key=scores.__getitem__, reverse=True)
    return [dict(pool[i], rank=rank) for rank, i in enumerate(order, 1)]
