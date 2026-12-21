"""Run the same local graph as the app without importing the provider configuration."""

import argparse

from . import create_review_graph
from .fixtures import SCENARIOS


def main():
    parser = argparse.ArgumentParser(
        prog="python -m src.review",
        description="Run scripted loan file reviews offline. Set REVIEW_GRAPH_ENABLED=true to run.",
    )
    parser.add_argument("scenario", nargs="?", choices=SCENARIOS, help="Default is all scenarios.")
    args = parser.parse_args()
    graph = create_review_graph()
    if graph is None:
        parser.error("Review graph disabled. Set REVIEW_GRAPH_ENABLED=true for this command.")

    for name in ([args.scenario] if args.scenario else SCENARIOS):
        print(f"\nScripted business file / {name}")
        for step in graph.run(name):
            print(f"  {step.node:16}  {step.detail}")


if __name__ == "__main__":
    main()
