from pathlib import Path

_skill_path = Path(__file__).parent / "Skill.md"
A_SHARE_KNOWLEDGE = _skill_path.read_text(encoding="utf-8")

__all__ = ["A_SHARE_KNOWLEDGE"]
