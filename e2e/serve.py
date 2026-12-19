"""Playwright starts and owns these processes. Never attach to the developer's services."""
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import launch


def serve_chat(backend, chat):
    os.chdir(launch.AI)
    provider = os.environ["E2E_PROVIDER"]
    live = os.getenv("E2E_LIVE") == "1"
    os.environ.update(
        METRICS_DB_PATH=str(ROOT / "e2e" / "test-results" / "metrics.sqlite3"),
        PYTHON_DOTENV_DISABLED="1", LLM_PROVIDER=provider, LOAN_BACKEND_URL=backend, RAG_ENABLED="false",
        FINANCIAL_CHAT_ENABLED="false",
        CONTEXT_TOKEN_BUDGET="16384", OUTPUT_TOKEN_RESERVE="2048", MESSAGE_TOKEN_RESERVE="256",
        OPENAI_BASE_URL="https://api.openai.com/v1",
    )
    if not live:
        from model_stub import install
        # Cost assertions use the two default price entries, independent of local overrides.
        os.environ.pop("OPENAI_MODEL", None)
        os.environ.pop("MISTRAL_MODEL", None)
        os.environ.update(OPENAI_API_KEY="offline-test", MISTRAL_API_KEY="offline-test")
        install(provider)

    import logging
    import uvicorn
    from src.main import app

    logging.disable(logging.INFO)
    uvicorn.run(app, host="127.0.0.1", port=urlsplit(chat).port, access_log=False)


def main():
    name = sys.argv[1]
    ui, backend, chat = (os.environ["E2E_" + key] for key in ("UI", "BACKEND", "CHAT"))
    if name == "chat":
        serve_chat(backend, chat)
        return

    env = os.environ.copy()
    if name == "backend":
        folder, args = launch.command("Backend", env)
        # Keep seeded tables across pool recycling until this isolated JVM exits.
        args[-1] += (f" --server.port={urlsplit(backend).port} --dashboard.origin={ui}"
                     " --spring.datasource.url=jdbc:h2:mem:loan_e2e;DB_CLOSE_DELAY=-1 --spring.h2.console.enabled=false")
    elif name == "ui":
        folder, args = launch.command("Frontend", env)
        vite = args[:2]
        output = "node_modules/.cache/loan-e2e"
        args = [*vite, "preview", "--outDir", output, "--host", "127.0.0.1",
                "--port", str(urlsplit(ui).port), "--strictPort"]
        env.update(BROWSER="none", VITE_BACKEND_API_URL=backend + "/api",
                   VITE_CHAT_API_URL=chat + "/api/v1")
    else:
        raise ValueError("Unknown service")

    with (ROOT / "e2e" / f"{name}.log").open("w") as log:
        if name == "ui":
            subprocess.run([*vite, "build", "--outDir", output, "--minify", "false"],
                           cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        sys.exit(subprocess.call(args, cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT))


if __name__ == "__main__":
    main()
