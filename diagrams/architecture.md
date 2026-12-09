# Architecture

```mermaid
flowchart TD
    A["Educator request<br/>(form, email, or GoHighLevel)"] --> B["n8n webhook"]
    B --> C{"Idempotency key<br/>already seen?"}
    C -- "yes, duplicate" --> D["Return the earlier result<br/>no new record"]
    C -- "no" --> E["Validate input and strip<br/>unnecessary personal data"]
    E --> F["Airtable: look up the<br/>role and district prompt"]
    F --> G["Pinecone: retrieve approved resources<br/>(district namespace)"]
    H[("Google Drive<br/>approved documents")] -. "indexed into" .-> G
    G --> I["AI wrapper node<br/>(provider and model come from config)"]
    I --> J{"Call succeeded?"}
    J -- "yes" --> K["Return the answer<br/>to the educator"]
    J -- "no, transient error" --> L["Retry with backoff<br/>(up to 3 times)"]
    L -- "success" --> K
    L -- "still failing" --> M["Fallback provider<br/>(same wrapper node)"]
    M -- "success" --> K
    M -- "fails too" --> N["Friendly error message<br/>to the educator"]
    K --> O["Write one row to the log table"]
    N --> O
    O -.- P["Logged: request ID, district ID, role, model,<br/>token counts, cost estimate, latency, status<br/>Request and response text are NOT stored"]
```

## Legend
- Solid arrows are the main request path; dotted lines only connect a source or a note and carry no request text.
- Diamonds are decisions; the cylinder is the Google Drive source of approved documents.
- The error branch is retry, then fallback provider, then friendly error; the log row holds metadata only.

## How the provider switch works
- **One wrapper:** Every AI call goes through the "AI wrapper node", which is one n8n sub-workflow. It takes a standard input (role prompt, user text, request ID, district ID) and returns a standard output (answer text, token counts, status).
- **Config, not code:** An Airtable settings table stores the primary provider and model, the fallback provider and model, and the output length limit. API keys stay in n8n credentials and are never stored in the table.
- **To switch:** Edit the config row (provider and model), make sure the wrapper has an adapter branch for that provider, run the saved sample prompts, then watch the log table for errors, cost and latency. To roll back, put the old values back in the row.
- **Fallback:** If the primary provider keeps failing after the retries, the same wrapper calls the fallback provider from the config, so a provider outage does not stop educators.
