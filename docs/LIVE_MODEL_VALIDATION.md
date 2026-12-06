# Live local model validation

[Live synthetic CI run 47656107058](https://github.com/varakalavasanthroy-create/ResumeForge-ATS/actions/runs/47656107058) completed successfully. The [recorded output](../examples/live-local-models.json) contains actual versions, model revisions, weight and container digests, similarities and the scoped selected statement.

Sentence Transformers all-MiniLM-L6-v2 and Ollama all-minilm both ranked the Python pipeline statement above the bakery distractor for the Python software requirement. Measured cosine similarities were 0.5483086859858217 and 0.5484554982866243 respectively. Ollama qwen2.5:0.5b selected the existing Python evidence ID and retained its exact scope and text. These are two synthetic smoke comparisons, not a general model accuracy benchmark or an ATS score.

The run used CPU inference, one Torch thread, a container limited to two CPUs and 3 GB, cloud disabled, and zero paid calls. It took 64.48 seconds after dependency installation, including public model and container downloads. It sent only fixed synthetic text to a loopback Ollama port. No user document was read or uploaded.

Default tests use mocks and never download models. The separate Live synthetic local models workflow is explicitly opt-in through workflow dispatch; its development branch trigger verifies this addition. It downloads public model weights and a container. The script requires RESUMEFORGE_LIVE_SYNTHETIC=1, records versions, and stops/removes only the container it created. It is QA, not a service launched on the user's computer.

Follow the official [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) and [local FAQ](https://docs.ollama.com/faq). The [Sentence Transformers model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), [Ollama all-minilm](https://ollama.com/library/all-minilm) and [qwen2.5:0.5b](https://ollama.com/library/qwen2.5:0.5b) identify Apache-2.0 licenses for these selected models. Weights are not distributed with ResumeForge.

Sentence inputs that exceed the model token limit are rejected instead of silently truncated. Model output remains a suggestion and never changes source verification status. Model selection does not provide evidence of factual truth.
