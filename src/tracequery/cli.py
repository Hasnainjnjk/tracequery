import argparse
import json
from pathlib import Path

from .evaluation import run_evaluation


def main():
    parser = argparse.ArgumentParser(prog="tracequery")
    sub = parser.add_subparsers(dest="command", required=True)
    server = sub.add_parser("serve", help="Start the local analytics workspace.")
    server.add_argument("--port", type=int, default=8000)
    server.add_argument("--host", default="127.0.0.1")
    evaluation = sub.add_parser("evaluate", help="Run the synthetic counterexample suite.")
    evaluation.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "serve":
        import uvicorn

        uvicorn.run("tracequery.api:app", host=args.host, port=args.port)
        return
    report = run_evaluation()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "label": report["label"],
                "summaries": report["summaries"],
                "elapsed_ms": report["elapsed_ms"],
            },
            indent=2,
        )
    )
    raise SystemExit(0 if report["summaries"]["semantic_candidate"]["accuracy"] == 1 else 1)
