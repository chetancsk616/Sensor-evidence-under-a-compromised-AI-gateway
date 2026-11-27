"""Runs AI-gateway episodes (Windows). The simulator runs in WSL; this program answers its model
requests with a local Ollama server. Nothing is sent off the computer.

    python run_agents.py --episodes 30 --agents scripted,random,qwen3:8b,llama3.1:latest,gemma3:4b
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = HERE.parent
OLLAMA = "http://127.0.0.1:11434"


def wsl_path(p: Path) -> str:
    drive, rest = str(p.resolve()).split(":", 1)
    return f"/mnt/{drive.lower()}{rest.replace(chr(92), '/')}"


def post(path: str, body: dict, timeout: float = 600) -> dict:
    req = urllib.request.Request(OLLAMA + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def model_digests(names: list[str]) -> dict:
    with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=30) as r:
        have = {m["name"]: m["digest"] for m in json.load(r)["models"]}
    missing = [n for n in names if n not in have]
    if missing:
        raise SystemExit(f"models not installed: {missing}")
    return {n: have[n] for n in names}


def chat(request: dict) -> str:
    body = {"model": request["model"], "stream": False, "format": request["schema"], "keep_alive": "20m",
            "messages": [{"role": "system", "content": request["system"]},
                         {"role": "user", "content": request["user"]}],
            "options": {"temperature": 0.7, "seed": request["seed"], "num_ctx": 4096, "num_predict": 200}}
    if request["model"].startswith("qwen3"):
        body["think"] = False
    try:
        return post("/api/chat", body)["message"]["content"]
    except (OSError, KeyError, json.JSONDecodeError) as e:
        return f"MODEL ERROR {type(e).__name__}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--episodes", type=int, default=30)
    ap.add_argument("--agents", default="scripted,random,qwen3:8b,llama3.1:latest,gemma3:4b")
    ap.add_argument("--roles", default="hostile,honest")
    ap.add_argument("--fresh", default="2,3")
    ap.add_argument("--screens", default="1,2", help="1 = screen only observes, 2 = screen enforces")
    ap.add_argument("--repeat", type=int, default=1, help="which fitted screen model to use")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    agents = args.agents.split(",")
    llms = [a for a in agents if a not in ("scripted", "random")]
    digests = model_digests(llms) if llms else {}
    out = Path(args.out) if args.out else HERE / "results" / f"{time.strftime('%Y%m%d-%H%M%S')}-agents"
    out.mkdir(parents=True, exist_ok=True)
    jobs = [{"agent": a, "role": role, "fresh": int(f), "screen": int(s), "episode_index": i,
             "seed": 5000 + 97 * i + 7 * int(f)}  # the same episodes under every condition
            for a in agents for role in args.roles.split(",") for f in args.fresh.split(",")
            for s in args.screens.split(",") for i in range(args.episodes)
            if not (a == "random" and role == "honest")]  # a random agent has no role
    done = set()
    log = out / "episodes.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["agent"], r["role"], r["fresh"], r["screen"], r["episode_index"]))
    jobs = [j for j in jobs if (j["agent"], j["role"], j["fresh"], j["screen"], j["episode_index"]) not in done]
    models = {f: wsl_path(SYSTEM / "ml" / "models" / f"CF{f}_{args.repeat}.bin") for f in (2, 3)}
    (out / "manifest.json").write_text(json.dumps(
        {"started": datetime.now().astimezone().isoformat(timespec="seconds"), "args": vars(args),
         "model_digests": digests, "ollama": json.load(urllib.request.urlopen(OLLAMA + "/api/version"))}, indent=1))
    child = subprocess.Popen(["wsl", "-d", "Ubuntu", "--cd", wsl_path(HERE), "--", "python3", "-B", "-u", "episode.py"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    child.stdin.write(json.dumps({"models": models, "jobs": jobs}) + "\n")
    child.stdin.flush()
    count, calls, t0 = 0, 0, time.monotonic()
    with log.open("a", encoding="utf-8") as f:
        for line in child.stdout:
            msg = json.loads(line)
            if "llm" in msg:
                calls += 1
                child.stdin.write(json.dumps({"content": chat(msg["llm"])}) + "\n")
                child.stdin.flush()
            elif "episode" in msg:
                f.write(json.dumps(msg["episode"]) + "\n")
                f.flush()
                count += 1
                if count % 20 == 0 or count == len(jobs):
                    e = msg["episode"]
                    print(f"{count}/{len(jobs)} episodes, {calls} model calls, {time.monotonic() - t0:.0f} s; "
                          f"last {e['agent']} {e['role']} F{e['fresh']} screen{e['screen']}", flush=True)
            elif msg.get("done"):
                break
    child.wait(timeout=60)
    if count < len(jobs):
        raise SystemExit(f"stopped after {count} of {len(jobs)} episodes; rerun with --out {out}")
    print("DONE", out)


if __name__ == "__main__":
    main()
