from app.schemas.policy import PolicyChunk

DISCLAIMER = "This is synthetic project data and is not the rule set of any real bank."


def build_embedding_text(chunk: PolicyChunk) -> str:
    """The text we turn into a vector: title first, then the rule, no disclaimer."""
    body = chunk.text.replace(DISCLAIMER,"").strip()
    return f"{chunk.policy_title} - {chunk.section_title}\n{body}"