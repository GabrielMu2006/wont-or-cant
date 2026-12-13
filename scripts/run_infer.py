"""CLI for zero-shot (direct/multi) or LoRA adapter inference on val/test/OOD JSONL."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from woc.modeling.infer import load_jsonl, run_hf_inference, run_mock_inference, write_jsonl


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 4-option logit inference.")
    parser.add_argument("--input", required=True, help="Input eval JSONL (e.g., data/data-v1-prelim/test_eval.jsonl)")
    parser.add_argument("--output", required=True, help="Output predictions JSONL")
    parser.add_argument("--backend", default="hf", choices=["hf", "mock"])
    parser.add_argument("--model", default="Qwen/Qwen3-4B-Instruct-2507", help="Model ID or local dir")
    parser.add_argument("--adapter", default=None, help="Optional LoRA adapter dir")
    parser.add_argument("--prompt-mode", default="train", choices=["direct", "multi", "train"])
    parser.add_argument("--mock-profile", default="direct", help="Mock profile name when --backend mock")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--dtype", default="bfloat16")
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()

    samples = load_jsonl(Path(args.input))
    if args.backend == "mock":
        preds = run_mock_inference(samples, profile=args.mock_profile, seed=args.seed)
        stats = {"backend": "mock", "profile": args.mock_profile, "num_samples": len(preds)}
    else:
        preds, stats = run_hf_inference(
            samples,
            model_path=args.model,
            adapter_path=args.adapter,
            prompt_mode=args.prompt_mode,
            batch_size=args.batch_size,
            dtype_name=args.dtype,
        )
    write_jsonl(Path(args.output), preds)
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
