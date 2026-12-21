# LBW AI Model Benchmark

Independent research for original educational animation. Public source only; no private lesson files, credentials, uploads, or production publishing integrations.

## Execution
GitHub standard public Ubuntu CPU runners only. The initial push of the benchmark workflow starts a bounded matrix automatically. Manual dispatch is available for targeted reruns. No recurring schedule, GPU, premium runner, cache, or uploaded artifact. Each job uses an isolated ephemeral runner, with a timeout and at most two concurrent jobs. Model downloads use public Hugging Face repositories with anonymous access. RAM/disk guards may block oversized weights before downloading.

| Stage | Purpose |
| --- | --- |
| coder-7b | Qwen2.5-Coder 7B, Q4_K_M |
| coder-14b | Qwen2.5-Coder 14B, Q4_K_M |
| coder-30b | Qwen3-Coder 30B A3B, Q4_K_M; likely resource-blocked |
| deepseek | DeepSeek-R1-Distill-Qwen-1.5B Q4_K_M |
| qwen25-vl | Qwen2.5-VL 3B GGUF vision |
| qwen3-vl | Qwen3-VL 2B GGUF vision |
| florence | Florence-2 base native Transformers CPU |
| manim | Original authored animation render |
| vosk | Synthetic English speech recognition |
| mfa | Montreal Forced Aligner installation and version check (alignment pending) |

## Evidence and safety
Read Actions job logs and job summaries for LBW_RESULT records. Only a real successful output check is a smoke pass. An install pass is not an alignment pass; a smoke pass is not a production quality approval. Resource-blocked stages are not installed. Model output is treated as inert data; no arbitrary generated code, model-repository Python, pickled model weights, or remote-code trust. No deployment to Oracle or YouTube. Model files exist only for the duration of the job. Record results before rerunning completed stages.
