# GenAI Recruitment Platform

## Project Overview

The GenAI Recruitment Platform is an AI-powered recruitment assistant designed to help recruiters screen resumes, identify suitable candidates, and make evidence-based hiring decisions.

The platform combines a file system assistant, a Retrieval-Augmented Generation (RAG) system, and a LangGraph-based recruitment agent.

### Key Components

1. **File System Assistant** – Helps access and work with candidate resume files.
2. **Production RAG System** – Retrieves relevant information from indexed documents to support evidence-based answers.
3. **Recruitment Agent** – Uses a LangGraph workflow to understand job descriptions, search and rank candidates, evaluate candidate evidence, and generate screening reports.

### Key Features

- Job description analysis and requirement extraction.
- Resume search using document retrieval.
- Candidate ranking and evidence-based evaluation.
- Targeted retrieval and deeper candidate evaluation.
- Final candidate recommendations and screening reports.
- Conversational recruiter interface.
- Candidate comparison and ranking explanations.
- Interview question generation.
- Recruiter feedback handling.

## Installation and Setup

### Prerequisites

- Python 3.11
- Git
- OpenRouter API key
- Required Python dependencies

### 1. Clone the Repository

```powershell
git clone <your-repository-url>
cd genai-recruitment-platform
```

### 2. Create and Activate a Virtual Environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

From the repository root, install the dependencies:

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

Configure the OpenRouter credentials in:

```text
projects/production_rag/.env
```

Add the required configuration:

```dotenv
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openrouter/free
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

Use your own valid API key. Never commit `.env` files or API credentials to Git.

### 5. Run the Recruitment Agent

From the repository root, execute:

```powershell
streamlit run projects/recruitment_agent/interface/app.py
```

Streamlit will display a local URL in the terminal. Open that URL in your browser to access the recruiter interface.

### 6. Run Tests

From the repository root:

```powershell
$env:PYTHONPATH = "$PWD\projects\production_rag;$PWD"
python -m pytest projects/recruitment_agent -v
```

The tests cover candidate search, candidate ranking, multi-round screening, and other recruitment-agent functionality.

## Project Structure

```text
recruitment_agent/
│
├── agent/
│   ├── graph.py
│   ├── nodes.py
│   └── state.py
│
├── interface/
│   └── app.py
│
├── services/
│   ├── candidate_indexer.py
│   ├── candidate_ranker.py
│   ├── candidate_registry.py
│   ├── profile_extractor.py
│   ├── resume_chunker.py
│   └── skill_normalizer.py
│
├── data/
│   └── agent_state.db
│
├── matching_agent.py
├── test_candidate_ranking.py
├── test_candidate_search.py
├── test_multi_round_screening_e2e.py
├── live_multiturn_test.py
└── README.md
```

### Main Components

| Component | Responsibility |
|---|---|
| `agent/graph.py` | Defines the LangGraph workflow and execution paths. |
| `agent/nodes.py` | Contains workflow node logic. |
| `agent/state.py` | Defines the shared agent state. |
| `interface/app.py` | Provides the Streamlit recruiter interface. |
| `services/` | Handles candidate indexing, extraction, ranking, and retrieval support. |
| `matching_agent.py` | Provides recruitment agent and conversational orchestration functionality. |
| `data/` | Stores agent-related data and state. |

## Technologies Used

- **Python 3.11** – Core programming language.
- **LangGraph** – Workflow orchestration.
- **OpenRouter** – LLM integration.
- **ChromaDB** – Vector storage and semantic retrieval.
- **Sentence Transformers** – Text embeddings.
- **Streamlit** – Conversational user interface.
- **SQLite** – Persistent workflow state.
- **Pytest** – Automated testing.

## Project Structure

```text
recruitment_agent/
│
├── agent/
│   ├── graph.py
│   ├── nodes.py
│   └── state.py
│
├── interface/
│   └── app.py
│
├── services/
│   ├── candidate_indexer.py
│   ├── candidate_ranker.py
│   ├── candidate_registry.py
│   ├── profile_extractor.py
│   ├── resume_chunker.py
│   └── skill_normalizer.py
│
├── data/
│   └── agent_state.db
│
├── matching_agent.py
├── test_candidate_ranking.py
├── test_candidate_search.py
├── test_multi_round_screening_e2e.py
├── live_multiturn_test.py
└── README.md
```

### Main Components

| Component | Responsibility |
|---|---|
| `agent/graph.py` | Defines the LangGraph workflow and execution paths. |
| `agent/nodes.py` | Contains workflow node logic. |
| `agent/state.py` | Defines the shared agent state. |
| `interface/app.py` | Provides the Streamlit recruiter interface. |
| `services/` | Handles candidate indexing, extraction, ranking, and retrieval support. |
| `matching_agent.py` | Provides recruitment agent and conversational orchestration functionality. |
| `data/` | Stores agent-related data and state. |

## Technologies Used

- **Python 3.11** – Core programming language.
- **LangGraph** – Workflow orchestration.
- **OpenRouter** – LLM integration.
- **ChromaDB** – Vector storage and semantic retrieval.
- **Sentence Transformers** – Text embeddings.
- **Streamlit** – Conversational user interface.
- **SQLite** – Persistent workflow state.
- **Pytest** – Automated testing.