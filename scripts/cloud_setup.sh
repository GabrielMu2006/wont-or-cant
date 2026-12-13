#!/usr/bin/env bash
# 云端 GPU（如 AutoDL / 阿里云 RTX 4090）一键初始化脚本
# 用法:
#   bash scripts/cloud_setup.sh
#   bash scripts/cloud_setup.sh --download-model
set -euo pipefail

DOWNLOAD_MODEL=false
for arg in "$@"; do
  case "$arg" in
    --download-model) DOWNLOAD_MODEL=true ;;
    *) echo "Unknown arg: $arg" >&2; exit 1 ;;
  esac
done

# 国内机器默认走 HuggingFace 镜像（外部已设置则不覆盖）
export HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"
echo "[setup] HF_ENDPOINT=${HF_ENDPOINT}"

# 如果在 AutoDL 上，优先把模型缓存放到数据盘 /root/autodl-tmp，避免撑爆系统盘
if [[ -d "/root/autodl-tmp" ]]; then
  BASE_CACHE="/root/autodl-tmp"
else
  BASE_CACHE="$(pwd)"
fi
export HF_HOME="${HF_HOME:-${BASE_CACHE}/hf_cache}"
MODEL_DIR="${MODEL_DIR:-${BASE_CACHE}/models/Qwen3-4B-Instruct-2507}"
mkdir -p "${HF_HOME}" "$(dirname "${MODEL_DIR}")"

echo "[setup] Installing package with GPU dependencies..."
if command -v uv >/dev/null 2>&1; then
  uv pip install --system -e ".[gpu,dev]"
else
  python -m pip install -U pip
  python -m pip install -e ".[gpu,dev]"
fi

echo "[setup] Checking CUDA & GPU..."
python - <<'PY'
import torch
print("PyTorch:", torch.__version__, "| CUDA available:", torch.cuda.is_available())
if torch.cuda.is_available():
    props = torch.cuda.get_device_properties(0)
    print(f"GPU[0]: {props.name} | VRAM: {props.total_memory / (1024**3):.1f} GB")
PY

echo "[setup] Running contract unit tests..."
pytest -v

if [[ "${DOWNLOAD_MODEL}" == "true" ]]; then
  echo "[setup] Downloading Qwen/Qwen3-4B-Instruct-2507 to ${MODEL_DIR} ..."
  python - <<PY
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="Qwen/Qwen3-4B-Instruct-2507",
    local_dir="${MODEL_DIR}",
    resume_download=True,
)
print("Model ready at: ${MODEL_DIR}")
PY
fi

echo "[setup] Done! Remember to shut down the rented GPU once results are synced."
