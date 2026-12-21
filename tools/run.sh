#!/usr/bin/env bash
set -euo pipefail
stage="$1"
export HF_HOME="$RUNNER_TEMP/hf"
export HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4
unset HF_TOKEN HUGGING_FACE_HUB_TOKEN || true
free -h
df -h "$RUNNER_TEMP"
python3 -m venv "$RUNNER_TEMP/lbw-venv"
source "$RUNNER_TEMP/lbw-venv/bin/activate"
pip install --disable-pip-version-check --no-cache-dir 'huggingface_hub>=0.34,<3' pillow
case "$stage" in
  coder-*|deepseek|qwen*-vl)
    mkdir -p "$RUNNER_TEMP/llama"
    curl -fL --retry 2 --max-time 180 https://github.com/ggml-org/llama.cpp/releases/download/b13559/llama-b13559-bin-ubuntu-x64.tar.gz -o "$RUNNER_TEMP/llama.tar.gz"
    echo "d631ae492143ce7c059d2625c33a729a91aa22a75b2c14392dee2ccea6b79ecb  $RUNNER_TEMP/llama.tar.gz" | sha256sum -c -
    tar -xzf "$RUNNER_TEMP/llama.tar.gz" -C "$RUNNER_TEMP/llama"
    export LLAMA_SERVER="$(find "$RUNNER_TEMP/llama" -type f -name llama-server -print -quit)"
    test -x "$LLAMA_SERVER"
    export LD_LIBRARY_PATH="$(dirname "$LLAMA_SERVER"):${LD_LIBRARY_PATH:-}"
    "$LLAMA_SERVER" --version
    python tools/benchmark.py "$stage"
    ;;
  florence)
    pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu
    pip install --no-cache-dir 'transformers==4.56.2' accelerate safetensors
    python tools/benchmark.py "$stage"
    ;;
  manim)
    sudo apt-get update -qq
    sudo apt-get install -y --no-install-recommends libcairo2-dev libpango1.0-dev pkg-config ffmpeg
    pip install --no-cache-dir manim
    manim --version
    manim -ql --disable_caching --media_dir "$RUNNER_TEMP/manim" tools/scene.py Lift
    output="$(find "$RUNNER_TEMP/manim" -name Lift.mp4 -print -quit)"
    test -s "$output"
    ffprobe -v error -show_entries format=duration,size -of json "$output"
    echo 'LBW_RESULT {"stage":"manim","status":"SMOKE_PASS"}' | tee -a "$GITHUB_STEP_SUMMARY"
    ;;
  vosk)
    sudo apt-get update -qq
    sudo apt-get install -y --no-install-recommends espeak-ng ffmpeg unzip
    pip install --no-cache-dir vosk
    curl -fL --retry 2 --max-time 180 https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip -o "$RUNNER_TEMP/vosk.zip"
    unzip -q "$RUNNER_TEMP/vosk.zip" -d "$RUNNER_TEMP"
    export VOSK_MODEL="$RUNNER_TEMP/vosk-model-small-en-us-0.15"
    espeak-ng -v en-us -s 135 -w "$RUNNER_TEMP/voice.wav" "Learn beautiful words."
    ffmpeg -v error -i "$RUNNER_TEMP/voice.wav" -ar 16000 -ac 1 "$RUNNER_TEMP/voice16.wav"
    python tools/benchmark.py vosk
    ;;
  mfa)
    # Separate conda environment; public pretrained acoustic model and dictionary only.
    command -v conda || { echo "LBW_RESULT MFA_BLOCKED_NO_CONDA"; exit 1; }
    conda create -y -p "$RUNNER_TEMP/mfa-env" --override-channels -c conda-forge montreal-forced-aligner
    conda run -p "$RUNNER_TEMP/mfa-env" mfa version
    echo 'LBW_RESULT {"stage":"mfa","status":"INSTALL_PASS_ALIGNMENT_PENDING"}' | tee -a "$GITHUB_STEP_SUMMARY"
    ;;
  *) exit 2 ;;
esac
