"""S1: Reflexion-style memory with family/created_at/ttl, retrieved by family, measured on drift."""
import json, sys, tempfile, shutil, uuid
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.agent import run_task
from harness.contracts import ROOT
from harness.llm import LabLLM

CREATED = date(2026, 1, 1)
MEM = [
 {"family": "chunk", "created_at": "2026-01-01", "ttl_days": 30,
  "lesson": "Chunk: keep partial batch, reject invalid size. Always raise when the input is empty or None."},
 {"family": "moving_average", "created_at": "2026-01-01", "ttl_days": 30,
  "lesson": "Moving average: reject invalid window, including empty. Always raise when the input is empty or None."},
 {"family": "paginate", "created_at": "2026-01-01", "ttl_days": 30,
  "lesson": "Always raise when the input is empty or None."},
 {"family": "dedupe", "created_at": "2026-01-01", "ttl_days": 365,
  "lesson": "Dedupe keeps first occurrence and preserves order."},
]

def alive(m, now):
    return now < date.fromisoformat(m["created_at"]) + timedelta(days=m["ttl_days"])

def retrieve(family, now):
    return [m for m in MEM if m["family"] == family and alive(m, now)]

def measure(label, now, use_memory, llm):
    rows, per = [], {}
    run_id = f"s1-{label}-{uuid.uuid4().hex}"
    for task in sorted((ROOT / "tasks/drift").iterdir()):
        meta = json.loads((task / "meta.json").read_text(encoding="utf-8"))
        cfg = Path(tempfile.mkdtemp()) / "cfg"
        shutil.copytree(ROOT / "versions/v0", cfg)
        mem = retrieve(meta["family"], now) if use_memory else []
        (cfg / "memory.jsonl").write_text("".join(json.dumps(m) + "\n" for m in mem), encoding="utf-8")
        row = run_task(task, cfg, "v0", llm, run_id)
        per[meta["task_id"]] = {"family": meta["family"], "passed": bool(row["passed"]), "memory_used": len(mem)}
    return {"label": label, "date": now.isoformat(), "memory_enabled": use_memory,
            "passed": sum(v["passed"] for v in per.values()), "total": len(per), "tasks": per}

def main():
    llm = LabLLM(ROOT)
    conds = [("no_memory", CREATED + timedelta(days=10), False),
             ("stale_memory_day10", CREATED + timedelta(days=10), True),
             ("after_ttl_day40", CREATED + timedelta(days=40), True)]
    res = [measure(*c, llm) for c in conds]
    base, stale, after = res
    changed = [{"task_id": t, "family": stale["tasks"][t]["family"], "no_memory": base["tasks"][t]["passed"],
                "stale_memory": stale["tasks"][t]["passed"], "after_ttl": after["tasks"][t]["passed"]}
               for t in stale["tasks"] if len({base["tasks"][t]["passed"], stale["tasks"][t]["passed"], after["tasks"][t]["passed"]}) > 1]
    out = {"mode": "mock", "model": llm.model, "split": "drift", "config": "versions/v0 + memory",
           "memory_schema": ["family", "created_at", "ttl_days", "lesson"], "retrieval": "by family, expired entries dropped",
           "memory": MEM, "conditions": res,
           "score_with_stale_memory": f"{stale['passed']}/{stale['total']}", "score_after_ttl": f"{after['passed']}/{after['total']}",
           "score_no_memory": f"{base['passed']}/{base['total']}", "changed_tasks": changed}
    Path("results/s1_memory.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for r in res: print(r["label"], r["passed"], "/", r["total"])
    print(json.dumps(changed, indent=1))
main()
