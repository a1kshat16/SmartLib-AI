r"""Install this release over the previous mobile-enabled standalone SmartLib project.

Run from the old project: python C:\path\to\new\apply_account_update.py --project .
The manifest verifies both source files and target baselines; .env is only adjusted
for SMTP login OTP, self-registration, and optional email domain. No database calls.
"""

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def set_env(text, key, value, *, replace=True):
    pattern = re.compile(rf"(?m)^[ \t]*{re.escape(key)}[ \t]*=[^\r\n]*")
    matches = list(pattern.finditer(text))
    if len(matches) > 1:
        raise ValueError(f"Multiple {key} entries in .env; resolve them manually first.")
    if matches:
        if not replace:
            return text
        return pattern.sub(f"{key}={value}", text)
    return text.rstrip("\r\n") + f"\n{key}={value}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path, help="Existing smartlib-fullstack directory")
    parser.add_argument("--check", action="store_true", help="Validate only, without writing")
    args = parser.parse_args()
    target = args.project.resolve()
    if target == ROOT:
        raise SystemExit("Extract the new ZIP separately. --project must point to the existing installed project, not this update folder.")
    if not all((target / name).is_file() for name in ("compose.yaml", "start.ps1", "backend/app/main.py", ".env")):
        raise SystemExit("Not the existing configured SmartLib project root; missing expected files or .env.")
    manifest = json.loads((ROOT / "account_update_manifest.json").read_text(encoding="utf-8"))
    problems = []
    changes = []
    for name, info in manifest["files"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise SystemExit("Invalid update manifest path.")
        source, dest = ROOT / relative, target / relative
        if not source.is_file() or sha(source) != info["new"]:
            problems.append(f"Damaged update file: {name}")
            continue
        if dest.is_file():
            current = sha(dest)
            if current == info["new"]:
                continue
            if current != info["old"]:
                # Normal CRLF conversion is acceptable for source text; compare canonical newline bytes.
                if not info.get("old_text") or hashlib.sha256(dest.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != info["old_text"]:
                    problems.append(f"Local file has different content: {name}")
                    continue
        elif info["old"] is not None:
            problems.append(f"Original file missing: {name}")
            continue
        changes.append((name, source, dest))

    env_path = target / ".env"
    original = env_path.read_bytes()
    try:
        config = original.decode("utf-8-sig")
        config = set_env(config, "SMTP_LOGIN_OTP", "true")
        config = set_env(config, "SELF_REGISTRATION_ENABLED", "true")
        config = set_env(config, "REGISTRATION_EMAIL_DOMAIN", "", replace=False)
        # Preserve the selected SMTP relay, AI model, credentials, and database/Redis settings.
        if re.search(r"(?im)^[ \t]*SMTP_ENABLED[ \t]*=[ \t]*(false|0|no)[ \t]*\r?$", config):
            problems.append("SMTP_ENABLED is false. Enable your configured SMTP service before applying this OTP update.")
    except (UnicodeDecodeError, ValueError) as exc:
        problems.append(str(exc))

    if problems:
        print("Update stopped before writing any files:")
        for problem in problems:
            print(" -", problem)
        return 1
    print(f"Validated {len(manifest['files'])} files; {len(changes)} application files need updating.")
    if args.check:
        print("Check passed; no files changed. Stop the running server before applying.")
        return 0

    backup = target / ".smartlib-backups" / ("account-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    backup.mkdir(parents=True, exist_ok=False)
    done = []
    try:
        # Back up only files that will be replaced, privately in the existing local project folder.
        (backup / ".env").write_bytes(original)
        for name, source, dest in changes:
            existed = dest.is_file()
            if existed:
                saved = backup / name
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, saved)
            dest.parent.mkdir(parents=True, exist_ok=True)
            done.append((name, dest, existed))
            shutil.copy2(source, dest)
        env_path.write_bytes(config.encode("utf-8"))
        (backup / "updated-files.json").write_text(json.dumps([name for name, _, _ in done], indent=2), encoding="utf-8")
    except Exception:
        for name, dest, existed in reversed(done):
            saved = backup / name
            if existed:
                shutil.copy2(saved, dest)
            else:
                dest.unlink(missing_ok=True)
        env_path.write_bytes(original)
        raise
    print("Account upgrade installed; OTP and student registration enabled.")
    print("Database, user accounts, uploaded resources, AI settings and Docker volumes were not changed.")
    print(f"Local backup (contains your private .env; keep it private): {backup}")
    print("Restart with .\\start.ps1 or .\\start.ps1 -Mobile. Use the unified /login page.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
