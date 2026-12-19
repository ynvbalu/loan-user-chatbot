"""Local Windows launcher for the three existing loan projects."""
import argparse
import getpass
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent
BACK = (ROOT / "loan-user-backend-service").resolve()
AI = (ROOT / "loan-user-agentic-python-service").resolve()
UI = (ROOT / "loan-user-frontend").resolve()
sys.path.insert(0, str(AI))
from src.config.provider import Provider

URL = "http://localhost:3001/"
SERVICES = {
    "Backend": ("http://127.0.0.1:8080/api/users/count", None),
    "Chatbot": ("http://127.0.0.1:8000/health", b"healthy"),
    "Frontend": (URL, b"/src/index.tsx"),
}
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ready(name):
    url, marker = SERVICES[name]
    try:
        with http.open(url, timeout=2) as response:
            return response.status == 200 and (marker in response.read(65536) if marker else response.read(128).strip().isdigit())
    except OSError:
        return False


def command(name, env):
    if name == "Backend":
        if not env.get("JAVA_HOME"):
            jdk = next(Path("C:/Program Files/Microsoft").glob("jdk-21*"), None)
            if jdk:
                env["JAVA_HOME"] = str(jdk)
        # The Mac browser suite reuses this command without running the Windows launcher.
        maven = shutil.which("mvn" if sys.platform == "darwin" else "mvn.cmd")
        if not maven and sys.platform == "win32":
            maven = next(Path("C:/Tools").glob("apache-maven-*/bin/mvn.cmd"), None)
        if not maven or not (env.get("JAVA_HOME") or shutil.which("javac")):
            raise RuntimeError("Install JDK 21 and Maven or set JAVA_HOME and PATH.")
        return BACK, [str(maven), "spring-boot:run", "-Dspring-boot.run.arguments=--server.address=127.0.0.1"]
    if name == "Chatbot":
        return AI, [sys.executable, "-m", "uvicorn", "src.main:app", "--host", "127.0.0.1", "--port", "8000"]
    vite = UI / "node_modules/vite/bin/vite.js"
    if not vite.is_file() or not shutil.which("node"):
        raise RuntimeError("Install Node.js and run npm ci in loan-user-frontend.")
    return UI, ["node", str(vite), "--host", "localhost", "--strictPort"]


def chatbot_credentials(provider_option):
    from dotenv import dotenv_values

    local = dotenv_values(AI / ".env")
    provider = Provider.parse(provider_option or os.getenv("LLM_PROVIDER", local.get("LLM_PROVIDER") or "openai"))
    key = (os.getenv(provider.key_name) or local.get(provider.key_name) or "").strip()
    label = "Mistral" if provider is Provider.MISTRAL else "OpenAI"
    if not key:
        key = getpass.getpass(f"{label} API key (hidden): ").strip()
    if not key:
        raise RuntimeError(f"A key for {label} is needed to start the chatbot.")
    return {"LLM_PROVIDER": provider.value, provider.key_name: key}


def run(options):
    children = {}
    env = os.environ.copy()
    for provider in Provider:
        env.pop(provider.key_name, None)
    env["BROWSER"] = "none"
    pending = {}
    for name, (url, _) in SERVICES.items():
        if ready(name):
            print(name, "already running", url)
            if name == "Chatbot" and options.provider and not options.check:
                raise RuntimeError("Stop the existing chatbot and relaunch to select a provider.")
            continue
        print(name, "not ready", url)
        if options.check:
            pending[name] = None
            continue
        port = int(url.split(":")[2].split("/")[0])
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Port {port} is busy. Check {url} before starting.")
        pending[name] = command(name, env)
    if options.check:
        return int(bool(pending))
    if "Chatbot" in pending:
        credentials = chatbot_credentials(options.provider)
        print("Chatbot provider:", credentials["LLM_PROVIDER"])
    try:
        for name, (folder, args) in pending.items():
            log = ROOT / (name.lower() + ".log")
            print(f"Starting {name}. See {log}")
            child_env = env.copy()
            if name == "Chatbot":
                child_env.update(credentials)
            with log.open("ab") as output:
                proc = subprocess.Popen(args, cwd=folder, env=child_env, stdout=output,
                                        stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
            children[name] = proc
            deadline = time.monotonic() + 180
            while not ready(name):
                if proc.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f"{name} failed to start. See {log}")
                time.sleep(1)
            print(name, "ready")
        print("Loan User Chatbot", URL)
        if not options.no_browser:
            webbrowser.open(URL)
        if children:
            print("Keep this window open. Press Ctrl+C to stop services started here.")
            while True:
                for name, proc in children.items():
                    if proc.poll() is not None:
                        raise RuntimeError(f"{name} stopped. Check {name.lower()}.log")
                time.sleep(1)
    finally:
        for name, proc in reversed(list(children.items())):
            if proc.poll() is None:
                print("Stopping", name)
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], stdout=subprocess.DEVNULL)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--provider", choices=[provider.value for provider in Provider])
    parser.add_argument("--no-browser", action="store_true")
    try:
        sys.exit(run(parser.parse_args()))
    except KeyboardInterrupt:
        sys.exit(0)
    except (OSError, RuntimeError, EOFError, ValueError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)

