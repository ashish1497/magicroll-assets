"""Scan tracked files AND full git history for the values in .env and common key patterns.
Prints key names and counts only, never values. Exit code 1 if a secret value is found."""
import re
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_IDS = {"META_APP_ID", "META_IG_USER_ID", "META_GRAPH_VERSION", "LLM_PROVIDER"}  # identifiers, not secrets
PATTERNS = {"anthropic sk-ant-": r"sk-ant-[A-Za-z0-9_\-]{20,}", "google AIza": r"AIza[0-9A-Za-z_\-]{30,}",
            "meta EAA token": r"EAA[A-Za-z0-9]{40,}", "openai sk-": r"\bsk-[A-Za-z0-9]{32,}",
            "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY"}


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def main() -> int:
    vals = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v and len(v) >= 8}
    tracked = git("ls-files").split()
    work = "".join((ROOT / f).read_text(encoding="utf-8", errors="replace") for f in tracked if (ROOT / f).is_file())
    history = git("log", "--all", "-p", "--no-color")
    print(f"tracked files: {len(tracked)} · commits: {git('rev-list', '--all', '--count').strip()} · "
          f".env tracked: {'.env' in tracked} · .cache tracked: {any(f.startswith('.cache') for f in tracked)}")
    secret_hits = 0
    for k, v in vals.items():
        n = work.count(v) + history.count(v)
        kind = "public id" if k in PUBLIC_IDS else "SECRET"
        if kind == "SECRET":
            secret_hits += n
        print(f"  {k:<20} {kind:<9} hits: {n}")
    for name, p in PATTERNS.items():
        n = len(re.findall(p, work)) + len(re.findall(p, history))
        secret_hits += n
        print(f"  pattern {name:<18} hits: {n}")
    print("RESULT:", "clean (no secret values in files or history)" if secret_hits == 0 else f"LEAK: {secret_hits} hits")
    return 0 if secret_hits == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
