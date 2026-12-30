"""Build a small, public phrase book on dtm-home or with the local Pinecone emulator.

No app imports this module. Only the two lists in probes/references.json are embedded.
"""

import argparse
import hashlib
import json
import math
import re
import time
import urllib.request
from pathlib import Path

from checks.hints import BOOK, MODEL, REVISION, namespace
from mind.model import ask_connector

FILES = {
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "onnx/model_quint8_avx2.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
}


def download(folder: Path):
    folder.mkdir(exist_ok=True, parents=True)
    for name, digest in FILES.items():
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(32_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"unexpected contents of {name}")
        (folder / Path(name).name).write_bytes(data)


def embed(folder: Path, sentences: list[str]) -> list:
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for name, digest in FILES.items():
        if hashlib.sha256((folder / Path(name).name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"expected the pinned {name}")
    tokens = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokens.enable_padding()
    batch = tokens.encode_batch(sentences)
    ids = np.array([r.ids for r in batch], dtype=np.int64)
    mask = np.array([r.attention_mask for r in batch], dtype=np.int64)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    encoder = ort.InferenceSession(str(folder / "model_quint8_avx2.onnx"), options, providers=["CPUExecutionProvider"])
    states = encoder.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
    # Masked mean pooling. Pinecone's cosine index normalizes both sides.
    return ((states * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)).tolist()


def endpoint(index: str) -> str:
    if not re.fullmatch("[a-z0-9][a-z0-9-]{0,44}", index):
        raise ValueError("expected a Pinecone index name")
    answer = ask_connector("pinecone")
    connector = answer.get("connector") or {}
    if answer.get("match") != "connected" or connector.get("provider") != "pinecone":
        raise ConnectionError("no Pinecone connector for this Sprite")
    return connector["gateway_base_url"].rstrip("/") + "/indexes/" + index


def prepare(folder: Path) -> dict:
    """Run the encoder on a developer machine. The Sprite only needs the resulting public vectors."""
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    vectors = embed(folder, [*book["facts"].values(), *book["cues"]])
    return {"namespace": namespace(), "vectors": vectors}


def build(prepared: dict, index: str | None) -> dict:
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    facts, cues = book["facts"], book["cues"]
    vectors = prepared["vectors"]
    if (prepared["namespace"] != namespace() or len(vectors) != len(facts) + len(cues)
            or any(len(v) != 384 or not all(type(x) in (int, float) and math.isfinite(x) for x in v) for v in vectors)):
        raise ValueError("expected 384-dimensional vectors for the current public book")
    url = endpoint(index) if index is not None else "http://127.0.0.1:15081"
    headers = {"Content-Type": "application/json"}
    if index is None:
        headers["Api-Key"] = "pclocal"
    # A new book cannot retrieve deleted or stale examples from a previous run.
    space = namespace()

    def post(path, **body):
        data = json.dumps({"namespace": space, **body}).encode()
        request = urllib.request.Request(url + path, data, headers, method="POST")
        with urllib.request.urlopen(request, timeout=12) as answer:
            return json.load(answer)

    records = [{"id": key, "values": vector} for key, vector in zip(facts, vectors[:len(facts)], strict=True)]
    if post("/vectors/upsert", vectors=records).get("upsertedCount") != len(records):
        raise RuntimeError("incomplete Pinecone upsert")
    # Pinecone is eventually consistent. Verify all IDs are searchable before scoring.
    for _ in range(20):
        seen = post("/query", vector=vectors[0], topK=len(records))["matches"]
        if {r["id"] for r in seen} == set(facts):
            break
        time.sleep(1)
    else:
        raise RuntimeError("Pinecone did not finish indexing the book")

    hits = {}
    for cue, vector in zip(cues, vectors[len(facts):], strict=True):
        first, second = post("/query", vector=vector, topK=2)["matches"]
        hits[cue] = [[r["id"], round(r["score"], 4)] for r in (first, second)]
    return {"source": "Fly Pinecone connector" if index else "Pinecone Local", "model": MODEL,
            "revision": REVISION, "namespace": space, "hits": hits}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Encode the public facts and clues for a Pinecone refresh.")
    parser.add_argument("model_dir", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--download", action="store_true", help="download the pinned model and tokenizer first")
    args = parser.parse_args()
    if args.download:
        download(args.model_dir)
    prepared = prepare(args.model_dir)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(prepared, f, allow_nan=False)
