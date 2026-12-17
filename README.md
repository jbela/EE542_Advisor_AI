# USC Advisor AI

Final Project for EE 542 — Fall 2026  
University of Southern California

Authors: Jia Belanger, Isabel Herrero Estrada, Ellie Roh

## Contents

- [Run the project](#run-the-project-quick-start)
- [AWS EC2 GPU backend](#aws-ec2-gpu-backend)
- [Using the application](#using-the-application)
- [Runtime configuration and troubleshooting](#runtime-configuration-and-troubleshooting)
- [System architecture](#system-architecture)
- [Advisor Personalities V2](#advisor-personalities-v2)
- [Optional advisor email updates](#advisor-email-updates-prototype) and [human review](#human-advisor-review-optional)
- [Testing](#testing) and [limitations](#limitations)

## Project Overview

USC Advisor AI is an AI-powered academic advising assistant designed to help students explore Electrical Engineering courses, understand prerequisites, review historical course offerings, access course syllabi, and find relevant USC academic policies.

The application combines structured USC academic data with retrieval-augmented generation (RAG), semantic search, verified academic information, and a locally hosted large language model.

The goal is to develop a digital academic advising assistant that provides accurate, source-grounded answers to common student questions while reducing reliance on manual information searches.

## Features

- **Personal Advisor V2 (default):** Three configurable fictional AI advisors, bounded student memory, communication preferences, contextual routing, and additional coursework grounding checks.
- **Human advisor review:** Optional saved review requests, email dispatch/replies, and scoped reuse of reviewed course-selection guidance.

- **Semantic course discovery:** Find relevant EE courses using natural-language questions about topics, skills, and technologies.
- **Course information:** Answer title, units, description, restrictions, recommended preparation, prerequisites, schedule, and instructor questions from the course records, by rule rather than the LLM.
- **Course operations:** Compare courses side by side, say which of two courses comes first, list the courses that require a course, and show how often a course has been offered by season.
- **Catalog queries:** Filter a semester's courses by level, listed prerequisites, meeting days and times, and instructor ("Which 500-level courses have no prerequisites?", "Which courses meet on Fridays?").
- **Historical course catalogs:** Explore collected EE course listings across multiple semesters.
- **Prerequisite and corequisite checks:** Evaluate verified AND/OR prerequisites and corequisites for every collected course against the courses a student reports completing or taking in the same term, and report registration restrictions.
- **Question triage and referrals:** Classify each question as routine, advisor review, or specialist referral, and name the office to contact (ECE advising, OIS, OSAS, Registration Services, the instructor, and others).
- **Rule checks as LLM tools:** Expose academic rule checks through Ollama function calling (opt-in).
- **Academic policy retrieval:** Answer questions using collected USC policy documents.
- **Syllabus retrieval:** Retrieve course-specific information from imported syllabi.
- **Hybrid syllabus search:** Combine semantic similarity, keyword matching, and section-aware reranking.
- **Verified grading information:** Extract and review assessment weights and grading policies using source validation.
- **Deterministic grading comparisons:** Compare verified grading policies across courses without relying on LLM-generated interpretations.
- **Source citations:** Attribute answers to the relevant USC course records, policy documents, or syllabus pages.
- **Automated synchronization:** Detect academic data changes and rebuild affected retrieval indexes.
- **Advisor email updates:** Import formatted notices from registered test senders, validate their scope, and use applicable corrections with expandable source citations.

## System Architecture

The application uses:

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend | FastAPI |
| Local LLM | Ollama with Qwen 2.5 3B |
| Semantic course retrieval | BAAI/bge-base-en-v1.5 |
| General RAG retrieval | MiniLM, FAISS, BM25 |
| Vector search | FAISS |
| Data ingestion | Python, Requests, BeautifulSoup |
| Academic data | USC course catalogs, syllabi, and policy sources |

### Retrieval Architecture

The retrieval system uses two separate indexes.

**General RAG index:** Uses MiniLM embeddings and BM25 keyword matching for academic policy, course, and syllabus document retrieval.

**Course discovery index:** Uses BGE embeddings to identify relevant courses from natural-language descriptions of academic interests.

Exact course lookups and verified prerequisite relationships use structured course records rather than relying exclusively on semantic similarity.

### Course Questions

Course questions are parsed before routing (`rag/course_query.py`):

- **Courses** are found by code ("EE 562", "ee562", or "562" when EE 562 is collected) and by title ("Applied Linear Algebra for Engineering"), in the order mentioned.
- **Semesters** are found by name ("Spring 2027", "Sp27", "2027 spring"), term code, or relative to today ("this semester", "next fall"). A student's own "I'm taking EE 503 this semester" does not set the question's semester.
- **Fields and operation:** which record fields are asked about, and whether the question is a lookup, a course comparison, a "which first" question, a "which courses require X" question, or an offering-frequency question.

A named, collected course is answered from its own record rather than a semantic search. "Courses similar to EE 559" still searches.

`backend/course_answers.py` builds the answer from the records without the LLM:

| Question | Answer |
|---|---|
| Title, units, description, restrictions, recommended preparation | The record field, with the semester it comes from |
| "What about EE 562?" | A course overview |
| "Prerequisites for EE 562 and EE 503?" | Each course's prerequisites |
| "Difference between EE 559 and EE 660?" | A comparison table |
| "EE 559 or EE 541 first?" | The order set by prerequisites or recommended preparation, if any |
| "What courses require EE 503?" | Courses in the semester listing it as a prerequisite or corequisite |
| "How often is EE 562 offered?" | Collected offerings by season |

Questions the records cannot answer ("Is EE 562 hard?") still reach the LLM, with the course record as context.

### Catalog Queries

Listing questions with filters go to the `catalog` route (`rag/catalog_query.py`, `backend/catalog_answers.py`), which checks every course record in the semester:

| Filter | Example |
|---|---|
| Level | "500-level", "graduate", "undergraduate", "under 500" |
| Prerequisites | "with no prerequisites" |
| Days | "meet on Fridays", "no Friday lectures" |
| Time | "morning", "evening", "after 5pm", "end before noon" |
| Instructor | "Urbashi Mitra", "taught by Urbashi Mitra" |
| Count | "How many 600-level courses are offered?" |

The answer lists each match and its matching sections, and states the records' limits (sections with no instructor listed yet; "no prerequisites listed" doesn't rule out other requirements). A question that also names a topic ("graduate courses on signal processing") uses the semantic search and keeps only results that pass the filters.

### Syllabus Retrieval

Imported syllabi are processed into page-aware, section-aware searchable chunks.

The syllabus retrieval pipeline includes:

1. PDF text extraction.
2. Course, semester, section, and instructor metadata.
3. Section-aware document chunking.
4. Semantic retrieval using MiniLM.
5. BM25 keyword retrieval.
6. Reciprocal Rank Fusion (RRF).
7. Syllabus-specific reranking.
8. Source-grounded answer generation.

This approach allows the assistant to retrieve relevant information even when a student's question does not use the exact wording found in the syllabus.

### Verified Grading Information

For grading-related questions, the system also supports structured, reviewed information.

The workflow includes:

1. Automatic extraction of grading-weight candidates.
2. Automatic extraction of grading-policy candidates.
3. Source quotation and page validation.
4. Human review and approval.
5. Storage of verified grading records.
6. Validation against the original syllabus before retrieval.

Verified records are associated with their original document identifiers and source hashes.

If the source document changes, previously reviewed records must be revalidated.

### Deterministic Grading Comparisons

When complete verified grading profiles are available for the requested courses and semester, the backend generates grading comparisons directly from structured records.

This reduces the risk of mixing grading policies between different courses.

If a required verified grading profile is unavailable, the system reports that a reliable comparison cannot be established from the reviewed records.

General course comparisons and other academic questions continue through the existing retrieval pipeline.

## Run the project (quick start)

Choose one deployment option. Both use the same application and academic data pipeline.

| Option | Backend and Ollama | Streamlit | When to use |
|---|---|---|---|
| [Local setup](#local-setup) | Your computer | Your computer | Local execution; no AWS account required |
| [AWS GPU setup](#aws-ec2-gpu-backend) | EC2 GPU instance | Your computer | Faster model inference or limited local hardware |

**No paid LLM API key, Gmail account configuration, or personality activation flag is required for ordinary advising.** Internet access is required initially to download models and collect academic data. AWS infrastructure is billed separately. Use the repository root as the working directory for all commands.

### Local setup

#### 1. Prerequisites and installation

Install Git, Python (3.11 recommended), and [Ollama](https://ollama.com/download). A GPU is optional. Allow sufficient disk space for Python packages, models, and generated indexes (20 GB free is a reasonable starting allowance, not a measured minimum). A machine with 16 GB RAM is recommended for local evaluation.

Windows PowerShell:

```powershell
git clone https://github.com/jbela/EE542_Advisor_AI.git
cd EE542_Advisor_AI
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

macOS/Linux (with Python 3.11 installed):

```bash
git clone https://github.com/jbela/EE542_Advisor_AI.git
cd EE542_Advisor_AI
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The root `requirements.txt` includes both application components, retrieval and ingestion dependencies. The smaller component-specific requirements files are not sufficient for a full backend installation. The commands below use `python` from the virtual environment. On Windows, activate it with `.\.venv\Scripts\Activate.ps1` in each terminal, or replace `python` with `.\.venv\Scripts\python.exe` if activation is blocked. On macOS/Linux, run `. .venv/bin/activate` in each new terminal.

#### 2. Start Ollama and download the model

Launch the Ollama desktop application or, if no Ollama service is already running, run `ollama serve` in a separate terminal. Then run:

```bash
ollama pull qwen2.5:3b
ollama list
ollama run qwen2.5:3b "Reply with OK."
```

Exit an interactive Ollama prompt with `/bye` if needed. Keep the Ollama service running. The backend defaults to `http://127.0.0.1:11434/api/chat`.

#### 3. Initialize the academic knowledge base

Run these commands in order from the repository root, using the virtual environment:

```bash
python -m ingestion.run_sync
python -m ingestion.backfill_history --years 5
python -m ingestion.import_poc_syllabi
```

- `run_sync` discovers terms, collects EE course records and USC policies, verifies requisites for changed terms, and builds the general RAG and BGE discovery indexes.
- `backfill_history` collects missing historical terms and synchronizes both indexes. It can take time; use `--dry-run` to preview the work. Historical coverage may be incomplete if upstream requests fail.
- `import_poc_syllabi` imports the bundled Fall 2026 EE 510 and EE 542 PDFs and updates the general index. Reviewed grading records are already included in the repository.

Generated course records, processed documents and indexes are excluded from Git. A fresh clone alone is not a ready-to-query knowledge base. Allow the first run to download embedding models from Hugging Face. If collection fails, inspect the failed terms/sources, restore connectivity and rerun the relevant command; do not assume incomplete data is authoritative. For a historical backfill preview:

```bash
python -m ingestion.backfill_history --years 5 --dry-run
```

#### 4. Start the backend (terminal 1)

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Keep this terminal open. The backend warms up retrieval models and Ollama in the background. Open [health endpoint](http://127.0.0.1:8000/health) (expected `{"status":"ok"}`) and [interactive API docs](http://127.0.0.1:8000/docs). Health checks confirm the HTTP server is responding, not that all data or models are ready.

#### 5. Start the frontend (terminal 2)

```bash
python -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Open **http://localhost:8501**. Keep Ollama, FastAPI and Streamlit running. See [Using the application](#using-the-application) for a demonstration sequence.

### AWS EC2 GPU backend

This deployment runs FastAPI, academic ingestion, retrieval and Ollama on a Linux GPU instance. Streamlit runs on the local client machine and reaches the backend through an encrypted SSH tunnel. No public FastAPI or Ollama port is necessary. The EC2 deployment procedure has not been validated on a newly provisioned instance.

#### 1. Provision EC2

In the AWS EC2 console, launch an x86-64 GPU instance. A `g5.xlarge` (NVIDIA A10G, 24 GB GPU memory) or `g4dn.xlarge` (NVIDIA T4, 16 GB GPU memory) is a suitable starting choice for Qwen 2.5 3B. Availability, quotas and prices vary by region. Select an Ubuntu 22.04 or 24.04 GPU-ready AMI with NVIDIA drivers (for example an appropriate AWS Deep Learning AMI); check its documentation and login username. Use 50–80 GB of encrypted gp3 storage as a suggested starting size. Ensure the instance can reach GitHub, USC, Hugging Face and Ollama over the internet.

Create/download an SSH key pair and restrict the security group's inbound TCP 22 to your current public IP (`My IP`). Do **not** open ports 8000, 11434 or 8501 to the internet. Use an instance with a reachable public address for this SSH example, or your institution's approved private access method. GPU quota increases may be needed before launch.

#### 2. Connect and verify GPU drivers

From your local terminal (replace the key path and host; `ubuntu` is the usual Ubuntu AMI user):

```bash
ssh -i /path/to/key.pem ubuntu@EC2_PUBLIC_DNS
```

On macOS/Linux, protect the private key with `chmod 400 /path/to/key.pem` before connecting. On Windows, keep the PEM in a private directory and use Windows OpenSSH with the appropriate quoted path.

On EC2:

```bash
nvidia-smi
```

Confirm an NVIDIA GPU is listed. If the command fails, resolve the AMI/driver installation using the AWS AMI documentation before proceeding; installing Python packages alone does not install a working GPU driver.

#### 3. Install the backend and Ollama on EC2

```bash
sudo apt-get update
sudo apt-get install -y git curl python3 python3-venv python3-pip
python3 --version
git clone https://github.com/jbela/EE542_Advisor_AI.git
cd EE542_Advisor_AI
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Use Python 3.11 if available; Ubuntu 22.04/24.04 system Python versions differ. If dependency installation fails, use a supported Python 3.11 environment. Install Ollama if it is not already installed, following [Ollama Linux installation](https://docs.ollama.com/linux):

```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl enable --now ollama
ollama pull qwen2.5:3b
ollama run qwen2.5:3b "Reply with OK."
ollama ps
nvidia-smi
```

If using a non-systemd environment, start `ollama serve` instead. `ollama ps` should show GPU usage in the PROCESSOR column while the model is loaded; `nvidia-smi` should show GPU memory use. If it reports CPU-only inference, inspect `journalctl -u ollama --no-pager -n 80` and resolve GPU visibility/driver problems. The repository uses `faiss-cpu`; GPU acceleration here primarily refers to Ollama inference, not a guarantee that every retrieval stage uses the GPU.

#### 4. Build the knowledge base on EC2

```bash
python -m ingestion.run_sync
python -m ingestion.backfill_history --years 5
python -m ingestion.import_poc_syllabi
```

Run these on the backend host, not only on your laptop. Do not copy private review databases or Gmail tokens into a public instance or repository.

#### 5. Launch FastAPI on EC2

```bash
unset TG_PERSONALITY_V2
export OLLAMA_MODEL=qwen2.5:3b
export OLLAMA_URL=http://127.0.0.1:11434/api/chat
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Keep the SSH session open, or use `tmux` (install with `sudo apt-get install -y tmux`) to keep the process running after disconnecting. In a second EC2 session, check `curl http://127.0.0.1:8000/health`. V2 is already the default. Ollama must remain reachable on the EC2 loopback interface.

#### 6. Connect your local frontend to the AWS backend

On your **local computer**, open a separate terminal and keep this tunnel running:

```bash
ssh -i /path/to/key.pem -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8000:127.0.0.1:8000 ubuntu@EC2_PUBLIC_DNS
```

Stop any local FastAPI process using port 8000 first. If you need another local port, use `-L 127.0.0.1:8001:127.0.0.1:8000` and replace 8000 with 8001 in the local API URLs below. Open `http://127.0.0.1:8000/health` locally to verify the tunnel.

Clone the repository locally if necessary and install the root requirements in a virtual environment as in local setup. Local Ollama and local academic ingestion are **not** required for this deployment. Start Streamlit from the local repository root:

Windows PowerShell:

```powershell
$env:USC_ADVISOR_API_URL = "http://127.0.0.1:8000/ask"
$env:USC_ADVISOR_REVIEW_API_URL = "http://127.0.0.1:8000/review-requests"
python -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

macOS/Linux:

```bash
export USC_ADVISOR_API_URL=http://127.0.0.1:8000/ask
export USC_ADVISOR_REVIEW_API_URL=http://127.0.0.1:8000/review-requests
python -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Open **http://localhost:8501**. Both the ordinary advising and review API requests now go through the SSH tunnel. The review URL is derived from the ask URL by default; setting both explicitly makes the remote configuration clear.

#### 7. Shut down AWS resources

Stop Streamlit and the tunnel with Ctrl+C, then stop the backend. Stop or terminate the EC2 instance in the AWS console when finished to avoid ongoing compute charges. EBS storage and other retained resources can still incur charges; termination may delete the root volume. Save only needed non-sensitive artifacts before terminating. Never commit PEM keys, OAuth credentials, student conversations or private review records.

## Using the application

The UI opens in **Fast** mode by default. This is separate from the backend's default V2 personality engine.

1. Use **Fast** for direct academic questions and source-grounded course/policy answers.
2. Switch to **Personal Advisor** and choose Daniel Brooks, Jennie Park or Arjun Patel to use V2 conversations and student memory.
3. Enter a question, wait for the answer, and expand sources or longer answers when available. Start a new chat to compare personalities without mixing context.
4. For questions requiring human judgment, inspect the referral or request advisor review. Email delivery is optional and requires the private configuration described below.

### Example workflows

| Mode | Question | Expected behavior |
|---|---|---|
| Fast | What are the prerequisites for EE 562 in Spring 2027? | Structured course facts and source |
| Fast | I've completed EE 503 and EE 441. Can I take EE 562 in Spring 2027, and when does it meet? | Listed prerequisite assessment and schedule, not a registration guarantee |
| Fast | Which graduate EE courses teach computer vision? | Semantic course matches with citations |
| Fast | How much is the final exam worth in EE 510 in Fall 2026? | 40% from the bundled reviewed syllabus |
| Fast | I'm an international student. Can I take only two classes in my final semester? | Relevant policy and OIS referral where appropriate |
| Personal Advisor | I'm feeling overwhelmed with my studies. | Personality-driven response |
| Personal Advisor | Mostly the math. | Contextual follow-up without unrelated sources |
| Personal Advisor | I'm a master's student interested in robotics. | Profile acknowledgment |
| Personal Advisor | I prefer shorter answers from now on. | Preference acknowledgment |
| Personal Advisor | What do you remember about me now? | Recall of student-provided context |
| Personal Advisor | Forget my academic interests. | Selective forgetting, not deletion of original messages |
| Personal Advisor | What do you remember about me now? | Remaining profile and preference, without the forgotten interest |

Keep the Personal Advisor examples in one conversation. Repeat with a fresh chat for another advisor to compare styles. Course schedules and seat counts depend on the collected snapshot; verify them against current USC listings.

### API smoke test

Open `http://127.0.0.1:8000/docs`, expand `POST /ask`, select **Try it out**, and submit:

```json
{"question":"How much is the final exam worth in EE 510 in Fall 2026?"}
```

For a personality request, include `"advisor_id":"daniel-brooks"`. The response includes answer text, sources and decision metadata. The health endpoint alone does not exercise retrieval or generation.

## Runtime configuration and troubleshooting

Defaults below are defined in the uploaded code. Set environment variables before launching the relevant process; restart it after changes.

| Variable | Default | Purpose |
|---|---|---|
| `TG_PERSONALITY_V2` | `1` | V2 enabled; `0` selects legacy V1 |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Local generation model |
| `OLLAMA_URL` | `http://127.0.0.1:11434/api/chat` | Ollama chat endpoint |
| `OLLAMA_KEEP_ALIVE` | `30m` | Model retention |
| `OLLAMA_TEMPERATURE` | `0` | Sampling temperature |
| `OLLAMA_NUM_CTX` | `8192` | Model context setting |
| `OLLAMA_NUM_PREDICT` | `320` | General generation token budget |
| `OLLAMA_POLICY_NUM_PREDICT` | `600` | Policy generation token budget |
| `OLLAMA_RETRY_NUM_PREDICT` | `280` | Citation-repair budget |
| `OLLAMA_TIMEOUT` | `180` | Backend LLM timeout (seconds) |
| `TG_WARMUP` | `1` | Startup warm-up |
| `TG_LLM_TOOLS` | `0` | Optional academic rule tools |
| `USC_ADVISOR_API_URL` | `http://127.0.0.1:8000/ask` | Frontend ask endpoint |
| `USC_ADVISOR_REVIEW_API_URL` | Derived from ask URL | Frontend review endpoint |
| `ALLOW_ADVISOR_EMAIL_DEMO` | Off unless `1` | Optional fictional notice demo |
| `ADVISOR_REVIEW_DB` | `data/private/review_requests.sqlite3` | Backend review database path |

| Symptom | Check / resolution |
|---|---|
| Missing Python module | Install root requirements using the same Python interpreter used to launch the app. |
| Backend unreachable | Check `/health`, terminal logs, port conflicts and SSH tunnel if remote. |
| Ollama connection error | Start Ollama on the backend host; verify `ollama list` and model name. |
| Missing sources or courses | Complete ingestion/backfill/syllabus import on the backend host; inspect failures. |
| Slow first answer | Allow model downloads and warm-up; check CPU/RAM/GPU utilization. |
| Frontend request timeout | Frontend uses a 130-second request timeout; inspect backend logs and model latency. Increasing the backend timeout alone does not extend the frontend timeout. |
| V2 not active | Clear an old `TG_PERSONALITY_V2=0` override and restart FastAPI. |
| Gmail delivery fails | Optional credentials/recipient mapping may be absent; ordinary advising does not require them. |

GPU latency benchmark (optional; pull both models first if comparing them):

```bash
python tests/benchmark_llm_latency.py qwen2.5:3b qwen2.5:7b --runs 3
```

Results are written to `reports/llm_latency.csv`.

## Advisor Email Updates (Prototype)

**Optional:** Skip this section for ordinary academic advising and Personal Advisor V2. Private team credentials are not included in the repository.

The prototype accepts formatted advisor notices from registered team email accounts. Valid notices are automatically approved by a registration rule and become available to the scoped advising-hours answer path.

### Registered senders

Sender permissions are configured in:

```text
ingestion/trusted_advisors.json
```

Each registration specifies:

- `department`: the sender's permitted department.
- `audience`: `MS` or `Undergraduate`.
- `enabled`: whether the registration is active.

The current three team accounts simulate ECE MS advisors. The importer rejects notices whose department or audience does not match the sender's registration.

`MS` and the legacy value `Continuing MS students` are treated as the same group.

### Gmail setup

The prototype uses the project inbox:

```text
usctrojanguide@gmail.com
```

Place the project's Gmail OAuth client credentials in:

```text
.secrets/gmail_credentials.json
```

Connect to the project mailbox:

```powershell
python -m ingestion.gmail_check
```

This creates the local Gmail token at:

```text
.secrets/gmail_token.json
```

The current integration requests both `gmail.readonly` and `gmail.send` scopes (the latter supports review email dispatch and notifications). Credentials, tokens, and imported email records are excluded from Git.

### Email format

Send a new email from a registered account to the project inbox.

Subject:

```text
[AdvisorAI Update] ECE advising hours correction
```

Body:

```text
Update-ID: ece-advising-hours-demo
Department: ECE
Audience: MS
Term: Spring 2027
Effective-From: 2027-01-20
Effective-Until: 2027-01-22
Source-URL:

Message:
ECE advising walk-in hours are available from January 20 through January 22, 2027, from 1:30 to 3:30 p.m. Pacific Time.
```

This example is a fictional test notice. `Source-URL` is optional. Keep `Message:` on its own line and omit unrelated text or signatures.

### Import notices

Run a single import:

```powershell
python -m ingestion.import_advisor_emails
```

Or keep the automatic watcher running in a separate terminal:

```powershell
python -m ingestion.watch_advisor_emails --interval 15
```

The watcher runs a check immediately, then waits 15 seconds between completed checks. It retries failed imports with increasing delays and stops with `Ctrl+C`.

Run one watcher at a time. It requires the computer to remain awake and the process to remain running. This is polling, not Gmail push delivery.

### Enable the prototype answer path

Set the following variable in the backend terminal before starting FastAPI:

```powershell
$env:ALLOW_ADVISOR_EMAIL_DEMO = "1"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Set it separately in the frontend terminal before starting Streamlit:

```powershell
$env:ALLOW_ADVISOR_EMAIL_DEMO = "1"
python -m streamlit run frontend/app.py
```

Then ask:

```text
What are the ECE advising hours on January 20, 2027?
```

The answer uses the applicable notice and exposes its original text through the expandable `Advisor update` source.

### Validation and revisions

- Only registered, enabled senders can receive automatic approval.
- Required fields, dates, department, and audience are validated.
- Automatic approval is recorded separately from human review.
- Gmail message IDs prevent duplicate imports.
- Notices are published using atomic file replacement.
- Applicability depends on department, audience, semester, and the date being asked about.
- Reusing an `Update-ID` within the same department, audience, semester, and mailbox replaces that notice with its newest accepted revision.
- The newest revision is selected before checking its effective dates, so an older revision does not reappear outside the replacement's period.
- Use different update IDs for independent notices that should coexist.

### Current scope

The demonstrated app answer path supports ECE MS advising-hours questions for Spring 2027. Questions outside the supported scope or notice period receive an unavailable-information response.

Imported notices remain fictional prototype data internally. They are stored separately from the general RAG indexes. This workflow does not retrain the language model or yet combine arbitrary advisor notices with general RAG answers.

Existing manually approved notices remain supported.

## Human advisor review (optional)

The UI can save a review request and optionally include recent conversation, the AI answer and sources. The backend stores requests in SQLite and uses per-request access tokens. Email dispatch and reply processing require the team's authorized Gmail configuration; they are not required to evaluate the core application.

To enable the full review email workflow, an authorized team member must:

1. Configure `.secrets/gmail_credentials.json` and authorize the project mailbox with `python -m ingestion.gmail_check` (see the Gmail setup above). On a headless AWS host, arrange OAuth on a trusted interactive machine and transfer the authorized token securely only if permitted.
2. Create `.secrets/advisor_review_recipients.json` with authorized recipient addresses for `daniel-brooks`, `jennie-park`, `arjun-patel`, and `any`. Do not use invented or unauthorized addresses. These are routing mappings for human reviewers, not the fictional AI personas themselves.
3. Start the backend, then run `python -m ingestion.watch_review_replies --interval 15` in a separate terminal on the backend host to import replies and send pending student notifications.
4. In the UI choose **Request advisor review**, select a reviewer, enter a valid USC email, and explicitly choose whether to share conversation context. Use synthetic questions for evaluation and obtain consent before sharing real student data.

The review database defaults to `data/private/review_requests.sqlite3`; keep it private. Reviewed course-selection guidance can be reused for matching requests under the existing scope checks. Do not expose the prototype publicly without appropriate authentication, authorization, privacy review and operational safeguards.

## Adding New Syllabi

The syllabus ingestion and grading-review workflow is designed to support additional courses and semesters.

### 1. Import a syllabus

Place the PDF in an appropriate local directory.

Example:

```powershell
py -m ingestion.import_syllabus --pdf "path/to/syllabus.pdf" --course "EE 500" --term 20263 --section "Unspecified" --instructor "Instructor Name"
```

Replace the example course information with the actual syllabus metadata.

The importer generates a structured JSON document containing extracted pages and course metadata.

Use `--overwrite` only when intentionally replacing an existing imported document.

### 2. Extract grading candidates

Run:

```powershell
py -m ingestion.extract_syllabus_facts
```

To extract candidates for one course:

```powershell
py -m ingestion.extract_syllabus_facts --course "EE 500"
```

The extractor identifies potential grading weights and policy statements.

Candidates are stored in:

```text
data/processed/syllabi_candidates/
```

Extracted candidates are not automatically considered verified.

### 3. Review grading information

Run the review workflow using the imported syllabus document ID:

```powershell
py -m ingestion.review_syllabus_facts --document-id syllabus_ee500_20263_unspecified
```

The reviewer can approve, reject, skip, or cancel each candidate.

Approved records are saved to:

```text
data/syllabus_poc/reviewed_grading/
```

The review process validates source quotations and page references, preserves existing approved records, and prevents duplicate entries.

### 4. Synchronize the RAG index

After importing a new syllabus:

```powershell
py -m rag.sync_index
```

The new syllabus can then be retrieved through the general RAG system.

Verified grading information becomes available when a valid reviewed grading profile exists for the corresponding course and semester.

## Question Triage and Referrals

Every `/ask` response includes:

| Field | Meaning |
|---|---|
| `category` | `routine`, `advisor_review`, or `specialist_referral` |
| `category_reason` | Why the question was classified that way |
| `referrals` | Offices to contact: role, name, link, reason |
| `answer_source` | `rule` (built from records), `llm`, or `excerpt_fallback` |
| `tool_calls` | Rule checks the LLM called (only with `TG_LLM_TOOLS=1`) |

- **Routine:** the public sources and rule checks can answer it.
- **Advisor review:** a person must decide or plan (waivers, substitutions, transfer credit, petitions, D-Clearance, degree plans), or the sources could not answer it.
- **Specialist referral:** another office owns the decision: OIS (visa, CPT/OPT, reduced load), OSAS (accommodations), financial aid, Student Health, Registration Services (holds, transcripts, withdrawals), or the course instructor (extensions, make-up exams, grade disputes).

The category comes from the question's wording and the evidence decision, never from the LLM. Non-routine answers end with a short "who to contact" note. Office names and links are configured per institution in `config/institutions/usc.json` (`referral_offices`); only links already listed in `ingestion/sources.json` are used.

## Academic Rule Tools

`backend/academic_tools.py` exposes the rule checks as tools:

| Tool | Checks |
|---|---|
| `check_prerequisites` | Reported courses against a course's listed prerequisites |
| `check_corequisites` | Completed and same-term courses against listed corequisites |
| `check_course_offered` | Whether a course is in a semester's collected schedule |
| `ois_final_semester_rule` | The OIS final-semester reduced-load rule, quoted verbatim |
| `classify_question` | Triage category and referral offices |

The backend's fixed-rule paths already run these checks without the LLM. With `TG_LLM_TOOLS=1`, questions that reach the LLM are also offered the tools (Ollama function calling). Successful results become numbered sources, so the normal citation check covers them. It is off by default because small local models call tools unreliably; measure it with the end-to-end evaluation before enabling it.

## Verified Requisites

classes.usc.edu renders each course's requisites in the browser from the same API data this project collects, using its `courseRequisite` display logic:

- groups are joined with **and**;
- a group with several options means "k from (A or B)", or all of them when k equals the number of options;
- an option with `ands` needs all of its courses.

`ingestion/requisite_rules.py` converts the raw groups into evaluable rules with that logic and reproduces the site's text, so each rule can be checked against what students see. Any shape outside that logic stays unverified.

```powershell
py -m ingestion.verify_requirements          # every collected term
py -m ingestion.verify_requirements 20271    # one term
```

This writes `data/verified_requirements/ee_{term}.json` (prerequisites and corequisites for every course; a listing with none is recorded as none listed). Hand-verified entries are kept, and the script stops if a converted rule disagrees with one. Course synchronization reruns it for any term whose records changed. `data/courses/` is not committed, so rerun it after collecting course data yourself.

## Example Questions

USC Advisor AI supports questions such as:

**Course discovery**

- Which EE courses cover machine learning?
- What courses should I consider if I am interested in cloud computing?
- Which courses teach computer networking?

**Course facts**

- How many units is EE 562?
- What about 562?
- Does EE 562 have any restrictions?
- Who teaches EE 510 in Fall 2026?
- What is the difference between EE 559 and EE 660?
- Should I take EE 559 or EE 541 first?
- How often is EE 562 offered?

**Catalog queries**

- Which 500-level EE courses have no prerequisites?
- Which EE courses meet on Fridays in Spring 2027?
- Which courses does Urbashi Mitra teach in Spring 2027?
- Which graduate courses cover signal processing?

**Prerequisites**

- What are the prerequisites for EE 562?
- I have completed EE 503 and EE 518. Can I take EE 512?
- I'm taking EE 503 and EE 510 this semester. Can I take EE 559?
- What courses require EE 503?
- What preparation is recommended before taking a course?

**Historical course information**

- Was EE 510 offered in Fall 2025?
- Which EE courses were listed in Spring 2026?
- How have course offerings changed across semesters?

**Syllabus information**

- What is the grading policy for EE 510 in Fall 2026?
- How much is the final project worth in EE 542?
- Does EE 542 require Python programming?
- What textbook does EE 510 use?
- What happens if I submit an EE 542 assignment late?

**Grading comparisons**

- Compare the grading policies of EE 510 and EE 542 in Fall 2026, including grade adjustments.

**Academic policies**

- What are USC's registration requirements?
- Where can international students find information about maintaining status?
- What should a student do when an academic policy requires an exception or approval?

Answers depend on the academic documents and verified records available in the local knowledge base.

## Updating Academic Data

Run:

```powershell
py -m ingestion.run_sync
```

The synchronization workflow checks academic data and rebuilds indexes when changes are detected. It also regenerates the verified requisite rules for any term whose records changed (see [Verified Requisites](#verified-requisites)).

The BGE discovery index can also be synchronized independently:

```powershell
py -m rag.sync_discovery_index
```

The general RAG index can be synchronized with:

```powershell
py -m rag.sync_index
```

## Testing

Run from the repository root in the configured virtual environment. The previous routing/memory milestone recorded 807 passing automated tests and 25/25 correctly routed conversational messages across the three advisors; these are historical development results, not a fresh execution of this uploaded snapshot.

```bash
python -m unittest discover -s tests -v
```


Run all automated unit tests:

```powershell
py -m unittest discover -s tests -v
```

Run syllabus grading tests:

```powershell
py -m unittest discover -s tests -p "test_syllabus_grading.py" -v
```

Run syllabus extraction tests:

```powershell
py -m unittest discover -s tests -p "test_syllabus_fact_extraction.py" -v
```

Run syllabus review tests:

```powershell
py -m unittest discover -s tests -p "test_syllabus_fact_review.py" -v
```

Run deterministic grading-comparison API tests:

```powershell
py -m unittest discover -s tests -p "test_syllabus_grading_comparison_api.py" -v
```

Run syllabus reranking tests:

```powershell
py -m unittest discover -s tests -p "test_syllabus_reranker.py" -v
```

Run prerequisite evaluation:

```powershell
py -m rag.evaluate_prerequisites
```

Run semantic course retrieval evaluation:

```powershell
py -m rag.evaluate_semantic_courses
```

Additional evaluation scripts compare embedding models and course-text formatting strategies.

## End-to-End Evaluation

`tests/full_scope_questions.json` holds 45 questions covering every question type: course facts, schedules, corequisites, personal prerequisite checks, availability, history, discovery, syllabi, grading comparisons, policy, OIS, waivers, specialist referrals, and unknown courses. Each question lists its expected category, decision, required and forbidden text, sources, and referral.

Run it through the real pipeline (index and Ollama; nothing is mocked):

```powershell
py -m rag.evaluate_end_to_end
py -m rag.evaluate_end_to_end --api http://127.0.0.1:8000/ask
py -m rag.evaluate_end_to_end --only adv-01 ref-02
```

Results are written to `reports/end_to_end_evaluation.json`.

## Course Question Evaluation

```powershell
py -m rag.evaluate_courses                     # labeled and golden parts
py -m rag.evaluate_courses --part labeled      # 54 hand-written questions, with the LLM
py -m rag.evaluate_courses --part golden       # generated from the records, LLM off
py -m rag.evaluate_courses --only code-01 cat-02
```

- **Labeled** (`tests/course_questions.json`): 54 questions grouped as course codes, semesters, record fields, course titles, multiple courses, eligibility, catalog queries, discovery, offering history, and unknown courses. Each states the courses and semesters that should be parsed and the expected answer text. `reference_date` pins "this semester".
- **Golden:** for every course in a semester (`--term`, default 20271), questions on title, units, description, prerequisites, schedule, instructor, and listing, plus eligibility: completing every listed course must satisfy the rule, and completing none must not. Expected values come from the records, and the answer must be built by rule.

Results are written to `reports/course_evaluation.json`.

## Fine-Tuning Dataset

```powershell
py -m rag.export_finetune_dataset --term 20271
```

This writes chat-format JSONL to `data/finetune/` (`sft_train.jsonl`, `sft_val.jsonl`, `stats.json`). Each example uses the exact prompt the backend sends the LLM, and its target answer comes from a fixed-rule path, so it is built from records and cites them in the `[n]` format. The end-to-end and held-out evaluation questions are excluded. No model is trained by this step; the data is ready for a LoRA fine-tune of Qwen 2.5 on a GPU machine.

## Retrieval Evaluation

Development and holdout experiments compare MiniLM and BGE embeddings for semantic course discovery.

The experiments evaluate:

- Hit@5
- Mean Reciprocal Rank at 5 (MRR@5)
- Precision@5
- Normalized Discounted Cumulative Gain at 5 (nDCG@5)

The selected BGE discovery approach improves semantic matching for questions that do not explicitly mention course titles.

Evaluation results are stored in the `reports/` directory.

## Limitations

- Course availability and enrollment eligibility must be verified against current official USC records.
- Historical course listings do not guarantee future offerings.
- Verified requisites reflect the Schedule of Classes listing; departments may apply other requirements, D-Clearance, or program rules.
- Many sections list no instructor until close to the semester, so instructor answers may be incomplete.
- Only EE courses are collected; other departments' courses can only be answered from imported syllabi.
- Syllabus coverage is currently limited to the imported proof-of-concept documents.
- Verified grading comparisons require reviewed grading profiles for every requested course and semester.
- Unavailable or unverified grading information is not treated as an established course policy.
- Reviewed grading profiles may not contain every policy described in the original syllabus.
- Some PDF text extraction artifacts may affect the formatting of retrieved quotations.
- AI-generated advising responses may require review by an official academic advisor.
- Academic data collection depends on the availability of USC source systems.
- The system does not replace official academic advising or authorized university decisions.

## Disclaimer

USC Advisor AI is an academic project developed for EE 542 at the University of Southern California.

It is not an official USC advising service.

Students should verify important academic decisions, including course requirements, registration eligibility, degree progress, and academic policies, with USC's official course catalog and authorized academic advisors.

## Advisor Personalities V2

V2 introduces configurable, context-aware academic advisor personalities
using the existing local Ollama model.

### Personalities

| Advisor | Archetype |
| --- | --- |
| Daniel Brooks | Collaborative explorer |
| Jennie Park | Supportive mentor |
| Arjun Patel | Practical coach |

All advisors are fictional AI personas.

### Features

- Dynamic personality-driven conversations.
- Student memory personalization.
- Adaptive communication preferences.
- Context-aware conversational follow-ups.
- Academic and safety routing safeguards.
- Clarification for unresolved contextual requests.
- Academic personality presentation without rewriting verified answers.
- Backward compatibility with V1.

### Start the application

See [local setup](#local-setup) or [AWS GPU setup](#aws-ec2-gpu-backend) for full installation and data initialization.

V2 is enabled by default. No additional configuration is required. Select Personal Advisor in the UI to use a personality; Fast is the initial UI mode.

Start the backend in PowerShell:

    py -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload

Start the frontend in a separate terminal:

    py -m streamlit run frontend/app.py

To optionally revert to V1, set TG_PERSONALITY_V2 to 0 before starting the backend.

To restore the default V2 behavior, remove the environment variable or set it to 1.

### Configuration

Advisor personalities are configured in:

    config/advisor_personalities.json

Modify the relevant profile and restart the backend.

New advisors also require matching registrations in the existing
identity, frontend selection and fallback configurations.

Personality behavior is independent of institution-specific academic
knowledge. No additional models, dependencies or paid APIs are required.

### Conversational reliability and student memory

- Student memory uses up to 60 recent conversation messages.
- Contextual routing examines up to 12 recent messages.
- Personality generation retains a bounded four-message history.
- Combined student profile statements and interest corrections are supported.
- Communication preferences are recognized deterministically.
- Memory recall uses student-provided information rather than retrieved
  university documents.
- Selective forgetting preserves unrelated student preferences.
- Conversational uncertainty requests clarification rather than
  automatically triggering academic retrieval.
- Advisor personality wording does not independently determine
  academic intent.
- Generated academic answers are checked for recognizable unsupported
  student coursework claims.
- Existing academic verification, citations and safety safeguards
  are preserved.

These improvements require no additional models, dependencies,
paid APIs or institution-specific personality rules.

### Known limitations

- Student memory depends on available conversation history.
- Forget commands do not permanently delete original chat messages.
- Long chains of short follow-ups remain limited.
- Semantic classification may misclassify ambiguous messages.
- Generated responses may contain repetitive language or unsupported
  assumptions.
- Safety routing is preliminary and does not replace professional support.

### Testing

    py -m unittest discover -s tests -v
