#!/usr/bin/env bash
# Build a Strata pack from a Qwen4-35B-A3B GSQ-RCO GGUF shard.
#
#   scripts/strata/prep-pack.sh <shard1.gguf> <out-dir> [strata-tools-dir]
#
# The pack is what the engine loads instead of the whole GGUF: a dense trunk
# (trunk40.gguf), an expert pack, a routing profile and the native MTP layer
# extracted from blk.40. Expect ~4x the shard size in free disk (shard + trunk
# + pack + MTP) and 30-40 minutes on a 6-core CPU.
#
# Tested with Strata v0.2.30 (engine 0.1.79) and
# https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B-GSQ-RCO-GGUF
set -euo pipefail

SHARD="${1:?usage: prep-pack.sh <shard1.gguf> <out-dir> [strata-tools-dir]}"
OUT="${2:?usage: prep-pack.sh <shard1.gguf> <out-dir> [strata-tools-dir]}"
TOOLS="${3:-$HOME/strata-tools/terminal/tools}"

mkdir -p "$OUT"

echo "[1/4] split trunk (drops the PLE table and the MTP head)"
python3 "$TOOLS/qwen4_split_gguf.py" --gguf "$SHARD" --out "$OUT/trunk40.gguf"

echo "[2/4] pack experts"
python3 "$TOOLS/iq_pack.py" --gguf "$OUT/trunk40.gguf" --out "$OUT/pack" --compat-bf16

echo "[3/4] routing profile"
python3 "$TOOLS/make_profile.py" --no-base --n-layer 40 --n-expert 256 --out "$OUT/expert-profile.bin"

echo "[4/4] native MTP layer (blk.40)"
python3 "$TOOLS/qwen4_mtp_rt.py" --gguf "$SHARD" --out "$OUT/mtp-rt-blk40" --experts native

echo "PREP_OK: $OUT"
