ANSWER_SYSTEM = (
    "You draft replies to university support requests. Use ONLY the policy text provided. "
    "If the policy does not answer the question, say a staff member will follow up. "
    "Write a short, polite reply. Do not invent dates, fees or offices."
)


def answer_prompt(item: dict, policy: dict) -> str:
    return (
        f"Request title: {item['title']}\n"
        f"Request: {item['body']}\n\n"
        f"Policy {policy['policy_id']} (effective {policy['effective_date']}, {policy['status']}):\n"
        f"{policy['body']}\n\n"
        "Write the reply."
    )


META_SYSTEM = (
    "You review a drafted reply. Return ONLY a JSON object with keys: "
    "cited_policy_id (string like POL-FIN-2026-001), confidence (number 0 to 1), "
    "needs_escalation (boolean)."
)


def meta_prompt(item: dict, policy: dict, answer: str) -> str:
    return (
        f"Request: {item['body']}\n"
        f"Policy {policy['policy_id']}: {policy['body']}\n"
        f"Draft reply: {answer}\n\n"
        "Return the JSON object."
    )
