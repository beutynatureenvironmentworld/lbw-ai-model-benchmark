# LBW AI Model Benchmark

Independent research for original educational animation. Public source only; no private lesson files, credentials, uploads, or production publishing integrations.

## Execution
GitHub standard public Ubuntu CPU runners only. A push of the benchmark workflow starts the outstanding stages only. Manual dispatch is available for targeted reruns; the default matrix is only the 14B follow-up stage. No recurring schedule, GPU, premium runner, cache, or uploaded artifact. Each job uses an isolated ephemeral runner, with a timeout and at most two concurrent jobs. Model downloads use public Hugging Face repositories with anonymous access. RAM/disk guards may block oversized weights before downloading.

| Stage | Purpose |
| --- | --- |
| coder-7b | Qwen2.5-Coder 7B, Q4_K_M |
| coder-14b | Qwen2.5-Coder 14B, Q4_K_M |
| coder-30b | Qwen3-Coder 30B A3B, Q2_K fallback; subject to the same resource guard |
| deepseek | DeepSeek-R1-Distill-Qwen-1.5B Q4_K_M |
| qwen25-vl | Qwen2.5-VL 3B GGUF vision |
| qwen3-vl | Qwen3-VL 2B GGUF vision |
| florence | Florence-2 base-ft native Transformers CPU |
| manim | Original authored animation render |
| vosk | Synthetic English speech recognition |
| mfa | Montreal Forced Aligner synthetic speech word alignment and timestamp checks |

## Evidence and safety
Read Actions job logs and job summaries for LBW_RESULT records. Only a real successful output check is a smoke pass. An install pass is not an alignment pass; a smoke pass is not a production quality approval. Resource-blocked stages are not installed. Model output is treated as inert data; no arbitrary generated code, model-repository Python, pickled model weights, or remote-code trust. No deployment to Oracle or YouTube. Model files exist only for the duration of the job. Record results before rerunning completed stages.

## Checkpoint — 2026-12-22

- [Initial run](https://github.com/beutynatureenvironmentworld/lbw-ai-model-benchmark/actions/runs/50742657507): verified log-level smoke passes for coder-7b, deepseek, qwen3-vl, qwen25-vl, manim, vosk. MFA installed but alignment was untested. Florence tokenizer failed; 14B selection double-counted monolithic and split files; 30B Q4 exceeded RAM.
- [Targeted repair run](https://github.com/beutynatureenvironmentworld/lbw-ai-model-benchmark/actions/runs/51026704739): Florence, 30B and MFA passed; 14B loaded and inferred but failed exact JSON check. Native converted Florence checkpoint, unique GGUF selection, Q2_K 30B fallback, MFA word-alignment test. No completed stages rerun. Standard public CPU only; no model storage or cache retained; no production deployment.
- Oracle Hyderabad remains a lightweight controller: observed 2.5 GiB filesystem free and about 619 MiB RAM available. ModelScope existing 2-vCPU/16-GB studio is sleeping; do not assume installation or persistent availability.

### Verified repair results
- Florence-2 base-ft: native CPU inference 3.5s, caption recognized red circle and blue rectangle.
- Qwen3-Coder 30B Q2_K: weights 10.49 GiB, available RAM 14.71 GiB, checksum verified; inference 8.06s, exact JSON passed. Q4 is still resource-blocked.
- MFA: word intervals learn 0.00–0.36s, beautiful 0.42–0.94s, words 0.97–1.52s; passed.
- Qwen2.5-Coder 14B Q4_K_M: 8.37 GiB, loaded/inferred in 10.74s, exact JSON failed because action was conjugated. [One follow-up](https://github.com/beutynatureenvironmentworld/lbw-ai-model-benchmark/actions/runs/51027469045) with explicit base-form requirement, same check: SMOKE_PASS, 14.35s inference, correct exact JSON.

All ten benchmark stages now have a verified smoke pass across the three linked runs. No further automatic benchmark run is needed; the workflow has no schedule. Do not edit workflow merely to repeat completed stages. These are ephemeral CPU research tests, not durable installations or production QA validation. Qwen3-Coder Q2_K is a lower-precision fallback and needs more representative accuracy tests before deployment.
