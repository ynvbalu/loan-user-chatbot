# Restore Loan User Chatbot on a MacBook

Use this guide with the Windows migration archive and the current `main` branch. Commands use macOS Terminal with zsh. The Windows launchers do not run on macOS. If the project is already set up, skip directly to [daily startup](#6-start-three-services) or [developer checks](#8-developer-checks).

**Before returning the Windows laptop**, confirm you can download `Loan-Chatbot-Mac.7z` and retrieve its password from a separate password manager on another device. The Windows password recovery file only works under the original Windows account. Keep the archive private. Never upload the extracted credentials to GitHub or paste them into chat.

## 1. Install the tools

Run `xcode-select --install` if the Apple command line tools are missing. Finish the installer, then install [Homebrew](https://brew.sh/) and follow its printed shell setup instructions. Open a new Terminal and run the following commands.

```zsh
brew install git openjdk@21 maven node@22 uv sevenzip
uv python install 3.11
```

Add these two lines **once** to `~/.zshrc` after Homebrew initialization. Using `brew --prefix` handles both Apple silicon and Intel paths. See the [JDK](https://formulae.brew.sh/formula/openjdk@21), [Node](https://formulae.brew.sh/formula/node@22) and [7-Zip](https://formulae.brew.sh/formula/sevenzip) packages.

```zsh
export JAVA_HOME="$(brew --prefix openjdk@21)/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$(brew --prefix node@22)/bin:$PATH"
```

Open a new Terminal. Check that Maven reports Java 21, Node reports 22.x and all tools resolve.

```zsh
mvn -version
node -v
npm -v
uv --version
command -v git 7zz
```

## 2. Clone the repository

Use a private local folder outside cloud sync. Sign in to GitHub if prompted. Run the clone once.

```zsh
mkdir -p ~/Projects
cd ~/Projects
git clone https://github.com/ynvbalu/loan-user-chatbot.git
cd loan-user-chatbot
git status -sb
```

Stay on `main`. It includes the [independent financial evaluation](docs/WEEK2_EVALUATION_PLAN.md#independent-financial-validation) and the [historical script archive](loan-user-agentic-python-service/archive/policy-benchmark-20261215/README.md). The scripts are for reference and are unnecessary for setup.

## 3. Restore the encrypted archive

Download the original archive to `~/Downloads`. Run these commands in the fresh clone. Enter the password at each 7-Zip prompt. Leave it out of the command line and shell history.

```zsh
cd ~/Projects/loan-user-chatbot/loan-user-agentic-python-service
umask 077
archive="$HOME/Downloads/Loan-Chatbot-Mac.7z"
7zz t "$archive"
```

Continue only if the test succeeds. The archive starts at the Python service root. This block checks the destination and Git ignore rules before extracting. It stops if the checkout already has restored data.

```zsh
(
  set -eu
  cd ~/Projects/loan-user-chatbot/loan-user-agentic-python-service
  umask 077
  test ! -L var || exit 1
  for item in .env var/knowledge var/financial; do
    if [[ -e "$item" || -L "$item" ]]; then
      echo "Existing restore destination $item. Stopping."
      exit 1
    fi
  done
  for item in .env var/knowledge/embeddings.json var/financial/embeddings.json; do
    git check-ignore -q -- "$item"
  done
  7zz x -aos "$archive"
  chmod 600 .env
  chmod -R go-rwx var/knowledge var/financial
  test -s .env
  test -s var/knowledge/embeddings.json
  test -s var/financial/embeddings.json
  echo "Restore paths OK"
  find .env var/knowledge var/financial -type f | wc -l
  git status --short
)
```

The original archive contained 13 files. Expect the success message and a clean Git status. Finder hides `.env` by default. Press Command–Shift–period to show hidden files. Stop if any restored files appear in Git status.

The archive contains credentials, training snapshots, reviewed agency sources, chunks and embeddings. Qdrant Cloud stays remote. The archive excludes old chat metrics, audio, benchmark runs and MiniLM. Spring recreates sample loans in memory. Chat history and pending approvals start empty.

## 4. Install dependencies and verify both libraries

From the Python service directory, create a new Mac environment.

```zsh
uv venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt
npm --prefix ../loan-user-frontend ci
.venv/bin/python -m src.rag.search "Which desk handles coverage questions?"
.venv/bin/python -m evaluation.compare_financial
.venv/bin/python -m evaluation.compare_financial --independent
```

These previews make no paid model or Qdrant calls. The migration baseline reported 157 eligible training passages and zero Mistral requests. An empty search results list is normal in preview. The holdout and independent financial previews each check 15 cases, with 23 and 16 required locations respectively.

**Do not re-embed, reindex or recreate collections during restore.** If a preview fails, check the branch, archive paths, file integrity and model settings first. Preserve original embedding labels. A preview does not verify cloud access.

## 5. Check local settings

Use `nano .env` in the Python service directory. Compare setting names with [.env.example](loan-user-agentic-python-service/.env.example). Preserve restored keys and update existing lines instead of appending duplicates. Remove obsolete Windows paths. In particular, use `METRICS_DB_PATH=var/metrics.sqlite3` if a Windows metrics path was set. Shell environment variables override the file.

- For Mistral chat, use `LLM_PROVIDER=mistral` and verify `MISTRAL_API_KEY`. For OpenAI, use `LLM_PROVIDER=openai` and verify `OPENAI_API_KEY`.
- For ordinary loan chat, `RAG_ENABLED=false` is sufficient. To restore the training policy dropdown, verify `MISTRAL_API_KEY`, `QDRANT_URL` and `QDRANT_API_KEY` and use the following settings. Keep the existing answer version. See [policy chat](loan-user-agentic-python-service/README.md#read-only-policy-chat).

```dotenv
RAG_ENABLED=true
RAG_SEARCH_SELECTOR_ENABLED=true
RAG_SEARCH_STRATEGIES=semantic,keyword,hybrid
```

### Optional fourth search mode

For `hybrid_reranked`, install the pinned local model from the Python service directory. The final command checks both file hashes and loads the model on CPU.

```zsh
uv pip install --python .venv/bin/python onnxruntime==1.23.2 tokenizers==0.22.1
mkdir -p var/minilm
base='https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/resolve/233902d25c440f23af6f7d6e94d2946bac0bee0a'
curl -fL "$base/tokenizer.json" -o var/minilm/tokenizer.json
curl -fL "$base/onnx/model.onnx" -o var/minilm/model.onnx
.venv/bin/python -c 'from src.rag.minilm import MiniLM; MiniLM(); print("MiniLM ready")'
```

After success set `RAG_SEARCH_STRATEGIES=semantic,keyword,hybrid,hybrid_reranked`. If a compatible wheel or model is unavailable, use the three modes above. The separate VA and CFPB search works without MiniLM.

### Financial document search

With the verified financial snapshot and its Qdrant collection, set `LLM_PROVIDER=mistral` and `FINANCIAL_CHAT_ENABLED=true` in the service's ignored `.env`. Check the Mistral and Qdrant credentials. Restart the Python service. Open [AI Metrics](http://localhost:3001/metrics), open the chatbot and choose a document from **Chat source**. Each search can incur charges. For document search alone you can run just tabs 2 and 3 below. The dashboard and business tools require tab 1. See [financial document chat](loan-user-agentic-python-service/README.md#financial-document-chat).

## 6. Start three services

Keep each tab open. Start in order and wait for each service to finish loading. The first Maven run downloads dependencies.

**Tab 1 — Spring Boot and sample H2 data**

```zsh
cd ~/Projects/loan-user-chatbot/loan-user-backend-service
mvn spring-boot:run -Dspring-boot.run.arguments=--server.address=127.0.0.1
```

**Tab 2 — FastAPI and LangChain**

```zsh
cd ~/Projects/loan-user-chatbot/loan-user-agentic-python-service
.venv/bin/python -m uvicorn src.main:app --host 127.0.0.1 --port 8000
```

**Tab 3 — React and Vite**

```zsh
cd ~/Projects/loan-user-chatbot/loan-user-frontend
npm run dev -- --host localhost --port 3001 --strictPort
```

For daily use repeat only this section. Press Control-C in each tab to stop. Restart Python after changing its settings.

## 7. Verify the restore

In a fourth tab, run these checks without sending chat requests.

```zsh
curl -fsS http://127.0.0.1:8080/api/users/count
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://localhost:3001/ -o /dev/null && echo "Dashboard reachable"
```

Expect a user count, a healthy status and the dashboard confirmation. Visit [Loans](http://localhost:3001/loans) and check for sample assignments. [AI Metrics](http://localhost:3001/metrics) starts fresh.

When ready to spend provider credits, ask **Is Alex out of office?** and then **What about Linda?** in the same chat. For a read-only policy test, select Semantic and ask **What is the maximum workload for a senior loan officer?** Check the citation for 30 active loans in the training table. This exercises the remote search path. Use synthetic records only.

| Symptom | Check |
| --- | --- |
| Missing credentials or provider error | Check the hidden file location, selected provider, account access and model availability. Never share a key or raw logs. |
| Backend unavailable or browser origin blocked | Use exactly `http://localhost:3001`. Check ports with `lsof -nP -iTCP:8080 -sTCP:LISTEN` and repeat for 8000 and 3001. |
| Missing search selector | Check both feature flags and at least two strategies. Restart Python and refresh the browser. |
| Search fails after local previews succeed | Verify the original Qdrant cluster, collection access, network restrictions and Mistral account. Keep the archive intact. |
| Package installation fails | Confirm Java 21, Python 3.11, Node 22 and native architecture with `uname -m`. Keep the committed lockfiles intact. |

## 8. Developer checks

From the repository root, run these offline model checks with the services stopped. The first run may download build dependencies and a tokenizer. Use the physical temporary path on macOS so the isolated tests see consistent file locations.

```zsh
(
  set -e
  cd loan-user-agentic-python-service
  export TMPDIR="$(cd "${TMPDIR:-/tmp}" && pwd -P)"
  export MISTRAL_API_KEY=offline OPENAI_API_KEY=offline PYTHON_DOTENV_DISABLED=1
  for provider in mistral openai; do
    LLM_PROVIDER="$provider" .venv/bin/python -B -m unittest discover -s tests
  done
)
mvn -f loan-user-backend-service/pom.xml test
npm --prefix loan-user-frontend run lint
npm --prefix loan-user-frontend run build
```

Use an installed Google Chrome for the [browser tests](docs/TESTING.md). They start isolated services on ports 13001, 18000 and 18080. Run the providers one at a time. The browser uses synthetic data and simulated model responses.

```zsh
(
  set -e
  unset E2E_LIVE
  export E2E_BROWSER=chrome
  npm --prefix e2e ci
  E2E_PROVIDER=mistral npm --prefix e2e test
  E2E_PROVIDER=openai npm --prefix e2e test
)
```

Both contact guard regressions are ordinary passing tests. See [implementation progress](docs/IMPLEMENTATION_PROGRESS.md) for the checks performed on each platform.
