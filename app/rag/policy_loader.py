import re
from pathlib import Path

import yaml 
from pydantic import ValidationError

from app.schemas.policy import Policy, PolicyChunk, PolicyMetadata

_FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", re.DOTALL)
_SECTION_START = re.compile(r"^## ", re.MULTILINE)

class PolicyFormatError(Exception):
     """A policy file is broken or does not follow our format."""


def parse_policy(raw_text: str) -> Policy:
    """Turn the text of one policy file into a Policy with chunks."""
    match = _FRONT_MATTER.match(raw_text)
    if match is None:
        raise PolicyFormatError("policy must start with a --- metadata block")
    meta_text, body = match.groups()

    try:
        metadata = PolicyMetadata.model_validate(yaml.safe_load(meta_text))
    except (yaml.YAMLError, ValidationError) as e:
        raise PolicyFormatError(f"invalid policy metadata: {e}") from e

    sections = _SECTION_START.split(body)[1:]  # drop anything before the first "## "
    if not sections:
        raise PolicyFormatError("policy has no '## ' sections")

    chunks = []
    for number, section in enumerate(sections, start=1):
        title, _, text = section.partition("\n")
        title, text = title.strip(), text.strip()
        if not text:
            raise PolicyFormatError(f"section '{title}' is empty")
        chunks.append(
            PolicyChunk(
                chunk_id=f"{metadata.policy_id}-S{number}",
                policy_id=metadata.policy_id,
                policy_title=metadata.title,
                policy_version=metadata.version,
                section_title=title,
                text=text,
            )
        )
    return Policy(metadata=metadata, chunks=chunks)


def load_policies(folder: Path) -> list[Policy]:
    """Load every .md policy in a folder. Policy IDs must be unique."""
    policies =[]
    seen_ids = set()
    for path in sorted(folder.glob("*.md")):
        policy = parse_policy(path.read_text(encoding="utf-8"))
        if policy.metadata.policy_id in seen_ids:
            raise PolicyFormatError(f"duplicate policy_id: {policy.metadata.policy_id}")
        seen_ids.add(policy.metadata.policy_id)
        policies.append(policy)
    return policies