import sys
import json
import glob
from pathlib import Path

def main():
    project_root = Path(__file__).parent.parent
    memory_dir = project_root / "memory"
    index_path = memory_dir / "index.md"
    daily_dir = memory_dir / "daily"

    context_parts = []

    if index_path.exists():
        content = index_path.read_text(encoding="utf-8")
        context_parts.append(f"## Карта проекта\n\n{content}")
    else:
        context_parts.append("## Карта проекта\n\nindex.md не найден — первая сессия.")

    if daily_dir.exists():
        logs = sorted(glob.glob(str(daily_dir / "*.md")))
        if logs:
            latest = Path(logs[-1])
            content = latest.read_text(encoding="utf-8")
            context_parts.append(f"## Последний лог ({latest.name})\n\n{content}")

    context = "\n\n---\n\n".join(context_parts)
    output = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": f"# Контекст проекта\n\n{context}"
        }
    }
    print(json.dumps(output, ensure_ascii=False))

if __name__ == "__main__":
    main()
