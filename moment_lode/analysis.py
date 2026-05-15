import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


@dataclass
class FrameAnalysis:
    timestamp: float
    frame_path: str
    interest: float
    rarity: float
    description: str
    missed_detail: str
    evidence: List[str]
    tags: List[str]
    recommended_action: str
    raw_response: str


@dataclass
class Clip:
    start: float
    end: float
    top_score: float
    frames: List[str]
    summary: str
    tags: List[str]


def build_prompt(domain: str, timestamp: float, context: str = "") -> str:
    domain_hint = {
        "game": (
            "Focus on gameplay details that are easy to miss: hidden enemies, "
            "rare items, UI clues, glitches, speedrun-relevant movement, near "
            "misses, unusual combat states, objective hints, or funny emergent moments."
        ),
        "scuba": (
            "Focus on scuba details that are easy to miss: camouflaged marine life, "
            "rare animal behavior, diver hand signals, buddy positioning, unsafe "
            "situations, gear issues, low-visibility clues, or compositionally strong moments."
        ),
        "general": (
            "Focus on details that are easy to miss: small anomalies, rare objects, "
            "unusual behavior, strong visual composition, readable story moments, or hidden context."
        ),
    }[domain]

    extra = f"\nAdditional user context: {context.strip()}" if context.strip() else ""
    return (
        f"You are reviewing one sampled video frame at {timestamp:.2f} seconds.\n"
        f"{domain_hint}{extra}\n\n"
        "Return JSON only with this exact shape:\n"
        "{\n"
        '  "interest": 0-10,\n'
        '  "rarity": 0-10,\n'
        '  "description": "plain description of what is visible",\n'
        '  "missed_detail": "the detail a human reviewer might miss",\n'
        '  "evidence": ["visible reason 1", "visible reason 2"],\n'
        '  "tags": ["short-tag"],\n'
        '  "recommended_action": "keep|review|skip"\n'
        "}\n\n"
        "Score high only when the detail is visible in the frame. If the frame is "
        "ordinary, blurry, or too ambiguous, keep the score low."
    )


def parse_model_json(raw: str) -> Dict[str, Any]:
    raw = raw.strip()
    if not raw:
        return {}

    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        return {}

    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(10.0, score))


def _as_string_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def normalize_analysis(raw: str, timestamp: float, frame_path: Path) -> FrameAnalysis:
    data = parse_model_json(raw)
    evidence = _as_string_list(data.get("evidence"))[:4]
    tags = _as_string_list(data.get("tags"))[:8]
    action = str(data.get("recommended_action") or "review").strip().lower()
    if action not in {"keep", "review", "skip"}:
        action = "review"

    return FrameAnalysis(
        timestamp=timestamp,
        frame_path=str(frame_path),
        interest=_as_float(data.get("interest")),
        rarity=_as_float(data.get("rarity")),
        description=str(data.get("description") or "No description returned.").strip(),
        missed_detail=str(data.get("missed_detail") or "No missed detail returned.").strip(),
        evidence=evidence,
        tags=tags,
        recommended_action=action,
        raw_response=raw,
    )


def mock_analysis(timestamp: float, frame_path: Path, domain: str) -> FrameAnalysis:
    digest = hashlib.sha1(f"{timestamp}:{frame_path}".encode("utf-8")).hexdigest()
    score = 3.0 + (int(digest[:2], 16) / 255.0) * 6.5
    tag = "mock-game-cue" if domain == "game" else "mock-scuba-detail" if domain == "scuba" else "mock-detail"
    raw = json.dumps(
        {
            "interest": round(score, 1),
            "rarity": round(max(1.0, score - 1.5), 1),
            "description": "Mock analysis for pipeline verification.",
            "missed_detail": "This frame is marked as a synthetic candidate.",
            "evidence": ["Mock mode does not inspect image contents."],
            "tags": [tag],
            "recommended_action": "review" if score >= 6.0 else "skip",
        }
    )
    return normalize_analysis(raw, timestamp, frame_path)


def group_clips(
    analyses: Iterable[FrameAnalysis],
    threshold: float,
    clip_pad: float,
    merge_gap: float,
) -> List[Clip]:
    selected = sorted(
        [item for item in analyses if item.interest >= threshold],
        key=lambda item: item.timestamp,
    )
    clips: List[Clip] = []

    for item in selected:
        start = max(0.0, item.timestamp - clip_pad)
        end = item.timestamp + clip_pad
        if clips and start <= clips[-1].end + merge_gap:
            current = clips[-1]
            current.end = max(current.end, end)
            current.top_score = max(current.top_score, item.interest)
            current.frames.append(item.frame_path)
            if item.interest >= current.top_score:
                current.summary = item.missed_detail
            current.tags = sorted(set(current.tags + item.tags))
            continue

        clips.append(
            Clip(
                start=start,
                end=end,
                top_score=item.interest,
                frames=[item.frame_path],
                summary=item.missed_detail,
                tags=sorted(set(item.tags)),
            )
        )

    return clips


def analyses_to_dicts(items: Iterable[FrameAnalysis]) -> List[Dict[str, Any]]:
    return [asdict(item) for item in items]


def clips_to_dicts(items: Iterable[Clip]) -> List[Dict[str, Any]]:
    return [asdict(item) for item in items]
