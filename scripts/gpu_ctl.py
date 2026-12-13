"""Zero-dependency UCloud Compshare (优云智算) GPU instance controller for AI agents.

Reads credentials strictly from local `.env` (gitignored) or environment variables.
NEVER hardcode or commit API keys into the repository!

Required .env keys:
    COMPSHARE_PUBLIC_KEY=...
    COMPSHARE_PRIVATE_KEY=...
    COMPSHARE_INSTANCE_ID=uhost-...
    COMPSHARE_REGION=cn-bj2
    COMPSHARE_ZONE=cn-bj2-01   # optional for status, auto-discovered if omitted

Commands:
    python scripts/gpu_ctl.py status
    python scripts/gpu_ctl.py start [--wait]
    python scripts/gpu_ctl.py stop [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE_URL = "https://api.compshare.cn"


def load_dotenv(env_path: Path = ROOT / ".env") -> dict[str, str]:
    vals: dict[str, str] = {}
    if env_path.exists():
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    for k in (
        "COMPSHARE_PUBLIC_KEY",
        "COMPSHARE_PRIVATE_KEY",
        "COMPSHARE_INSTANCE_ID",
        "COMPSHARE_REGION",
        "COMPSHARE_ZONE",
        "COMPSHARE_BASE_URL",
    ):
        if os.environ.get(k):
            vals[k] = os.environ[k]
    return vals


def sign_ucloud_params(params: dict[str, Any], private_key: str) -> str:
    """Compute UCloud/Compshare SHA1 OpenAPI signature."""
    parts: list[str] = []
    for k in sorted(params.keys()):
        v = params[k]
        if v is None:
            continue
        if isinstance(v, bool):
            v_str = "true" if v else "false"
        else:
            v_str = str(v)
        parts.append(f"{k}{v_str}")
    parts.append(private_key)
    return hashlib.sha1("".join(parts).encode("utf-8")).hexdigest()


def call_api(
    action: str,
    params: dict[str, Any],
    *,
    public_key: str,
    private_key: str,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"Action": action, "PublicKey": public_key}
    for k, v in params.items():
        if v is not None and v != "":
            payload[k] = v
    payload["Signature"] = sign_ucloud_params(payload, private_key)

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        base_url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "woc-gpu-ctl"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} calling {action}: {body}") from exc


def describe_instance(cfg: dict[str, str]) -> dict[str, Any]:
    pub = cfg["COMPSHARE_PUBLIC_KEY"]
    priv = cfg["COMPSHARE_PRIVATE_KEY"]
    base_url = cfg.get("COMPSHARE_BASE_URL") or DEFAULT_BASE_URL
    inst_id = cfg["COMPSHARE_INSTANCE_ID"]
    region = cfg.get("COMPSHARE_REGION", "")
    zone = cfg.get("COMPSHARE_ZONE", "")

    # Try configured region first, then common North China / Compshare regions if not found
    candidate_regions = [r for r in [region, "cn-bj2", "cn-wlcb", "cn-sh2", ""] if r is not None]
    seen: set[str] = set()
    last_resp: dict[str, Any] = {}
    for reg in candidate_regions:
        if reg in seen:
            continue
        seen.add(reg)
        params: dict[str, Any] = {"UHostIds.0": inst_id}
        if reg:
            params["Region"] = reg
        if zone and reg == region:
            params["Zone"] = zone
        resp = call_api(
            "DescribeCompShareInstance",
            params,
            public_key=pub,
            private_key=priv,
            base_url=base_url,
        )
        last_resp = resp
        if resp.get("RetCode") == 0:
            items = resp.get("UHostSet") or resp.get("DataSet") or resp.get("InstanceSet") or []
            if items:
                return {"region_used": reg, "instance": items[0], "raw": resp}
    return {"region_used": region, "instance": None, "raw": last_resp}


def main() -> int:
    parser = argparse.ArgumentParser(description="Control UCloud Compshare GPU instance via OpenAPI.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Query instance status, region/zone, and IP info")
    p_start = sub.add_parser("start", help="Power on the GPU instance")
    p_start.add_argument("--wait", action="store_true", help="Wait until state becomes Running")
    p_stop = sub.add_parser("stop", help="Power off the GPU instance to stop GPU billing")
    p_stop.add_argument("--yes", action="store_true", help="Confirm no other teammate is using GPU")
    args = parser.parse_args()

    cfg = load_dotenv()
    for req_key in ("COMPSHARE_PUBLIC_KEY", "COMPSHARE_PRIVATE_KEY", "COMPSHARE_INSTANCE_ID"):
        if not cfg.get(req_key):
            print(f"Missing {req_key} in local .env or environment.", file=sys.stderr)
            return 1

    pub = cfg["COMPSHARE_PUBLIC_KEY"]
    priv = cfg["COMPSHARE_PRIVATE_KEY"]
    base_url = cfg.get("COMPSHARE_BASE_URL") or DEFAULT_BASE_URL
    inst_id = cfg["COMPSHARE_INSTANCE_ID"]

    info = describe_instance(cfg)
    inst = info["instance"]

    if args.cmd == "status":
        if inst is None:
            print(json.dumps(info["raw"], indent=2, ensure_ascii=False))
            return 1
        summary = {
            "UHostId": inst.get("UHostId", inst_id),
            "Name": inst.get("Name"),
            "State": inst.get("State"),
            "Region": info["region_used"] or inst.get("Region"),
            "Zone": inst.get("Zone"),
            "GPU": inst.get("GPU"),
            "CPU": inst.get("CPU"),
            "MemoryMB": inst.get("Memory"),
            "ChargeType": inst.get("ChargeType"),
            "IPSet": inst.get("IPSet"),
            "SSH": inst.get("SSHLoginCommand") or inst.get("SshLoginCommand"),
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0

    zone = (inst.get("Zone") if inst else None) or cfg.get("COMPSHARE_ZONE", "")
    # In UCloud/Compshare, Zone is "<region>-<num>" (e.g. "cn-wlcb-01" -> Region "cn-wlcb")
    derived_region = "-".join(zone.split("-")[:2]) if zone and zone.count("-") >= 2 else ""
    region = derived_region or info["region_used"] or cfg.get("COMPSHARE_REGION", "")

    if args.cmd == "start":
        if inst and inst.get("State") == "Running":
            print(f"[gpu_ctl] Instance {inst_id} is already Running.")
            return 0
        resp = call_api(
            "StartCompShareInstance",
            {"Region": region, "Zone": zone, "UHostId": inst_id},
            public_key=pub,
            private_key=priv,
            base_url=base_url,
        )
        print(json.dumps(resp, indent=2, ensure_ascii=False))
        if resp.get("RetCode") != 0:
            return 1
        if args.wait:
            for _ in range(40):
                time.sleep(5)
                cur = describe_instance(cfg)["instance"]
                st = cur.get("State") if cur else "Unknown"
                print(f"[gpu_ctl] Waiting... State={st}")
                if st == "Running":
                    return 0
        return 0

    if args.cmd == "stop":
        if not args.yes:
            print(
                "[gpu_ctl] Refusing to stop without --yes. Verify nvidia-smi has no teammate jobs first!",
                file=sys.stderr,
            )
            return 2
        if inst and inst.get("State") == "Stopped":
            print(f"[gpu_ctl] Instance {inst_id} is already Stopped.")
            return 0
        resp = call_api(
            "StopCompShareInstance",
            {"Region": region, "Zone": zone, "UHostId": inst_id},
            public_key=pub,
            private_key=priv,
            base_url=base_url,
        )
        print(json.dumps(resp, indent=2, ensure_ascii=False))
        return 0 if resp.get("RetCode") == 0 else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
