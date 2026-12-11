# Local model feasibility

Environment checked on 11 December 2026. Apple M3 Pro, 18 GiB unified memory, ARM64.
The initial disk check showed 19 GiB available and macOS memory pressure reported 44%
system-wide free memory. Ollama 0.40.21 detected Metal and reported 13.3 GiB GPU capacity.
Run one model at a time with a 4096-token context.

| Candidate | Published storage | Assessment |
| --- | ---: | --- |
| Llama 3.2 3B Q4_K_M | 2.0 GB | Cached and exercised on this Mac. English and Spanish are officially supported. Japanese requires separate review. |
| Qwen2.5 3B Q4 | 1.9 GB | Similar weight footprint with multilingual support. Runtime and quality remain unmeasured here. |
| Qwen2.5 7B Q4 | 4.7 GB | Candidate for a follow-up short-context pilot when memory pressure permits. Runtime and quality remain unmeasured here. |
| Qwen2.5 14B Q4 | 9.0 GB | Weights alone take half the installed memory. Defer while the Mac is shared. |

The weight sizes are disk measurements. Inference also uses a KV cache, runtime buffers,
and unified memory shared with other processes. The feasibility check on the cached 3B model
returned valid JSON in 3.82 seconds end to end on one synthetic pair. It assigned the intended
Exact label and cited a description absent from the input. Review rationale grounding independently
from label accuracy.

The multilingual E5 and mMARCO cross-encoder each have about 471 MB of safetensors weights
plus tokenizer files. Use the pinned revisions in the pilot configuration. The Llama model
uses the Llama 3.2 Community License and acceptable use policy.

Sources [Llama model and license](https://ollama.com/library/llama3.2:3b),
[Qwen Ollama tags](https://ollama.com/library/qwen2.5/tags),
[E5 model card](https://huggingface.co/intfloat/multilingual-e5-small),
[mMARCO model card](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1).

The project-specific uv environment with the optional neural extra occupies about 1.1 GiB.
The two neural checkpoints are in Hugging Face's shared cache. The verified ESCI pair
occupies about 1.1 GiB in this repository. Only redundant task-owned download chunks and
the partial catalogue copy were removed after the manifest checksum matched and the
owner approved the cleanup.
