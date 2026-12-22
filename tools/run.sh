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
    export MFA_ROOT_DIR="$RUNNER_TEMP/mfa-data"
    conda run -p "$RUNNER_TEMP/mfa-env" mfa model download acoustic english_us_arpa
    conda run -p "$RUNNER_TEMP/mfa-env" mfa model download dictionary english_us_arpa
    sudo apt-get update -qq
    sudo apt-get install -y --no-install-recommends espeak-ng ffmpeg
    mkdir -p "$RUNNER_TEMP/mfa-corpus" "$RUNNER_TEMP/mfa-output"
    espeak-ng -v en-us -s 135 -w "$RUNNER_TEMP/mfa-voice.wav" "Learn beautiful words."
    ffmpeg -v error -i "$RUNNER_TEMP/mfa-voice.wav" -ar 16000 -ac 1 "$RUNNER_TEMP/mfa-corpus/lesson.wav"
    printf 'learn beautiful words\n' > "$RUNNER_TEMP/mfa-corpus/lesson.lab"
    conda run -p "$RUNNER_TEMP/mfa-env" mfa align "$RUNNER_TEMP/mfa-corpus" english_us_arpa english_us_arpa "$RUNNER_TEMP/mfa-output" --num_jobs 1 --clean
    python - "$RUNNER_TEMP/mfa-output/lesson.TextGrid" <<'PY'
import pathlib, sys, re, json, os
p = pathlib.Path(sys.argv[1])
s = p.read_text()
times = re.findall(r'xmin\s*=\s*([\d.]+)\s*\n\s*xmax\s*=\s*([\d.]+)\s*\n\s*text\s*=\s*"([^"]*)"', s)
words = [(float(a),float(b),w) for a,b,w in times if w in ("learn","beautiful","words")]
assert [w for a,b,w in words] == ["learn","beautiful","words"], words
assert all(b>a for a,b,w in words) and all(words[i][1]<=words[i+1][0]+0.001 for i in range(2)), words
line = "LBW_RESULT " + json.dumps({"stage":"mfa","status":"SMOKE_PASS","word_intervals":words})
print(line)
with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f: f.write(line+"\n")
PY
    ;;
  *) exit 2 ;;
esac
