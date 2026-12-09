# Future requirement: local-first hybrid AI (deferred)

**Status: recorded for a future milestone; no provider integration is implemented by this document.** Do not expand the current remediation, Windows owner-testing or release milestone to install models, add provider packages, call cloud APIs or change AI workflows.

## Existing integration points observed

- `leadlift/ai/provider.py` defines `AIProvider`, `AIProviderConfig`, `ExtractionResult` and provider error types. The interface covers extraction, classification, missing-information detection, next-action suggestions, health checks and model info.
- `leadlift/ai/ollama.py` implements `OllamaProvider`, reads `ollama_host`, `ollama_model` and `ollama_timeout`, and performs local-model HTTP calls.
- `leadlift/ai/processor.py` accepts an injected `AIProvider`, otherwise constructs the current Ollama provider. This constructor injection is the cleanest existing seam for future provider selection without changing customer storage or orchestration callers.
- `leadlift/config.py` currently has provider-specific Ollama settings; it does not yet have a provider registry, per-task routing, privacy consent or secure cloud-credential abstraction.
- Inquiry, customer, business configuration and conversation context remain owned by LEADLIFT repositories and models. Provider changes must not migrate or rebuild this context.
- The current `ExtractionResult.raw_response` field and processing error recording need a future privacy/logging review before accepting remote provider output or retaining raw provider payloads.

## Decisions to preserve

1. **Local-first and local-only default.** Keep local Ollama-compatible inference as the default. The application must still support non-AI workflows and local inference without any cloud account or API key.
2. **Provider-neutral application boundary.** Business workflows call a provider-neutral request/response contract, not vendor SDKs or HTTP formats. Existing `AIProvider` injection is a starting seam; a future version should separate generic task orchestration from provider adapters and return validated structured results.
3. **Application-owned context.** LEADLIFT remains the source of truth for customer records, conversation history, business rules, consent and task results. Provider/model selection may change; application records and context do not.
4. **Non-secret configuration vs credentials.** Provider identifier, model name, endpoint, timeout, task policy and explicit local/remote classification may be ordinary validated configuration. API credentials belong only in the OS credential store under provider-scoped service/account names. Never place secrets in `.env`, database rows, source, provider names, URLs, logs or diagnostics.
5. **Explicit remote-data authorization.** Any provider classified as remote requires a clear user-visible notice describing which customer/context fields leave the machine and an explicit opt-in at an appropriate workspace/operation boundary. Missing consent, provider outage or invalid configuration must fail closed for remote dispatch.
6. **No silent cloud fallback.** Routing and fallback policies must be explicit, user-configured and task-scoped. If the chosen local model is unavailable, report that failure; do not transmit customer data to a cloud provider as a hidden retry. A configured cloud fallback still requires active external-data authorization.
7. **HTTPS and endpoint restrictions.** Cloud endpoints must use HTTPS with certificate validation and bounded timeouts. Custom compatible endpoints require explicit configuration, validation and a privacy classification; do not accept arbitrary URLs from customer content. Local inference endpoints remain loopback/private by default and are subject to SSRF/private-network policies.
8. **Capability and schema normalization.** Future adapters advertise supported tasks/capabilities and map responses into provider-neutral typed results. Validate/sanitize output before application storage or use; treat prompts and model outputs as untrusted.
9. **Privacy-preserving observability.** Log provider ID, model ID, task, timing, status, token/usage counters when returned, and a non-sensitive request correlation ID. Do not log API keys, raw customer prompts, raw responses or provider exception payloads by default. Usage/cost accounting is a metadata extension point, not permission to retain content.
10. **Separate selection from business logic.** A future task policy maps tasks (inquiry analysis, qualification, response drafting, follow-up recommendations, BI) to configured provider/model/capabilities. The processor should remain responsible for validated workflows; routing chooses an adapter before the request, not through fallback after a privacy decision.

## Future connection shape (not implemented)

A later milestone may add a validated `AIRequest` carrying task, structured LEADLIFT context, output schema and authorization decision; a provider-neutral `AIResponse` carrying validated result, model/provider identifiers, timing and optional usage metadata; a registry/factory for `local_ollama`, compatible local providers and separately packaged cloud adapters; and a policy/routing layer that resolves explicit task mappings. The selected adapter receives only the minimum authorized context. Cloud credentials are fetched just in time from the secure key-management abstraction and are never copied into request logs or persisted with customer records.

The current `AIProvider` ABC is task-shaped but has no generic request envelope, provider registry, capability description, authorization context, redacted telemetry contract, retries/fallback policy or external-consent boundary. Prefer extending through adapters and injected policies rather than importing vendor SDKs into `AIProcessor` or customer repository code.

## Deferred until a separately authorized AI milestone

- Provider registry, generic request/response schemas and capability negotiation.
- Task-level model selection, fallback/routing UI and configuration migration.
- OpenAI, Anthropic, Gemini or other cloud adapters, credentials and endpoint clients.
- Additional local inference adapters beyond the current Ollama implementation.
- Explicit external-data consent UI and policy enforcement at service boundaries.
- Cloud HTTPS endpoint allowlisting, cost/usage tracking, rate limiting and redacted observability.
- Provider-specific prompt/output tests and real local/cloud integration tests.

No AI dependencies or provider connections were added for this requirement. Existing local Ollama behavior is unchanged. The release remediation's existing finding that remote `OLLAMA_HOST` can send inquiry context remains applicable until a separate consent/transport-policy implementation is completed.
