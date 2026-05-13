import sys
import json
import os
from datetime import datetime
from pathlib import Path

def detect_agent():
    """Определяем какой агент запустил хук."""
    if os.environ.get("CLAUDE_CODE_SESSION") or os.environ.get("ANTHROPIC_MODEL"):
        model = os.environ.get("ANTHROPIC_MODEL", "claude")
        return f"Claude Code ({model})"
    if os.environ.get("OPENAI_API_KEY") or os.environ.get("CODEX_SESSION"):
        model = os.environ.get("OPENAI_MODEL", "codex")
        return f"Codex ({model})"
    try:
        import subprocess
        result = subprocess.run(["ps", "-o", "comm=", "-p", str(os.getppid())],
                                capture_output=True, text=True)
        parent = result.stdout.strip().lower()
        if "claude" in parent:
            return "Claude Code"
        if "codex" in parent:
            return "Codex"
    except Exception:
        pass
    return "Unknown Agent"

def main():
    project_root = Path(__file__).parent.parent
    daily_dir = project_root / "memory" / "daily"
    daily_dir.mkdir(parents=True, exist_ok=True)

    today = datetime.now().strftime("%Y-%m-%d")
    log_path = daily_dir / f"{today}.md"
    time_str = datetime.now().strftime("%H:%M")
    agent = detect_agent()

    entry = f"""
### Сессия {time_str} | {agent}

**Агент:** {agent}
**Контекст:** [одна фраза — что делали в этой сессии]

**Решения:**
- [ключевые решения и почему именно так]

**Сделано:**
- [что реализовано или изменено]

**Проблемы:**
- [что не работает или требует внимания]

**Следующие шаги:**
- [с чего начать следующую сессию]

---
"""

    if not log_path.exists():
        log_path.write_text(f"# Лог: {today}\n{entry}", encoding="utf-8")
    else:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(entry)

    print(json.dumps({"status": "ok", "agent": agent}, ensure_ascii=False))

if __name__ == "__main__":
    main()
