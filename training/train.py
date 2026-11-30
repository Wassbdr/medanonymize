"""Fine-tune a French encoder for token classification on the synthetic samples.

    python -m training.train --names DIR --out DIR

`DIR` for `--names` holds the two unmodified INSEE files listed in `training.data.SOURCES`.
The encoder is camembert-base (MIT), pinned by revision. Nothing is uploaded.
"""

from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

from training.data import LABELS, Sample, build

ENCODER_ID = "almanach/camembert-base"
ENCODER_REVISION = "a75967561c78f2aa81cc41045378d3b4ee25af9e"
MAX_TOKENS = 256
STRIDE = 64
TAGS = ("O", *(f"{prefix}-{label}" for label in LABELS for prefix in "BI"))


def encode(samples: list[Sample], tokenizer) -> list[dict]:
    """Windows of at most MAX_TOKENS sub-words with one BIO tag per sub-word."""
    index = {tag: i for i, tag in enumerate(TAGS)}
    rows = []
    for sample in samples:
        batch = tokenizer(sample.text, return_offsets_mapping=True, truncation=True,
                          max_length=MAX_TOKENS, stride=STRIDE, return_overflowing_tokens=True)
        for ids, offsets in zip(batch["input_ids"], batch["offset_mapping"], strict=True):
            tags = []
            for start, end in offsets:
                tag = -100
                if end > start:
                    tag = 0
                    for begin, stop, label in sample.entities:
                        if start < stop and end > begin:
                            # The sentencepiece marker may sit one character before the entity.
                            first = start <= begin or (start == begin + 1)
                            tag = index[f"{'B' if first else 'I'}-{label}"]
                            break
                tags.append(tag)
            rows.append({"input_ids": ids, "labels": tags})
    return rows


def train(rows: list[dict], tokenizer, *, epochs: float, batch_size: int, rate: float,
          seed: int, threads: int):
    import torch
    from transformers import AutoModelForTokenClassification

    torch.manual_seed(seed)
    torch.set_num_threads(threads)
    model = AutoModelForTokenClassification.from_pretrained(
        ENCODER_ID, revision=ENCODER_REVISION, num_labels=len(TAGS),
        id2label=dict(enumerate(TAGS)), label2id={tag: i for i, tag in enumerate(TAGS)})
    rng = random.Random(seed)
    # Batches of similar length keep padding, and CPU time, low.
    rows = sorted(rows, key=lambda row: len(row["input_ids"]))
    batches = [rows[i:i + batch_size] for i in range(0, len(rows), batch_size)]
    steps = int(len(batches) * epochs)
    optimizer = torch.optim.AdamW(model.parameters(), lr=rate, weight_decay=0.01)
    warmup = max(1, steps // 10)
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda step: min((step + 1) / warmup, max(0.0, (steps - step) / (steps - warmup))))
    model.train()
    step, started = 0, time.perf_counter()
    while step < steps:
        rng.shuffle(batches)
        for batch in batches:
            if step >= steps:
                break
            width = max(len(row["input_ids"]) for row in batch)
            ids = torch.full((len(batch), width), tokenizer.pad_token_id)
            labels = torch.full((len(batch), width), -100)
            for i, row in enumerate(batch):
                ids[i, :len(row["input_ids"])] = torch.tensor(row["input_ids"])
                labels[i, :len(row["labels"])] = torch.tensor(row["labels"])
            loss = model(input_ids=ids, attention_mask=(ids != tokenizer.pad_token_id).long(),
                         labels=labels).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            schedule.step()
            optimizer.zero_grad()
            step += 1
            if step % 25 == 0:
                print(f"step {step}/{steps} loss {loss.item():.4f} "
                      f"{time.perf_counter() - started:.0f}s", flush=True)
    model.eval()
    return model


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--names", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--per-template", type=int, default=40)
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--rate", type=float, default=5e-5)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--validation", type=Path,
                        help="JSON list of dev template identifiers left out of training")
    args = parser.parse_args()

    from transformers import AutoTokenizer

    exclude = frozenset(json.loads(args.validation.read_text())) if args.validation else frozenset()
    samples = build(args.names, per_template=args.per_template, seed=args.seed, exclude=exclude)
    tokenizer = AutoTokenizer.from_pretrained(ENCODER_ID, revision=ENCODER_REVISION)
    rows = encode(samples, tokenizer)
    print(f"{len(samples)} samples, {len(rows)} windows, "
          f"{sum(len(row['input_ids']) for row in rows)} sub-words", flush=True)
    model = train(rows, tokenizer, epochs=args.epochs, batch_size=args.batch_size,
                  rate=args.rate, seed=args.seed, threads=args.threads)
    args.out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.out)
    tokenizer.save_pretrained(args.out)
    (args.out / "training.json").write_text(json.dumps({
        "encoder": ENCODER_ID, "revision": ENCODER_REVISION, "samples": len(samples),
        "windows": len(rows), "epochs": args.epochs, "batch_size": args.batch_size,
        "rate": args.rate, "seed": args.seed, "per_template": args.per_template,
        "validation_templates": sorted(exclude),
    }, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
