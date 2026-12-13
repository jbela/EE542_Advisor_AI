# USC Advisor AI

Final Project for EE 542 — Fall 2026  
Professor Young Cho  
University of Southern California

## Project Overview

USC Advisor AI is an AI-powered academic advising assistant designed to help students explore Electrical Engineering courses, understand prerequisites, review historical course offerings, access course syllabi, and find relevant USC academic policies.

The application combines structured USC academic data with retrieval-augmented generation (RAG), semantic search, verified academic information, and a locally hosted large language model.

The goal is to develop a digital academic advising assistant that provides accurate, source-grounded answers to common student questions while reducing reliance on manual information searches.

## Features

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
| Instructor | "Professor Mitra", "taught by Urbashi Mitra" |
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

## Local Setup

The application can run locally without an AWS GPU. Performance depends on the available CPU, memory, and GPU hardware.

### 1. Clone the repository

```powershell
git clone https://github.com/jbela/EE542_Advisor_AI.git
cd EE542_Advisor_AI
```

### 2. Install Python dependencies

```powershell
py -m pip install -r requirements.txt
```

### 3. Install Ollama

Download Ollama from:

https://ollama.com/download/windows

After installation, download the local language model:

```powershell
ollama pull qwen2.5:3b
```

Verify that Ollama is available:

```powershell
ollama list
```

Ensure the Ollama server is running before starting the backend.

### 4. Collect academic data

The repository excludes generated academic data and FAISS indexes. These must be created locally.

Run the automated academic synchronization:

```powershell
py -m ingestion.run_sync
```

This process discovers semesters, collects EE course records and USC policies, and builds the general RAG and BGE discovery indexes.

The first execution may take several minutes because embedding models must be downloaded and indexes generated.

### 5. Collect historical course records

To collect missing archived semesters within the configured five-year window:

```powershell
py -m ingestion.backfill_history --years 5
```

Historical backfill synchronizes both retrieval indexes after collecting academic data.

A dry run is also available:

```powershell
py -m ingestion.backfill_history --years 5 --dry-run
```

Academic collection requires access to USC data sources. Failed requests are reported, and historical coverage may be incomplete if sources are unavailable.

### 6. Initialize syllabus data

The repository includes two proof-of-concept syllabi:

- EE 510 — Linear Algebra, Fall 2026
- EE 542 — Internet and Cloud Computing, Fall 2026

The original PDFs are stored in:

```text
data/syllabus_poc/pdfs/
```

To import both syllabi and synchronize the general RAG index:

```powershell
py -m ingestion.import_poc_syllabi
```

This command generates local syllabus records and makes the documents searchable.

The repository also includes reviewed grading records in:

```text
data/syllabus_poc/reviewed_grading/
```

These records contain approved grading weights and policy statements that are validated against their original syllabus documents.

The initial reviewed data includes:

**EE 510**
- Homework: 20%
- Midterm: 40%
- Final: 40%
- Grade-threshold adjustment policy
- Participation-based grade adjustment policy

**EE 542**
- Attendance, participation, and quizzes: 15%
- Reading assignments: 10%
- Laboratory assignments: 25%
- Final project: 50%
- Late-submission penalty
- Grade-dispute procedure

The grading-profile system is designed to work with additional imported syllabi without requiring course-specific Python logic.

### 7. Start the backend

In a PowerShell terminal:

```powershell
py -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

The backend runs at:

http://127.0.0.1:8000

On startup the backend loads the retrieval models and the LLM in the
background so the first question is not slow. LLM settings can be changed
with environment variables (defaults shown):

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_MODEL` | `qwen2.5:3b` | Model used for generated answers |
| `OLLAMA_URL` | `http://127.0.0.1:11434/api/chat` | Ollama chat endpoint |
| `OLLAMA_KEEP_ALIVE` | `30m` | How long the model stays loaded between questions |
| `OLLAMA_TEMPERATURE` | `0` | Deterministic answers for repeatable runs |
| `OLLAMA_NUM_PREDICT` | `320` | Maximum answer length in tokens |
| `OLLAMA_RETRY_NUM_PREDICT` | `280` | Maximum length of the citation-repair retry |
| `OLLAMA_TIMEOUT` | `180` | LLM request timeout in seconds |
| `TG_WARMUP` | `1` | Set to `0` to skip the startup warm-up |
| `TG_LLM_TOOLS` | `0` | Set to `1` to let the LLM call academic rule checks as tools |

To measure LLM latency on a machine (for example a GPU instance):

```powershell
py tests/benchmark_llm_latency.py qwen2.5:3b qwen2.5:7b --runs 3
```

Results are written to `reports/llm_latency.csv`.

### 8. Start the frontend

In another PowerShell terminal:

```powershell
py -m streamlit run frontend/app.py
```

Open:

http://localhost:8501

Keep Ollama, FastAPI, and Streamlit running while using the application.

## Advisor Email Updates (Prototype)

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

The integration uses the `gmail.readonly` scope. Credentials, tokens, and imported email records are excluded from Git.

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
- Which courses does Professor Mitra teach in Spring 2027?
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

V2 is enabled by default. No additional configuration is required.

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
