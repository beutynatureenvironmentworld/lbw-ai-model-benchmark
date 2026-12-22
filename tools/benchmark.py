"""Bounded public-model CPU smoke tests. No generated code is executed."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

GIB = 1024**3
MODELS = {
    "coder-7b": ("Qwen/Qwen2.5-Coder-7B-Instruct-GGUF", "Q4_K_M", "coder"),
    "coder-14b": ("Qwen/Qwen2.5-Coder-14B-Instruct-GGUF", "Q4_K_M", "coder"),
    "coder-30b": ("unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF", "Q2_K", "coder"),
    "deepseek": ("lmstudio-community/DeepSeek-R1-Distill-Qwen-1.5B-GGUF", "Q4_K_M", "reasoning"),
    "qwen25-vl": ("ggml-org/Qwen2.5-VL-3B-Instruct-GGUF", "Q4_K_M", "vision"),
    "qwen3-vl": ("ggml-org/Qwen3-VL-2B-Instruct-GGUF", "Q8_0", "vision"),
}

def report(status, **data):
    result = {"stage": sys.argv[1], "status": status, **data}
    line = json.dumps(result, ensure_ascii=True)
    print("LBW_RESULT", line, flush=True)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write("### Benchmark result\n\n```json\n" + line + "\n```\n")

def headroom(n, path):
    mem = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) * 1024
    disk = shutil.disk_usage(path).free
    print(f"Required {n/GIB:.2f} GiB; RAM available {mem/GIB:.2f}; disk free {disk/GIB:.2f}", flush=True)
    return n <= min(mem - 3*GIB, disk - 2*GIB)

def image():
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (384, 256), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((40, 55, 190, 205), fill="red")
    d.rectangle((225, 55, 345, 205), fill="blue")
    return im

def gguf(stage):
    from huggingface_hub import HfApi, hf_hub_download
    import io
    repo, quant, kind = MODELS[stage]
    info = HfApi().model_info(repo, files_metadata=True, token=False)
    files = [s for s in info.siblings if s.rfilename.lower().endswith(".gguf")]
    # Prefer one complete file; never download both a monolith and its shards.
    pattern = re.compile(r"[-_]" + re.escape(quant.lower()) + r"(?:-\d{5}-of-\d{5})?\.gguf$")
    weights = [s for s in files if pattern.search(s.rfilename.lower()) and "mmproj" not in s.rfilename.lower()]
    singles = [s for s in weights if not re.search(r"-\d{5}-of-\d{5}\.gguf$", s.rfilename)]
    if singles:
        if len(singles) != 1:
            raise RuntimeError("Ambiguous complete model files")
        weights = singles
    elif weights:
        shards = [re.search(r"-(\d{5})-of-(\d{5})\.gguf$", s.rfilename) for s in weights]
        if any(m is None for m in shards) or len({m[2] for m in shards}) != 1 or sorted(int(m[1]) for m in shards) != list(range(1, int(shards[0][2])+1)):
            raise RuntimeError("Incomplete or ambiguous model shards")
    if not weights:
        raise RuntimeError("No matching quantization")
    if kind == "vision":
        proj = sorted([s for s in files if "mmproj" in s.rfilename.lower()], key=lambda s: ("f16" not in s.rfilename.lower(), s.size or 0))
        if not proj:
            raise RuntimeError("No vision projector")
        weights += proj[:1]
    if any(not s.size for s in weights):
        raise RuntimeError("Unknown file size; refusing download")
    n = sum(s.size for s in weights)
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as tmp:
        if not headroom(n, tmp):
            report("BLOCKED_HEADROOM", model=repo, revision=info.sha, size=n)
            return
        downloaded = []
        t = time.monotonic()
        for s in weights:
            p = Path(hf_hub_download(repo, s.rfilename, revision=info.sha, token=False, cache_dir=tmp))
            with p.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            expected = getattr(s.lfs, "sha256", None)
            if expected and expected != digest:
                raise RuntimeError("Model checksum mismatch")
            downloaded.append((s.rfilename, str(p), digest))
            print("Model file", s.rfilename, digest, flush=True)
        download_seconds = round(time.monotonic()-t, 2)
        model = sorted([x for x in downloaded if "mmproj" not in x[0].lower()])[0][1]
        cmd = [os.environ["LLAMA_SERVER"], "-m", model, "-c", "2048", "-t", "4", "-ngl", "0", "--host", "127.0.0.1", "--port", "8080"]
        if kind == "vision":
            cmd += ["--mmproj", next(x[1] for x in downloaded if "mmproj" in x[0].lower())]
        t = time.monotonic()
        log = Path(tmp)/"server.log"
        with log.open("w") as f:
            proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
            try:
                for _ in range(300):
                    if proc.poll() is not None:
                        raise RuntimeError("Model server exited")
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=2) as res:
                            if res.status == 200:
                                break
                    except OSError:
                        time.sleep(1)
                else:
                    raise RuntimeError("Model loading timeout")
                load_seconds = round(time.monotonic()-t, 2)
                if kind == "coder":
                    prompt = 'A person lifts a box for two seconds. Return only an object with action, object, and numeric duration (seconds). Use lowercase values and the dictionary base form of the action verb (not a conjugated verb). No markdown.'
                elif kind == "reasoning":
                    prompt = "What is 7 + 5? Give the final answer as a number."
                else:
                    b = io.BytesIO()
                    image().save(b, format="PNG")
                    prompt = [{"type":"text","text":"What color is the circle and what color is the square? Answer briefly."},{"type":"image_url","image_url":{"url":"data:image/png;base64,"+base64.b64encode(b.getvalue()).decode()}}]
                req = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", data=json.dumps({"messages":[{"role":"user","content":prompt}],"max_tokens":256,"temperature":0}).encode(), headers={"Content-Type":"application/json"})
                t = time.monotonic()
                with urllib.request.urlopen(req, timeout=600) as response:
                    result = json.load(response)
                answer = result["choices"][0]["message"].get("content") or ""
                if kind == "coder":
                    try:
                        ok = json.loads(answer) == {"action":"lift","object":"box","duration":2}
                    except ValueError:
                        ok = False
                elif kind == "reasoning":
                    ok = bool(re.search(r"\b12\b", answer))
                else:
                    ok = bool(re.search(r"red.{0,35}circle|circle.{0,35}red", answer, re.I|re.S) and re.search(r"blue.{0,35}square|square.{0,35}blue", answer, re.I|re.S))
                report("SMOKE_PASS" if ok else "OUTPUT_CHECK_FAILED", model=repo, revision=info.sha, files=downloaded, download_seconds=download_seconds, load_seconds=load_seconds, inference_seconds=round(time.monotonic()-t,2), output=answer, usage=result.get("usage"))
                if not ok:
                    raise RuntimeError("Output check did not pass")
            finally:
                proc.terminate()
                try: proc.wait(timeout=10)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
                print(log.read_text(errors="replace")[-5000:])

def florence():
    import torch
    from huggingface_hub import HfApi
    from transformers import AutoProcessor, Florence2ForConditionalGeneration
    repo = "florence-community/Florence-2-base-ft"
    info = HfApi().model_info(repo, files_metadata=True, token=False)
    n = sum(s.size or 0 for s in info.siblings if s.rfilename.endswith(".safetensors"))
    if not n or not headroom(n, os.environ["RUNNER_TEMP"]):
        report("BLOCKED_HEADROOM_OR_WEIGHTS", model=repo, revision=info.sha)
        return
    torch.set_num_threads(4)
    processor = AutoProcessor.from_pretrained(repo, revision=info.sha, trust_remote_code=False, token=False)
    model = Florence2ForConditionalGeneration.from_pretrained(repo, revision=info.sha, use_safetensors=True, trust_remote_code=False, token=False).eval()
    im = image()
    t = time.monotonic()
    with torch.inference_mode():
        generated = model.generate(**processor(text="<DETAILED_CAPTION>", images=im, return_tensors="pt"), max_new_tokens=96, num_beams=3)
    raw = processor.batch_decode(generated, skip_special_tokens=False)[0]
    parsed = processor.post_process_generation(raw, task="<DETAILED_CAPTION>", image_size=im.size)
    output = str(parsed.get("<DETAILED_CAPTION>", ""))
    ok = bool(re.search(r"\bred\b", output, re.I) and re.search(r"\bblue\b", output, re.I) and re.search(r"circle|round|oval", output, re.I) and re.search(r"square|rectangle", output, re.I))
    report("SMOKE_PASS" if ok else "OUTPUT_CHECK_FAILED", model=repo, revision=info.sha, inference_seconds=round(time.monotonic()-t,2), output=output)
    if not ok:
        raise RuntimeError("Caption did not describe both shapes and colors")

def vosk():
    import wave
    from vosk import Model, KaldiRecognizer
    wav = os.environ["RUNNER_TEMP"] + "/voice16.wav"
    with wave.open(wav, "rb") as f:
        recognizer = KaldiRecognizer(Model(os.environ["VOSK_MODEL"]), f.getframerate())
        results = []
        while data := f.readframes(4000):
            if recognizer.AcceptWaveform(data):
                results.append(json.loads(recognizer.Result())["text"])
        results.append(json.loads(recognizer.FinalResult())["text"])
    output = " ".join(results)
    ok = "beautiful" in output and "words" in output
    report("SMOKE_PASS" if ok else "OUTPUT_CHECK_FAILED", output=output)
    if not ok:
        raise RuntimeError("Expected words missing")

if __name__ == "__main__":
    stage = sys.argv[1]
    try:
        if stage in MODELS: gguf(stage)
        elif stage == "florence": florence()
        elif stage == "vosk": vosk()
        else: raise ValueError(stage)
    except Exception as exc:
        report("FAILED", error=str(exc))
        raise
