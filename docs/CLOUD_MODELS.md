# Optional cloud evidence selector

The default optimizer and web dashboard make no cloud inference calls. The optional OpenAI selector is a separate Python module, disabled by a zero-attempt default. It selects existing accepted evidence IDs and renders their exact claims with their scope. It does not generate new factual wording, certify documents or produce an external ATS score.

Implementation follows the official [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) and [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs). The fixed HTTPS endpoint is api.openai.com/v1/responses, with no tools, redirects, proxy configuration, automatic retries or fallback models. Structured JSON is independently checked after receipt. Refusals, incomplete responses, unsupported IDs and malformed output are rejected.

## Review before transmitting

Run the prepare action with explicit local inputs and model:

    python -m resumeforge.cloud prepare --resume private/resume.txt --jd private/jd.txt --evidence private/evidence.json --model MODEL

This prints the exact request and a consent SHA-256 without making a network request. The payload contains private text; do not save it in public logs. Review it and the provider's current terms, retention policies and prices. The store flag is false, but this does not promise zero provider retention.

Only a separate select action with --consent-sha256 DIGEST, --allow-calls 1 and --api-key-env YOUR_KEY_VARIABLE can transmit. A change to any request text, evidence, model or structured schema invalidates that digest. Keep the key in an explicitly chosen environment variable. Never put it in a resume, configuration JSON or command-line value.

A permitted attempt counts against the limit even if the network fails. The maximum output is 512 tokens and the maximum body is 300 KB. The call limit bounds attempts, not dollars. Set a provider-side spend limit separately. This adapter is not connected to optimizer.cost; that optimizer remains zero-cost only.

## Verification status

Automated tests inject mock responses and HTTPS connections. They verify consent before transmission, zero default calls, quota/error behavior, bounded attempts and factual reconstruction. No real cloud request, paid inference or private upload has been made. Live verification requires an authorized key, explicit request consent and a spending decision. Gemini and Claude adapters are not implemented.
