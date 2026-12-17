# Restore Loan User Chatbot on a MacBook

Use this guide with the Windows migration archive and the Week 2 code from December 17, 2026. Commands use macOS Terminal with zsh. The Windows launchers do not run on macOS.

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

The default `main` branch runs the application. At migration, [8f71a17](https://github.com/ynvbalu/loan-user-chatbot/commit/8f71a172a5b85a699e2cbd3ea7739c49829585c2) was the tested Windows baseline. To resume the latest independent evaluation work, run `git switch test/week2-independent-financial-validation` **before setup** if it is still unmerged. Its [saved commit](https://github.com/ynvbalu/loan-user-chatbot/commit/bf997a047e9cf0c0f07a7327e86ef1a4af0c7bc9) also works with `git switch -c resume-week2 bf997a0` in a full clone containing that commit. The [historical script archive](https://github.com/ynvbalu/loan-user-chatbot/tree/chore/archive-policy-benchmark-scripts) is optional.

## 3. Restore the encrypted archive

Download the original archive to `~/Downloads`. Run these commands in the fresh clone. Enter the password at each 7-Zip prompt. Leave it out of the command line and shell history.

```zsh
cd ~/Projects/loan-user-chatbot/loan-user-agentic-python-service
umask 077
archive="$HOME/Downloads/Loan-Chatbot-Mac.7z"
7zz t "$archive"
```

Continue only if the test succeeds and this checkout has no existing `.env`, `var/knowledge` or `var/financial`. The archive starts at the Python service root. The extraction command skips existing files.

```zsh
7zz x -aos "$archive"
chmod 600 .env
chmod -R go-rwx var/knowledge var/financial
test -s .env && test -s var/knowledge/embeddings.json && test -s var/financial/embeddings.json && echo "Restore paths OK"
find .env var/knowledge var/financial -type f | wc -l
git check-ignore .env var/knowledge/embeddings.json var/financial/embeddings.json
git status --short
```

Expect 13 files before running any services, three ignored paths and a clean Git status. Finder hides `.env` by default. Press Command–Shift–period to show hidden files. Stop if any restored files appear in Git status.

The archive contains credentials, training snapshots, reviewed agency sources, chunks and embeddings. Qdrant Cloud stays remote. The archive excludes old chat metrics, audio, benchmark runs and MiniLM. Spring recreates sample loans in memory. Chat history and pending approvals start empty.

## 4. Install dependencies and verify both libraries

From the Python service directory, create a new Mac environment.

```zsh
uv venv --python 3.11
uv pip install --python .venv/bin/python -r requirements.txt
npm --prefix ../loan-user-frontend ci
.venv/bin/python -m src.rag.search "Which desk handles coverage questions?"
.venv/bin/python -m evaluation.compare_financial
```

These previews make no paid model or Qdrant calls. The migration baseline reported 157 eligible training passages, zero Mistral requests and a financial preview of 15 cases with 23 required locations. An empty search results list is normal in preview. On the independent validation branch, `.venv/bin/python -m evaluation.compare_financial --independent` checks 15 cases with 16 locations.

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

After success set `RAG_SEARCH_STRATEGIES=semantic,keyword,hybrid,hybrid_reranked`. If a compatible wheel or model is unavailable, use the three modes above. The separate VA and CFPB library is for evaluation only at this milestone.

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

Optional developer checks from the repository root, with the services stopped.

```zsh
(cd loan-user-agentic-python-service && LLM_PROVIDER=mistral MISTRAL_API_KEY=offline OPENAI_API_KEY=offline PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m unittest discover -s tests)
mvn -f loan-user-backend-service/pom.xml test
npm --prefix loan-user-frontend run lint
npm --prefix loan-user-frontend run build
```

The independent validation branch records two expected contact-guard failures. Review [implementation progress](docs/IMPLEMENTATION_PROGRESS.md) for branch-specific results. Windows browser test launchers require a separate macOS adaptation.
