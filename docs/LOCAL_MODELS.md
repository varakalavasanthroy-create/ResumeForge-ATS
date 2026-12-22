# Opt-in local model adapters

Default analyze and optimize commands do not load embedding packages or call models. The separate intelligence CLI is opt-in. Model names and local model directories are explicit. No model download or pull endpoint is implemented. Default CI uses deterministic mock vectors and injected transports, with no models or credentials.

For a trusted local Ollama installation with an already installed embedding model, run `python -m resumeforge.intelligence semantic --resume examples/resume.txt --jd examples/optimization-jd.txt --model YOUR_INSTALLED_EMBEDDING_MODEL`. The default endpoint is http://127.0.0.1:11434. Only numeric HTTP loopback IP endpoints are accepted. Proxy settings and HTTP redirects are bypassed by a direct connection. Requests time out after 30 seconds and enforce byte limits. The adapter checks /api/show for remote model fields, rejects cloud-tagged model names, sets truncate=false for embedding input, and unloads model memory after calls. Configure the local Ollama service for offline operation and disable cloud functionality separately. A loopback endpoint cannot authenticate the behavior of a server operated outside your control.

For an existing local Sentence Transformers model directory, explicitly install the optional dependency with `pip install '.[semantic]'`, then use `--backend sentence-transformers --model /your/local/model-directory`. The loader uses CPU, local_files_only=True and trust_remote_code=False. Review the selected model weights and license separately. The optional framework is Apache-2.0 licensed and brings additional dependencies. The essential workflow does not require it. Model names without an existing directory are rejected. Missing models and provider errors are returned without changing providers.

Semantic input consists of nonempty lines, with a combined maximum of 128 unique lines and a maximum of 2000 characters per line. Oversized inputs are rejected. The output reports the closest statement for each supplied requirement line, cosine similarity and input hashes. The cache stores at most 256 strings per matcher instance in process memory. It is not persisted. Similarity requires contextual human review. It does not verify factual support or change eligibility, external checker results or the optimizer index. Real-model matching quality has not been benchmarked in this environment.

To select relevant verified evidence using an installed local chat model, run `python -m resumeforge.intelligence select --resume examples/resume.txt --jd examples/optimization-jd.txt --evidence examples/evidence.json --model YOUR_INSTALLED_CHAT_MODEL`. Structured output must contain only evidence_ids. Unsupported, unknown or duplicate IDs are rejected. Returned text is reconstructed from the original and verbatim scoped ledger claims. Source citation validation runs before the request. USER_CONFIRMED stays self-attested. Selection is a suggestion and is not automatically applied to a document or optimization checkpoint. Generation is capped at 512 tokens with temperature zero and seed 42. Server/model versions can affect reproducibility.

Routine unit tests exercise injected transports and a fake local loader without downloads. Later opt-in CI validated real CPU Sentence Transformers and loopback Ollama on synthetic text; see LIVE_MODEL_VALIDATION.md for actual outputs and revisions. A separate request-consented OpenAI adapter is mocked only (CLOUD_MODELS.md). General semantic quality benchmarks remain pending. The local dashboard now provides live job controls, independently of model inference.

Primary interface references are [Ollama embeddings](https://docs.ollama.com/api/embed), [Ollama chat](https://docs.ollama.com/api/chat) and [SentenceTransformer loading options](https://sbert.net/docs/package_reference/sentence_transformer/model.html).

## Checkpointed semantic scoring

Install the semantic extra and supply a trusted, self-contained CPU Sentence Transformers directory outside the output directory. Use the same model and options for resume-run, verify and rollback.

```sh
resumeforge optimize --resume examples/resume.txt --jd examples/optimization-jd.txt \
  --evidence examples/evidence.json --output private/semantic --policy multiobjective \
  --semantic-model /path/to/local-model --semantic-weight 0.2
```

Each job line takes the highest cosine similarity over original resume lines and selected, validated claims. Mean similarity maps from [−1, 1] to [0, 100]. At weight 0.2 the internal index combines 20% similarity and 80% of the configured multi-objective utility. A candidate must still add supported requirement coverage for its parent, preserve selected coverage and meet the minimum gain.

The combined number of resume lines, job lines and eligible claims is limited to 128, including duplicates. One private SQLite checkpoint caches up to 128 normalized vectors of at most 4096 components each. It pins model files, inputs, vectors, weight and method. Restart recomputes a probe, rechecks file and vector hashes and reconstructs recorded comparisons. Mismatches require a new run. No download, network provider, fallback or truncation is enabled. File hashing and CPU inference count toward elapsed time at search boundaries. A probe cannot establish general model quality. The optional synthetic model workflow also exercises this path when explicitly authorized.
