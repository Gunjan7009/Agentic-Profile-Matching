# GenAI Recruitment Platform

An AI-powered recruitment platform that combines a File System Assistant, Production RAG System, and LangGraph-based Recruitment Agent to automate resume screening, candidate discovery, evaluation, and evidence-based hiring recommendations.

## Project Overview

The GenAI Recruitment Platform is a multi-project repository that integrates three components:

1. **File System Assistant** – Provides tools to access, search, read, and summarize candidate resume files.
2. **Production RAG System** – Implements document processing, chunking, embeddings, vector storage, semantic retrieval, and hybrid search.
3. **Recruitment Agent** – Uses LangGraph and RAG integrations to understand job descriptions, retrieve candidates, evaluate profiles, rank candidates, and generate screening reports.

The Recruitment Agent brings the capabilities of the other two projects together through dedicated adapters.

## Key Features

- Job description analysis and requirement extraction.
- Resume search using RAG-based retrieval.
- Candidate ranking based on job requirements.
- Multi-round candidate retrieval and evaluation.
- Evidence-based candidate recommendations.
- Conversational recruiter interface using Streamlit.
- Candidate comparison and ranking explanations.
- Interview question generation.
- Recruiter feedback handling.
- Candidate access management.

## Repository Architecture

The repository is organized into three independent but integrable projects.

### 1. File System Assistant

Located in `projects/file_system_assistant/`.

A command-line assistant that works with candidate resume files using an OpenAI-compatible API through RapidRouter.

Responsibilities:
- Access and read supported resume documents.
- Search for information within files.
- List available resumes.
- Generate requested resume summaries.

### 2. Production RAG System

Located in `projects/production_rag/`.

A Retrieval-Augmented Generation system designed for document processing and evidence-based information retrieval.

Responsibilities:
- Document extraction and processing.
- Text chunking and metadata handling.
- Sentence Transformer embeddings.
- ChromaDB vector storage.
- Semantic and keyword-based retrieval.
- Hybrid search and RAG-based question answering.
- Retrieval and QA evaluation.

### 3. Recruitment Agent

Located in `projects/recruitment_agent/`.

The main application that integrates the File System Assistant and Production RAG System through adapters.

Responsibilities:
- Extract requirements from job descriptions.
- Search and retrieve relevant candidates.
- Rank candidates against job requirements.
- Perform targeted retrieval and deeper candidate evaluation.
- Generate final recommendations and screening reports.
- Support recruiter conversations, candidate comparisons, and interview questions.

## LangGraph Workflow

The Recruitment Agent uses LangGraph to orchestrate the candidate screening process.

```mermaid
flowchart TD
    A([START]) --> B[Extract Requirements]
    B --> C[Search Candidates]
    C --> D[Rank Candidates]
    D --> E[Round 2 Targeted Retrieval]
    E --> F[Deep Candidate Evaluation]
    F --> G[Final Recommendations]
    G --> H[Generate Screening Report]
    H --> I([END])
```

The conversational recruiter interface also supports follow-up interactions such as comparing candidates, explaining rankings, refining requirements, and generating interview questions.

## Project Structure

```text
genai-recruitment-platform/
│
├── README.md
├── requirements.txt
├── pyproject.toml
├── .env.example
├── .gitignore
│
├── projects/
│   │
│   ├── file_system_assistant/
│   │   ├── README.md
│   │   ├── requirements.txt
│   │   ├── .env.example
│   │   ├── .gitignore
│   │   ├── fs_tools.py
│   │   ├── llm_file_assistant.py
│   │   ├── main.py
│   │   └── test_integration.py
│   │
│   ├── production_rag/
│   │   ├── README.md
│   │   ├── requirements.txt
│   │   ├── evals/
│   │   │   ├── evaluation_dataset.json
│   │   │   ├── retrieval_comparison_report.json
│   │   │   └── test_*.py
│   │   ├── notebooks/
│   │   │   └── rag_experiments.ipynb
│   │   ├── src/
│   │   │   ├── build_vector_store.py
│   │   │   ├── chunk_documents.py
│   │   │   ├── embedding_model.py
│   │   │   ├── extract_documents.py
│   │   │   ├── hybrid_search.py
│   │   │   ├── keyword_search.py
│   │   │   ├── qa_engine.py
│   │   │   ├── rag_pipeline.py
│   │   │   └── vector_store.py
│   │   └── tests/
│   │       ├── test_api.py
│   │       ├── test_hybrid_search.py
│   │       ├── test_keyword_search.py
│   │       ├── test_qa_engine.py
│   │       └── test_vector_store.py
│   │
│   └── recruitment_agent/
│       ├── README.md
│       ├── matching_agent.py
│       ├── agent/
│       │   ├── graph.py
│       │   ├── nodes.py
│       │   └── state.py
│       ├── integrations/
│       │   ├── filesystem_adapter.py
│       │   └── rag_adapter.py
│       ├── interface/
│       │   └── app.py
│       ├── models/
│       │   └── candidate.py
│       ├── services/
│       │   ├── candidate_indexer.py
│       │   ├── candidate_ranker.py
│       │   ├── candidate_registry.py
│       │   ├── conversation_handler.py
│       │   ├── profile_extractor.py
│       │   ├── requirement_extractor.py
│       │   ├── resume_chunker.py
│       │   └── skill_normalizer.py
│       ├── tools/
│       │   ├── candidate_comparison.py
│       │   └── interview_question_generator.py
│       └── tests/
│
└── tests/
    ├── test_agent_comparison.py
    ├── test_agent_interview.py
    ├── test_full_agent_integration.py
    ├── test_matching_agent.py
    └── ...
```

*Note: Runtime databases, source documents, candidate resumes, generated summaries, and vector database files are excluded from Git.*

## Installation and Setup

### Prerequisites

- Python 3.11
- Git
- OpenRouter API key
- RapidRouter API key (for the File System Assistant)

### 1. Clone the Repository

```powershell
git clone https://github.com/Gunjan7009/Agentic-Profile-Matching.git
cd Agentic-Profile-Matching
```

### 2. Create a Virtual Environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

From the repository root:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

For the Production RAG System and Recruitment Agent, create:

`projects/production_rag/.env`

Configure:

```dotenv
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openrouter/free
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

For the File System Assistant, create:

`projects/file_system_assistant/.env`

Configure:

```dotenv
RAPIDROUTER_API_KEY=your_rapidrouter_api_key
RAPIDROUTER_MODEL=google/gemma-4-31b-it:free
```

Use your own valid API keys. Never commit `.env` files or credentials to GitHub.

### 5. Run the Recruitment Agent

From the repository root:

```powershell
streamlit run projects/recruitment_agent/interface/app.py
```

Open the local URL displayed in your terminal to access the recruiter interface.

### 6. Run Tests

From the repository root:

```powershell
$env:PYTHONPATH = "$PWD\projects\production_rag;$PWD"
python -m pytest projects/recruitment_agent -v
```

To run the broader test suite:

```powershell
$env:PYTHONPATH = "$PWD\projects\production_rag;$PWD"
python -m pytest -v
```

## Technologies Used

| Technology | Purpose |
|---|---|
| Python 3.11 | Core development language |
| LangGraph | Recruitment workflow orchestration |
| OpenRouter | LLM integration for RAG and Recruitment Agent |
| RapidRouter | LLM integration for File System Assistant |
| ChromaDB | Vector database |
| Sentence Transformers | Text embeddings |
| Streamlit | Recruiter conversational interface |
| SQLite | Persistent application and workflow state |
| Pytest | Automated testing |

## Important Notes

- The Recruitment Agent depends on the Production RAG and File System Assistant integrations.
- API credentials must be configured locally.
- Candidate resumes and generated data are not included in the public repository.
- Vector databases and indexes may need to be generated locally before running retrieval workflows.
- Refer to the individual project READMEs for component-specific instructions.

## Author

**Gunjan Dixit**
