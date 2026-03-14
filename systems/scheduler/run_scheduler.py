#!/usr/bin/env python3
"""
Option B scheduler: run "generate draft" or "publish" at configured cron times.
Uses APScheduler. Config: schedules.yaml (copy from schedules.yaml.example).
Run from repo root: python systems/scheduler/run_scheduler.py
"""
import os
import subprocess
import sys
from pathlib import Path

try:
    import yaml
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger
except ImportError:
    print("Install: pip install pyyaml apscheduler", file=sys.stderr)
    sys.exit(1)

# Find repo root (parent of systems/)
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
CONFIG_PATH = SCRIPT_DIR / "schedules.yaml"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        print(f"Config not found: {CONFIG_PATH}", file=sys.stderr)
        print("Copy schedules.yaml.example to schedules.yaml and set repo_root.", file=sys.stderr)
        sys.exit(1)
    with open(CONFIG_PATH, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def run_job(command: str, repo_root: Path, env_name: str) -> None:
    """Run run.py via boot/main.sh so env is loaded."""
    env = os.environ.copy()
    env_file = repo_root / "configs" / f"{env_name}.env"
    if env_file.exists():
        with open(env_file, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    env[k.strip()] = v.strip().strip('"').strip("'")
    service_dir = repo_root / "systems" / "social-content-service"
    venv_python = service_dir / ".venv" / "bin" / "python"
    run_py = service_dir / "run.py"
    if not run_py.exists():
        print(f"run.py not found: {run_py}", file=sys.stderr)
        return
    python = str(venv_python) if venv_python.exists() else sys.executable
    args = [python, str(run_py)]
    if command == "draft-only":
        args.append("--draft-only")
    try:
        subprocess.run(
            args,
            cwd=str(service_dir),
            env=env,
            timeout=300,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print("Job timed out", file=sys.stderr)
    except Exception as e:
        print(f"Job error: {e}", file=sys.stderr)


def main() -> None:
    config = load_config()
    repo_root = Path(config.get("repo_root", REPO_ROOT)).resolve()
    env_name = config.get("env", "prod")
    jobs = config.get("jobs") or []

    if not jobs:
        print("No jobs in schedules.yaml", file=sys.stderr)
        sys.exit(1)

    scheduler = BlockingScheduler()
    for job in jobs:
        name = job.get("name", "unnamed")
        schedule = job.get("schedule")
        command = job.get("command")
        if not schedule or command not in ("draft-only", "publish"):
            print(f"Skip invalid job: {job}", file=sys.stderr)
            continue
        parts = schedule.strip().split()
        if len(parts) != 5:
            print(f"Skip job {name}: cron must have 5 fields (min hour day month weekday)", file=sys.stderr)
            continue
        minute, hour, day, month, weekday = parts
        trigger = CronTrigger(minute=minute, hour=hour, day=day, month=month, day_of_week=weekday)
        scheduler.add_job(
            run_job,
            trigger,
            args=(command, repo_root, env_name),
            id=name,
            name=name,
        )
        print(f"Scheduled: {name} @ {schedule} -> {command}")

    print("Scheduler started. Ctrl+C to stop.")
    scheduler.start()


if __name__ == "__main__":
    main()
