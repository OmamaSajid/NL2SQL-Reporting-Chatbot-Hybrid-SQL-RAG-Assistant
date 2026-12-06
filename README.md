# 🎓 NL2SQL Reporting Chatbot — Hybrid SQL + RAG Assistant

> Ask questions in plain language (English or Roman Urdu) and get answers from **both** your structured database and your unstructured policy documents, through a single chat interface.

NL2SQL Reporting Chatbot is a hybrid AI assistant built for university and institutional administration. A supervisor agent decides whether a question needs **live data** (answered by generating, validating and running SQL) or **policy knowledge** (answered by Retrieval-Augmented Generation over uploaded PDFs), then returns a clear, cited, exportable answer.

![Home screen](docs/screenshots/nl1.png)

---

## 📑 Table of Contents

- [Features](#-features)
- [Screenshots](#-screenshots)
- [Architecture](#-architecture)
- [Example Questions](#-example-questions)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Tech Stack](#-tech-stack)
- [Testing](#-testing)
- [Safety Notes](#-safety-notes)
- [Roadmap](#-roadmap)
- [Contributing](#-contributing)

---

## ✨ Features

### 🗄️ Natural Language → SQL
- Converts plain-language questions into read-only SQL queries.
- **Multilingual input**: English and Roman Urdu, e.g. *"Mujhy students jinki attendace 70 sey uper hy wo dikhao"*.
- Shows the **translated SQL query** for every result, so nothing is a black box.
- Adds automatic row limits (`LIMIT 500`) to protect the database.
- Handles joins across tables (students, departments, attendance, fees and more) from a single question.
- A **validator** checks generated SQL against the schema, and a **repair agent** fixes failed queries automatically.

### 📚 Policy Q&A with RAG
- Answers questions about rules, regulations, fees, refunds, discipline, library rules and affiliation workflows.
- Retrieves the most relevant chunks from uploaded PDFs using a vector store, then generates a grounded answer.
- Every answer includes **source citations** (document, section and page number) so users can verify it.

### 🧠 Intelligent Routing
- A supervisor agent classifies each question as **SQL** or **POLICY** and sends it down the right pipeline.
- A badge on the result header (`SQL` / `POLICY`) shows which path answered.
- A **fallback suggester** offers alternative questions when nothing useful is found.

### 🛡️ Data Quality Detection
- Every SQL result is scanned for anomalies and flagged, e.g. *"4 data quality issue(s) found in 6 records"*.
- Catches impossible values (such as attendance above 100%), duplicates and inconsistent records.

### 📊 Multiple Result Views
Switch the same result between **Table, Cards, Report, Dashboard, Minimal and Analytics** views.

### 📥 Export
Download results as **CSV, Excel or PDF**, and choose which source formats to fetch from.

### 🔐 Policy Admin Panel
- Admin-only panel protected by an API key.
- **Upload, list and remove** policy PDFs.
- Shows per-document status, chunk counts and upload date, plus totals for the whole knowledge base.
- Documents are chunked, embedded and indexed automatically on upload.

### ⚙️ Production-minded Extras
- Rate limiting, centralized error handling and environment-based configuration.
- Test suites for the chunker, embedder, vector store, RAG, schema, supervisor, validator, admin routes and more.

---

## 🖼️ Screenshots

### Natural language → SQL

| English query with data quality report | Roman Urdu query |
|---|---|
| ![SQL result with data quality](docs/screenshots/nl14.jpeg) | ![Roman Urdu query](docs/screenshots/nl5.jpeg) |

| Full table view | Unpaid fees query |
|---|---|
| ![Table view](docs/screenshots/nl3.jpeg) | ![Unpaid fees](docs/screenshots/nl12.jpeg) |

### Policy Q&A (RAG) with citations

| Disciplinary action | Cited sources |
|---|---|
| ![Cheating policy answer](docs/screenshots/nl6.jpeg) | ![Cheating policy sources](docs/screenshots/nl8.jpeg) |

| Fee structure | Affiliation workflow |
|---|---|
| ![Fee structure](docs/screenshots/nl11.jpeg) | ![Affiliation workflow](docs/screenshots/nl13.jpeg) |

### Admin panel and export

| Policy admin panel | Uploaded documents |
|---|---|
| ![Admin panel](docs/screenshots/nl9.png) | ![Uploaded documents](docs/screenshots/nl10.png) |

| Data format selection and export | Loading state |
|---|---|
| ![Export](docs/screenshots/nl4.png) | ![Loading](docs/screenshots/nl2.png) |

---

## 🏗️ Architecture

```
                        ┌──────────────────────┐
   User question ─────▶ │  Supervisor / Router │
                        └─────────┬────────────┘
                 ┌────────────────┴─────────────────┐
                 ▼                                  ▼
        ┌─────────────────┐                ┌──────────────────┐
        │  SQL pipeline   │                │   RAG pipeline   │
        │ schema context  │                │ embed the query  │
        │ → SQL agent     │                │ → vector search  │
        │ → validator     │                │ → grounded LLM   │
        │ → repair loop   │                │   answer + cites │
        │ → executor      │                └────────┬─────────┘
        │ → quality check │                         │
        └────────┬────────┘                         │
                 ▼                                  ▼
          Table / Cards / Report /          Cited answer with
          Dashboard / Analytics             source documents
                 │                                  │
                 └──────────► CSV · Excel · PDF ◄───┘
```

**Ingestion flow (admin):** `PDF upload → text extraction → chunking → embeddings → vector store`

---

## 💬 Example Questions

| Type | Question |
|------|----------|
| SQL | *Show me students from Computer Science department that have attendance above 70* |
| SQL | *Kon sey students ki fee paid nahe?* |
| SQL | *Show top 5 students by GPA.* |
| SQL | *What is the total number of students in each department?* |
| Policy | *What disciplinary action should be taken on cheating?* |
| Policy | *Fee structure batao* |
| Policy | *What is the workflow a college must follow to obtain affiliation?* |
| Policy | *What is the fee refund policy?* |

---

## 📁 Project Structure

```
nl2sql_app/
├── app.py                 # Application entry point
├── ingest_all.py          # Bulk ingestion of policy PDFs
├── requirements.txt
├── .env.example           # Template for environment variables
├── agents/                # Supervisor, SQL agent, validator, repair agent,
│                          # executor, data quality checker, RAG agent,
│                          # fallback suggester, response builder
├── config/                # Database configuration
├── knowledge/             # Chunker, embedder, vector store, document loader,
│                          # policy registry, admin routes
├── metadata/              # Table relationship metadata
├── schemas/               # Schema build and metadata generation
├── workflows/             # Main and SQL workflows
├── templates/             # index.html and admin.html
├── static/                # Frontend assets
├── docs/screenshots/      # README images
└── test_*.py              # Tests
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- A MySQL database with your university data
- A [Groq](https://console.groq.com) API key

### 1. Clone and install

```bash
git clone https://github.com/<your-username>/nl2sql_app.git
cd nl2sql_app

python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and fill in your values:

```bash
copy .env.example .env         # macOS/Linux: cp .env.example .env
```

```env
GROQ_API_KEY=your_groq_api_key

DB_HOST=localhost
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_NAME=your_db_name

ADMIN_API_KEY=your_admin_key
```

### 3. Add policy documents

Place your PDFs in the `policies/` folder and run:

```bash
python ingest_all.py
```

You can also upload PDFs later through the **Policy Admin Panel**. The vector store is rebuilt locally and is not stored in the repository.

### 4. Run

```bash
python app.py
```

Open the app in your browser and start asking questions.

---

## 🧰 Tech Stack

| Layer | Technology |
|-------|------------|
| Language | Python |
| LLM | Groq API |
| Vector store | ChromaDB |
| Database | MySQL |
| Frontend | HTML, CSS, JavaScript |
| Exports | CSV, Excel, PDF |

---

## 🧪 Testing

```bash
pytest
```

---

## 🔒 Safety Notes

- SQL generation is intended to be **read-only**, with automatic row limits and schema validation.
- Sensitive columns (such as account passwords) are excluded from the schema the model sees.
- Policy answers are **grounded in uploaded documents** and cite their sources.
- The admin panel is protected by an API key. Never commit your `.env` file.

---

## 🗺️ Roadmap

- [ ] Word, Excel and other file formats for RAG ingestion
- [ ] Chat history and follow-up questions
- [ ] Role-based access control
- [ ] Charts generated automatically from query results
- [ ] More languages (Urdu script, Pashto)

---

## 🤝 Contributing

Contributions are welcome. Fork the repo, create a feature branch, add tests and open a pull request.

## 📄 License

Add your license here (for example, MIT).
