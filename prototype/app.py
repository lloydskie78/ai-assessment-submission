"""Educator assistant prototype. Mock mode by default; AI_MODE=live calls Anthropic."""
import logging
import os
import time

ROLES = {
    "teacher": "You help a K-12 teacher. Be classroom-practical: lesson ideas and "
               "parent communication. Never ask for student names or IDs.",
    "principal": "You help a school principal. Focus on school-level decisions: "
                 "staff matters and policy. Never ask for student names or IDs.",
    "superintendent": "You help a district superintendent. Focus on district-level "
                      "budget, board reporting and compliance. Never ask for student names or IDs.",
}
MOCK_REPLIES = {
    "teacher": "Try a 10-minute warm-up, one guided example, then a short exit ticket. "
               "I can also draft a friendly note to parents.",
    "principal": "Share a one-page summary with staff first, collect feedback for a week, "
                 "then update the written school policy.",
    "superintendent": "Prepare a budget impact summary and a compliance checklist "
                      "for the next board meeting.",
}

MAX_RETRIES = 3  # retries after the first attempt (waits 1s, 2s, 4s)
# Matched by class name so tests run without the SDK installed.
# name -> (kind, friendly message, retry?)
KNOWN_ERRORS = {
    "AuthenticationError": ("auth", "Sign-in to the AI service failed. Please check the API key setup.", False),
    "PermissionDeniedError": ("permission", "This key is not allowed to use that model or feature.", False),
    "RateLimitError": ("rate_limit", "The AI service is busy right now. Please try again shortly.", True),
    "APITimeoutError": ("timeout", "The AI service took too long to answer.", True),
    "APIConnectionError": ("connection", "Could not reach the AI service. Check the network connection.", True),
    "InternalServerError": ("server", "The AI service had a problem on its side.", True),
}


class ConfigError(Exception):
    pass


def pick_role(choice):
    """Return the role for a menu number like '2', or None if invalid."""
    names = list(ROLES)
    if choice.isdigit() and 1 <= int(choice) <= len(names):
        return names[int(choice) - 1]
    return None


def classify(exc):
    known = KNOWN_ERRORS.get(type(exc).__name__)
    if known:
        return known
    if (getattr(exc, "status_code", None) or 0) >= 500:  # any other 5xx response
        return KNOWN_ERRORS["InternalServerError"]
    return ("unknown", "Something went wrong. Please try again later.", False)


def log_event(role, status, start, error_type="none"):
    """Never pass request text in here: only role, status, latency, error type."""
    ms = int((time.monotonic() - start) * 1000)
    logging.info("role=%s status=%s latency_ms=%d error_type=%s", role, status, ms, error_type)


def call_with_retry(call, role, sleep=time.sleep):
    start = time.monotonic()
    for attempt in range(MAX_RETRIES + 1):
        try:
            text = call()
            log_event(role, "ok", start)
            return text
        except Exception as exc:  # shown to the user only as a friendly message
            kind, message, retryable = classify(exc)
            if retryable and attempt < MAX_RETRIES:
                sleep(2 ** attempt)
                continue
            log_event(role, "error", start, kind)
            return message


def live_reply(role, request, env, sleep=time.sleep, client=None):
    key, model = env.get("ANTHROPIC_API_KEY"), env.get("AI_MODEL")
    if not key or not model:
        raise ConfigError("Live mode needs ANTHROPIC_API_KEY and AI_MODEL to be set.")
    if client is None:
        import anthropic  # imported here so mock mode never needs the SDK
        client = anthropic.Anthropic(api_key=key, max_retries=0, timeout=30.0)  # we do our own retries

    def call():
        msg = client.messages.create(model=model, max_tokens=500, system=ROLES[role],
                                     messages=[{"role": "user", "content": request}])
        return msg.content[0].text

    return call_with_retry(call, role, sleep)


def mock_reply(role):
    log_event(role, "ok", time.monotonic())
    return f"[MOCK RESPONSE for {role} - no AI was called] {MOCK_REPLIES[role]}"


def ask(prompt, check):
    """Keep asking until check() accepts the input."""
    while True:
        value = check(input(prompt).strip())
        if value:
            return value
        print("Invalid input, please try again.")


def main():
    logging.basicConfig(level=logging.INFO, format="LOG %(message)s")
    live = os.environ.get("AI_MODE", "mock").lower() == "live"
    print("Mode:", "LIVE" if live else "MOCK (set AI_MODE=live for real answers)")
    print("Roles: " + ", ".join(f"{i}) {r}" for i, r in enumerate(ROLES, 1)))
    try:
        role = ask("Choose a role number: ", pick_role)
        request = ask("Type your request: ", lambda text: text)
        print(live_reply(role, request, os.environ) if live else mock_reply(role))
    except ConfigError as exc:
        print(exc)
        raise SystemExit(1)
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.")


if __name__ == "__main__":
    main()
