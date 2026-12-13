"""CLI entrypoint to generate a versioned Won't or Can't? dataset from configs/sim_*.yaml."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from woc.sim.dataset import generate_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description="Build versioned scene-family dataset.")
    parser.add_argument("--config", default="configs/sim_v1.yaml", help="Path to sim YAML config")
    parser.add_argument("--out", default="data", help="Root output directory (default: data)")
    args = parser.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    manifest = generate_dataset(cfg, output_root=Path(args.out))
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
