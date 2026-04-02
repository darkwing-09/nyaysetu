# NyayaSetu — Production Implementation Document

> **Version:** 1.0  
> **Date:** 2026-04-02  
> **Target Builder:** Gemini 3.1 Max  
> **Architecture Style:** Modular Monolith (FastAPI) → Future Microservices  

---

## 1. System Architecture Overview

### 1.1 High-Level Architecture (Textual)

```
┌─────────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐     │
│  │  React Web   │  │ Android App  │  │  Admin Panel (React)  │     │
│  │  (Vite+TS)   │  │ (Kotlin)     │  │                       │     │
│  └──────┬───────┘  └──────┬───────┘  └───────────┬───────────┘     │
└─────────┼─────────────────┼──────────────────────┼─────────────────┘
          │ REST/WS         │ REST/WS              │ REST
          ▼                 ▼                      ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     API GATEWAY / FastAPI                            │
│  ┌────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────┐  │
│  │  Auth  │ │Complaints│ │   FIR    │ │ Lawyers  │ │ Messaging │  │
│  │ Module │ │  Module  │ │  Module  │ │  Module  │ │  Module   │  │
│  └────┬───┘ └────┬─────┘ └────┬─────┘ └────┬─────┘ └─────┬─────┘  │
│       │          │            │             │             │         │
│       ▼          ▼            ▼             ▼             ▼         │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │              AI ORCHESTRATION ENGINE                         │    │
│  │  ┌───────────────┐  ┌──────────────┐  ┌──────────────────┐ │    │
│  │  │Intent Classif.│  │ Query Router │  │ Response Builder │ │    │
│  │  └───────┬───────┘  └──────┬───────┘  └────────┬─────────┘ │    │
│  │          │                 │                    │            │    │
│  │          ▼                 ▼                    ▼            │    │
│  │  ┌─────────────────────────────────────────────────────┐    │    │
│  │  │              RAG PIPELINE                            │    │    │
│  │  │  Embedding → FAISS Retrieval → PageIndex Lookup     │    │    │
│  │  │  → Reranking → Context Assembly → LLM Generation    │    │    │
│  │  └─────────────────────────────────────────────────────┘    │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │
│  │  Processing  │  │   Realtime   │  │     Storage Layer        │  │
│  │  Whisper/OCR │  │  WebSockets  │  │  PostgreSQL + FAISS      │  │
│  │              │  │  + Redis     │  │  + Redis + DuckDB        │  │
│  └──────────────┘  └──────────────┘  └──────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

### 1.2 Data Flow

1. **User Input** → Client sends query/document/voice/image via REST or WebSocket.
2. **Auth Gate** → JWT validation + role resolution (`base_role` / `approved_role`).
3. **AI Orchestrator** → Intent classification determines pipeline (legal_qa | fir_generation | case_analysis | document_draft | contract_review | evidence_analysis | research).
4. **RAG Pipeline** → Query → BGE embedding → FAISS top-k retrieval → PageIndex structural lookup → Reranker → Context window assembly.
5. **LLM Reasoning** → OpenAI API call with structured prompt + retrieved context → Structured JSON output.
6. **Post-Processing** → Output validation, citation linking, completeness scoring.
7. **Persistence** → Result stored in PostgreSQL, audit logged, notifications dispatched via Redis pub/sub → WebSocket push.

### 1.3 AI Orchestration Layer

The AI is NOT a standalone chatbot. It is an **orchestration engine** that:
- Classifies user intent into discrete pipeline types
- Routes to specialized sub-engines (FIR generator, case analyzer, research engine, etc.)
- Each sub-engine has its own prompt template, retrieval strategy, and output schema
- All outputs are structured JSON, never raw text
- Every response includes `sources[]`, `confidence_score`, `disclaimers[]`

---

## 2. Tech Stack (Strict)

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Backend Framework** | FastAPI 0.110+ | Async API server, WebSocket support |
| **ORM** | SQLAlchemy 2.0 (async) | Database models, migrations via Alembic |
| **Primary DB** | PostgreSQL 16 | Users, complaints, FIRs, cases, messages |
| **Vector DB** | FAISS (faiss-cpu) | Legal corpus vector index |
| **Corpus Analytics** | DuckDB | Chunk analytics, ingestion state, corpus mappings |
| **Cache / Pub-Sub** | Redis 7 | Session cache, rate limiting, WebSocket event bus |
| **AI Primary** | OpenAI API (GPT-4o) | LLM reasoning, structured outputs |
| **Embeddings** | BGE-M3 (multilingual) via sentence-transformers | Query + corpus embedding |
| **Reranker** | bge-reranker-v2-m3 | Post-retrieval reranking |
| **Speech-to-Text** | OpenAI Whisper (whisper-large-v3) | Voice FIR transcription |
| **OCR** | Tesseract 5.x + pytesseract | Complaint image extraction |
| **Frontend Web** | React 18 + Vite + TypeScript | SPA web client |
| **Mobile** | Kotlin + Jetpack Compose | Android native app |
| **Realtime** | FastAPI WebSockets + Redis Pub/Sub | Live updates, chat |
| **Task Queue** | Celery + Redis broker | Async processing (OCR, Whisper, embeddings) |
| **Containerization** | Docker + Docker Compose | Dev/prod deployment |
| **Reverse Proxy** | Nginx | SSL termination, static serving |

---

## 3. Backend Architecture (Detailed)

### 3.1 Folder Structure

```
nyaysetu-backend/
├── alembic/                          # DB migrations
│   ├── versions/
│   └── env.py
├── app/
│   ├── __init__.py
│   ├── main.py                       # FastAPI app factory, middleware, CORS
│   ├── config.py                     # Settings via pydantic-settings
│   ├── dependencies.py               # Shared DI (db session, current_user, etc.)
│   │
│   ├── core/                         # Cross-cutting concerns
│   │   ├── security.py               # JWT encode/decode, password hashing
│   │   ├── permissions.py            # Role-based permission decorators
│   │   ├── exceptions.py             # Custom exception classes
│   │   ├── middleware.py             # Rate limiting, request logging
│   │   └── events.py                # Redis pub/sub event dispatcher
│   │
│   ├── models/                       # SQLAlchemy ORM models
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── complaint.py
│   │   ├── fir.py
│   │   ├── case.py
│   │   ├── lawyer.py
│   │   ├── message.py
│   │   ├── document.py
│   │   ├── evidence.py
│   │   └── notification.py
│   │
│   ├── schemas/                      # Pydantic request/response schemas
│   │   ├── auth.py
│   │   ├── user.py
│   │   ├── complaint.py
│   │   ├── fir.py
│   │   ├── case.py
│   │   ├── lawyer.py
│   │   ├── message.py
│   │   ├── document.py
│   │   ├── evidence.py
│   │   └── ai.py
│   │
│   ├── api/                          # Route handlers (thin controllers)
│   │   ├── __init__.py
│   │   ├── v1/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── users.py
│   │   │   ├── complaints.py
│   │   │   ├── fir.py
│   │   │   ├── cases.py
│   │   │   ├── ai.py
│   │   │   ├── lawyers.py
│   │   │   ├── messaging.py
│   │   │   ├── documents.py
│   │   │   ├── evidence.py
│   │   │   ├── admin.py
│   │   │   ├── tracking.py
│   │   │   └── social.py
│   │   └── ws/
│   │       ├── __init__.py
│   │       ├── chat.py               # Real-time messaging WebSocket
│   │       └── notifications.py      # Live notification WebSocket
│   │
│   ├── services/                     # Business logic layer
│   │   ├── auth_service.py
│   │   ├── user_service.py
│   │   ├── complaint_service.py
│   │   ├── fir_service.py
│   │   ├── case_service.py
│   │   ├── lawyer_service.py
│   │   ├── message_service.py
│   │   ├── document_service.py
│   │   ├── evidence_service.py
│   │   ├── admin_service.py
│   │   ├── tracking_service.py
│   │   ├── social_service.py
│   │   └── notification_service.py
│   │
│   ├── ai/                           # AI Orchestration Engine
│   │   ├── __init__.py
│   │   ├── orchestrator.py           # Main intent router
│   │   ├── intent_classifier.py      # Classify query intent
│   │   ├── rag/
│   │   │   ├── __init__.py
│   │   │   ├── embedder.py           # BGE embedding wrapper
│   │   │   ├── retriever.py          # FAISS search + PageIndex lookup
│   │   │   ├── reranker.py           # Cross-encoder reranking
│   │   │   └── context_builder.py    # Assemble context window
│   │   ├── pipelines/
│   │   │   ├── legal_qa.py           # Legal Q&A pipeline
│   │   │   ├── fir_generator.py      # FIR generation pipeline
│   │   │   ├── case_analyzer.py      # Case analysis pipeline
│   │   │   ├── document_drafter.py   # Document drafting pipeline
│   │   │   ├── contract_reviewer.py  # Contract analysis pipeline
│   │   │   ├── evidence_analyzer.py  # Evidence analysis pipeline
│   │   │   ├── research_engine.py    # Legal research pipeline
│   │   │   ├── bns_predictor.py      # BNS section prediction
│   │   │   ├── jurisdiction.py       # Police jurisdiction detection
│   │   │   ├── completeness.py       # FIR completeness checker
│   │   │   ├── case_strength.py      # Case strength estimator
│   │   │   └── crime_pattern.py      # Crime pattern detection
│   │   ├── prompts/
│   │   │   ├── legal_qa.txt
│   │   │   ├── fir_generation.txt
│   │   │   ├── case_analysis.txt
│   │   │   ├── document_draft.txt
│   │   │   ├── contract_review.txt
│   │   │   ├── evidence_analysis.txt
│   │   │   └── system_base.txt
│   │   └── output_schemas.py         # Pydantic models for structured AI outputs
│   │
│   ├── processing/                   # Input processing
│   │   ├── ocr.py                    # Tesseract OCR wrapper
│   │   ├── whisper.py                # Whisper STT wrapper
│   │   └── text_cleaner.py           # Text normalization
│   │
│   └── tasks/                        # Celery async tasks
│       ├── __init__.py
│       ├── ocr_tasks.py
│       ├── whisper_tasks.py
│       ├── embedding_tasks.py
│       └── notification_tasks.py
│
├── corpus/                           # Legal corpus management
│   ├── ingestion/
│   │   ├── fetch_india_code.py
│   │   ├── fetch_gazette.py
│   │   ├── fetch_judgments.py
│   │   ├── cleaner.py
│   │   ├── chunker.py
│   │   └── indexer.py                # Build FAISS index
│   ├── data/
│   │   ├── raw/                      # Raw downloaded legal docs
│   │   ├── cleaned/                  # Cleaned text
│   │   ├── chunks/                   # JSONL chunk files
│   │   └── indices/                  # FAISS .index + .pkl metadata
│   └── pageindex/
│       ├── builder.py                # Build PageIndex hierarchies
│       └── data/                     # PageIndex JSON files
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/
│
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── alembic.ini
└── .env.example
```

### 3.2 Module Dependency Flow

```
auth ──────────────────────────────────────────┐
  │                                             │
  ▼                                             │
users ─────────────────┬────────────────────────┤
  │                    │                        │
  ▼                    ▼                        │
complaints ──► fir ──► cases                    │
  │            │        │                       │
  │            │        ▼                       ▼
  │            │     tracking ◄──────────── admin
  │            │        │
  ▼            ▼        ▼
  └────────► ai_orchestrator ◄── legal_retrieval (RAG)
                  │
                  ├──► lawyers
                  ├──► documents
                  ├──► evidence
                  └──► messaging ──► notifications (Redis)
```

**Rules:**
- `api/` layer NEVER contains business logic — it delegates to `services/`.
- `services/` layer calls `models/` for DB ops and `ai/` for AI ops.
- `ai/orchestrator.py` is the ONLY entry point into the AI layer from services.
- All cross-module communication goes through service-layer imports, never direct model access.

---

## 4. Database Design

### 4.1 Full Schema

#### `users`
```sql
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) UNIQUE NOT NULL,
    phone           VARCHAR(15) UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    full_name       VARCHAR(255) NOT NULL,
    base_role       VARCHAR(20) DEFAULT 'citizen',        -- always 'citizen'
    requested_role  VARCHAR(20) DEFAULT NULL,              -- 'lawyer' | 'police' | NULL
    approved_role   VARCHAR(20) DEFAULT NULL,              -- 'lawyer' | 'police' | NULL
    role_approved_at TIMESTAMPTZ,
    role_approved_by UUID REFERENCES users(id),
    avatar_url      TEXT,
    is_active       BOOLEAN DEFAULT TRUE,
    is_verified     BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_approved_role ON users(approved_role);
```

#### `lawyer_profiles`
```sql
CREATE TABLE lawyer_profiles (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    bar_council_id      VARCHAR(100) NOT NULL,
    license_number      VARCHAR(100),
    specializations     TEXT[],                           -- ARRAY of specialization tags
    experience_years    INTEGER DEFAULT 0,
    bio                 TEXT,
    education           TEXT,
    courts_practiced    TEXT[],
    languages           TEXT[],
    consultation_fee    DECIMAL(10, 2),
    is_available        BOOLEAN DEFAULT TRUE,
    rating_avg          DECIMAL(3, 2) DEFAULT 0.00,
    rating_count        INTEGER DEFAULT 0,
    location_city       VARCHAR(100),
    location_state      VARCHAR(100),
    verification_doc_url TEXT,
    verification_status VARCHAR(20) DEFAULT 'pending',    -- pending | approved | rejected
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_lawyer_specializations ON lawyer_profiles USING GIN(specializations);
CREATE INDEX idx_lawyer_city ON lawyer_profiles(location_city);
CREATE INDEX idx_lawyer_rating ON lawyer_profiles(rating_avg DESC);
```

#### `police_profiles`
```sql
CREATE TABLE police_profiles (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    badge_number        VARCHAR(50) NOT NULL,
    rank                VARCHAR(50),
    station_name        VARCHAR(255),
    station_code        VARCHAR(50),
    district            VARCHAR(100),
    state               VARCHAR(100),
    jurisdiction_area   TEXT,
    verification_doc_url TEXT,
    verification_status VARCHAR(20) DEFAULT 'pending',
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_police_station ON police_profiles(station_code);
CREATE INDEX idx_police_district ON police_profiles(district);
```

#### `complaints`
```sql
CREATE TABLE complaints (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    title           VARCHAR(500) NOT NULL,
    description     TEXT NOT NULL,
    input_type      VARCHAR(20) NOT NULL,                 -- 'manual' | 'ocr' | 'voice'
    raw_input_url   TEXT,                                 -- uploaded file path
    extracted_text  TEXT,                                  -- OCR/Whisper output
    incident_date   DATE,
    incident_time   TIME,
    incident_location TEXT,
    incident_district VARCHAR(100),
    incident_state  VARCHAR(100),
    category        VARCHAR(100),
    status          VARCHAR(30) DEFAULT 'submitted',      -- submitted | processing | converted | rejected
    ai_analysis     JSONB,                                -- structured AI output
    mapped_sections TEXT[],                                -- predicted BNS sections
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_complaints_user ON complaints(user_id);
CREATE INDEX idx_complaints_status ON complaints(status);
CREATE INDEX idx_complaints_district ON complaints(incident_district);
```

#### `firs`
```sql
CREATE TABLE firs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    complaint_id        UUID REFERENCES complaints(id),
    filed_by            UUID NOT NULL REFERENCES users(id),
    assigned_officer    UUID REFERENCES users(id),
    fir_number          VARCHAR(50) UNIQUE,
    status              VARCHAR(30) DEFAULT 'draft',       -- draft | review | submitted | police_review | closed
    incident_summary    TEXT NOT NULL,
    incident_date       DATE,
    incident_time       TIME,
    incident_location   TEXT,
    accused_details     JSONB,                             -- [{name, description, known}]
    victim_details      JSONB,
    witness_details     JSONB,                             -- [{name, contact, statement}]
    evidence_refs       UUID[],                            -- references to evidence table
    mapped_bns_sections TEXT[],
    legal_reasoning     TEXT,
    jurisdiction_station VARCHAR(255),
    jurisdiction_confidence DECIMAL(3, 2),
    completeness_score  DECIMAL(3, 2),
    completeness_gaps   JSONB,                             -- [{field, suggestion}]
    case_strength_score DECIMAL(3, 2),
    ai_metadata         JSONB,                             -- full AI pipeline output
    current_version     INTEGER DEFAULT 1,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_firs_complaint ON firs(complaint_id);
CREATE INDEX idx_firs_status ON firs(status);
CREATE INDEX idx_firs_officer ON firs(assigned_officer);
CREATE INDEX idx_firs_station ON firs(jurisdiction_station);
```

#### `fir_versions`
```sql
CREATE TABLE fir_versions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fir_id          UUID NOT NULL REFERENCES firs(id) ON DELETE CASCADE,
    version_number  INTEGER NOT NULL,
    snapshot        JSONB NOT NULL,                        -- full FIR state at this version
    changed_by      UUID NOT NULL REFERENCES users(id),
    change_reason   TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_fir_versions_fir ON fir_versions(fir_id);
```

#### `cases`
```sql
CREATE TABLE cases (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fir_id              UUID REFERENCES firs(id),
    complainant_id      UUID NOT NULL REFERENCES users(id),
    assigned_lawyer_id  UUID REFERENCES users(id),
    title               VARCHAR(500),
    status              VARCHAR(30) DEFAULT 'created',     -- created | analyzed | assigned | in_progress | resolved | closed
    case_type           VARCHAR(100),
    ai_analysis         JSONB,                             -- full case analysis output
    applicable_laws     TEXT[],
    legal_reasoning     TEXT,
    evidence_summary    TEXT,
    recommended_actions JSONB,
    strength_score      DECIMAL(3, 2),
    priority            VARCHAR(20) DEFAULT 'medium',      -- low | medium | high | critical
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_cases_complainant ON cases(complainant_id);
CREATE INDEX idx_cases_lawyer ON cases(assigned_lawyer_id);
CREATE INDEX idx_cases_status ON cases(status);
```

#### `conversations`
```sql
CREATE TABLE conversations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    type            VARCHAR(20) NOT NULL,                  -- 'direct' | 'case' | 'consultation'
    case_id         UUID REFERENCES cases(id),
    created_by      UUID NOT NULL REFERENCES users(id),
    title           VARCHAR(255),
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
```

#### `conversation_participants`
```sql
CREATE TABLE conversation_participants (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id),
    joined_at       TIMESTAMPTZ DEFAULT NOW(),
    last_read_at    TIMESTAMPTZ,
    UNIQUE(conversation_id, user_id)
);
CREATE INDEX idx_conv_participants_user ON conversation_participants(user_id);
```

#### `messages`
```sql
CREATE TABLE messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    sender_id       UUID NOT NULL REFERENCES users(id),
    content         TEXT NOT NULL,
    message_type    VARCHAR(20) DEFAULT 'text',            -- text | file | system
    file_url        TEXT,
    is_edited       BOOLEAN DEFAULT FALSE,
    is_deleted      BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_messages_conversation ON messages(conversation_id, created_at DESC);
CREATE INDEX idx_messages_sender ON messages(sender_id);
```

#### `ratings`
```sql
CREATE TABLE ratings (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lawyer_id       UUID NOT NULL REFERENCES users(id),
    rated_by        UUID NOT NULL REFERENCES users(id),
    case_id         UUID REFERENCES cases(id),
    score           INTEGER NOT NULL CHECK (score >= 1 AND score <= 5),
    review          TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(lawyer_id, rated_by, case_id)
);
CREATE INDEX idx_ratings_lawyer ON ratings(lawyer_id);
```

#### `documents`
```sql
CREATE TABLE documents (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    case_id         UUID REFERENCES cases(id),
    fir_id          UUID REFERENCES firs(id),
    doc_type        VARCHAR(50) NOT NULL,                  -- legal_notice | complaint | affidavit | contract | support_letter
    title           VARCHAR(500),
    content         TEXT NOT NULL,
    ai_generated    BOOLEAN DEFAULT FALSE,
    template_used   VARCHAR(100),
    metadata        JSONB,
    file_url        TEXT,
    status          VARCHAR(20) DEFAULT 'draft',           -- draft | finalized
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_documents_user ON documents(user_id);
CREATE INDEX idx_documents_case ON documents(case_id);
```

#### `evidence`
```sql
CREATE TABLE evidence (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    uploaded_by     UUID NOT NULL REFERENCES users(id),
    fir_id          UUID REFERENCES firs(id),
    case_id         UUID REFERENCES cases(id),
    evidence_type   VARCHAR(50) NOT NULL,                  -- image | document | audio | video | text
    file_url        TEXT NOT NULL,
    original_name   VARCHAR(500),
    extracted_text  TEXT,
    ai_analysis     JSONB,                                 -- entities, timeline, key facts
    file_size_bytes BIGINT,
    mime_type       VARCHAR(100),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_evidence_fir ON evidence(fir_id);
CREATE INDEX idx_evidence_case ON evidence(case_id);
```

#### `notifications`
```sql
CREATE TABLE notifications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id),
    type            VARCHAR(50) NOT NULL,                  -- fir_update | message | case_update | approval | system
    title           VARCHAR(255) NOT NULL,
    body            TEXT,
    data            JSONB,                                 -- deep-link metadata
    is_read         BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_notifications_user ON notifications(user_id, is_read, created_at DESC);
```

#### `social_posts`
```sql
CREATE TABLE social_posts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    author_id       UUID NOT NULL REFERENCES users(id),
    content         TEXT NOT NULL,
    post_type       VARCHAR(30) DEFAULT 'knowledge',       -- knowledge | question | case_study | announcement
    tags            TEXT[],
    likes_count     INTEGER DEFAULT 0,
    comments_count  INTEGER DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_social_posts_author ON social_posts(author_id);
CREATE INDEX idx_social_posts_tags ON social_posts USING GIN(tags);
```

#### `audit_log`
```sql
CREATE TABLE audit_log (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID REFERENCES users(id),
    action          VARCHAR(100) NOT NULL,
    resource_type   VARCHAR(50),
    resource_id     UUID,
    details         JSONB,
    ip_address      INET,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_audit_user ON audit_log(user_id, created_at DESC);
```

### 4.2 Indexing Strategy

| Table | Index Type | Columns | Purpose |
|-------|-----------|---------|---------|
| users | B-tree | email | Login lookup |
| users | B-tree | approved_role | Role-based queries |
| lawyer_profiles | GIN | specializations | Array containment search |
| lawyer_profiles | B-tree | rating_avg DESC | Ranking queries |
| complaints | B-tree | (user_id, status) | User dashboard |
| complaints | B-tree | incident_district | Geographic filtering |
| firs | B-tree | status | Pipeline stage queries |
| messages | B-tree | (conversation_id, created_at DESC) | Chat pagination |
| notifications | B-tree | (user_id, is_read, created_at DESC) | Unread-first retrieval |

---

## 5. AI Orchestration Engine

### 5.1 Intent Classification

The orchestrator classifies every incoming query into a pipeline type using a two-stage approach:

**Stage 1: Rule-based pre-filter**
```python
INTENT_KEYWORDS = {
    "fir_generation": ["fir", "first information report", "file complaint", "police report", "lodge fir"],
    "case_analysis": ["analyze case", "case strength", "what are my chances", "legal analysis"],
    "legal_research": ["find law", "search statute", "bns section", "legal provision", "case law"],
    "document_draft": ["draft notice", "legal notice", "write complaint", "affidavit", "contract draft"],
    "contract_review": ["review contract", "analyze agreement", "contract risk", "clause analysis"],
    "evidence_analysis": ["analyze evidence", "evidence review", "examine proof"],
    "legal_qa": []  # default fallback
}
```

**Stage 2: LLM-based classification (if ambiguous)**
```python
INTENT_CLASSIFICATION_PROMPT = """
Classify the following user query into exactly one intent:
- legal_qa: General legal question
- fir_generation: User wants to file/generate an FIR
- case_analysis: User wants case strength/legal analysis
- legal_research: User wants to search laws/statutes/judgments
- document_draft: User wants to draft a legal document
- contract_review: User wants contract analysis
- evidence_analysis: User wants evidence examined

Query: {query}
Output JSON: {"intent": "<intent>", "confidence": <0.0-1.0>}
"""
```

### 5.2 Query Routing

```python
class AIOrchestrator:
    PIPELINE_MAP = {
        "legal_qa": LegalQAPipeline,
        "fir_generation": FIRGenerationPipeline,
        "case_analysis": CaseAnalysisPipeline,
        "legal_research": ResearchPipeline,
        "document_draft": DocumentDraftPipeline,
        "contract_review": ContractReviewPipeline,
        "evidence_analysis": EvidenceAnalysisPipeline,
    }

    async def process(self, query: str, user: User, context: dict) -> StructuredOutput:
        intent = await self.classify_intent(query)
        pipeline = self.PIPELINE_MAP[intent.intent]()
        
        # Retrieve legal context
        retrieved_chunks = await self.rag_pipeline.retrieve(query, top_k=10, rerank_top=5)
        
        # If PageIndex available for the source doc, fetch structural context
        page_context = await self.page_index.resolve_structure(retrieved_chunks)
        
        # Execute pipeline
        result = await pipeline.execute(
            query=query,
            user=user,
            legal_context=retrieved_chunks,
            page_context=page_context,
            session_context=context
        )
        return result
```

### 5.3 RAG Pipeline (Hybrid Retrieval)

```
User Query
    │
    ▼
┌─────────────────┐
│ BGE-M3 Embedder │─── Generate 1024-dim embedding
└────────┬────────┘
         │
    ┌────┴────┐
    ▼         ▼
┌────────┐ ┌──────────────┐
│ FAISS  │ │  PageIndex   │    ← Dual retrieval
│ Search │ │  Structural  │
│ top-20 │ │  Lookup      │
└───┬────┘ └──────┬───────┘
    │              │
    ▼              ▼
┌──────────────────────┐
│  Merge & Deduplicate │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  BGE Reranker v2     │─── Cross-encoder scoring
│  Select top-5        │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Context Builder     │─── Format with source citations
│  Token budget: 6000  │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  LLM (GPT-4o)       │─── Structured JSON output
│  + System Prompt     │
│  + Retrieved Context │
│  + User Query        │
└──────────────────────┘
```

**FAISS Index Configuration:**
- Index type: `IndexFlatIP` (inner product, since embeddings are normalized)
- Metadata stored in parallel pickle file: `{chunk_id, source_doc, section, page, act_name, chunk_text}`
- Approximate chunk count target: 50,000–200,000 chunks
- Chunk size: 512 tokens with 64-token overlap

**PageIndex Structure:**
```json
{
    "act_name": "Bharatiya Nyaya Sanhita, 2023",
    "structure": {
        "Chapter I": {
            "title": "Preliminary",
            "sections": {
                "Section 1": {"title": "Short title, commencement and application", "chunk_ids": ["c001", "c002"]},
                "Section 2": {"title": "Definitions", "chunk_ids": ["c003", "c004", "c005"]}
            }
        }
    }
}
```

### 5.4 Prompt Architecture

**System Base Prompt (all pipelines):**
```
You are NyayaSetu Legal AI — an AI legal assistant for the Indian justice system.

CORE RULES:
1. ONLY use the provided legal context to answer. Do NOT use general knowledge.
2. If the context is insufficient, say so explicitly. Do NOT fabricate.
3. Always cite specific sections, acts, or judgments from the provided context.
4. Output must be in the exact JSON schema specified.
5. Include a disclaimer that this is AI-generated guidance, not legal advice.
6. If the query is outside the legal domain, respond with an out-of-scope message.
```

**Pipeline-Specific Prompt (Legal Q&A example):**
```
TASK: Answer the user's legal question using ONLY the retrieved legal context below.

LEGAL CONTEXT:
{retrieved_context}

USER QUESTION: {query}

OUTPUT JSON SCHEMA:
{
    "answer": "clear explanation in simple language",
    "applicable_laws": [{"act": "", "section": "", "title": "", "relevance": ""}],
    "key_points": [""],
    "recommended_actions": [""],
    "sources": [{"document": "", "section": "", "page": ""}],
    "confidence": 0.0,
    "disclaimer": "This is AI-generated legal guidance and not a substitute for professional legal advice."
}
```

### 5.5 Structured Output Schemas

```python
class LegalQAOutput(BaseModel):
    answer: str
    applicable_laws: list[ApplicableLaw]
    key_points: list[str]
    recommended_actions: list[str]
    sources: list[Source]
    confidence: float = Field(ge=0.0, le=1.0)
    disclaimer: str

class FIRGenerationOutput(BaseModel):
    fir_draft: FIRDraft
    mapped_bns_sections: list[BNSSection]
    legal_reasoning: str
    jurisdiction: JurisdictionInfo
    completeness_score: float = Field(ge=0.0, le=1.0)
    completeness_gaps: list[CompletenessGap]
    case_strength: float = Field(ge=0.0, le=1.0)
    evidence_requirements: list[str]
    sources: list[Source]

class CaseAnalysisOutput(BaseModel):
    case_summary: str
    applicable_laws: list[ApplicableLaw]
    legal_reasoning: str
    punishment_context: str
    evidence_requirements: list[str]
    recommended_next_steps: list[str]
    strength_assessment: StrengthAssessment
    sources: list[Source]
    confidence: float
    disclaimer: str
```

### 5.6 Example Pipeline Flows

**Flow 1: Legal Q&A**
```
User: "What is the punishment for theft under BNS?"
  → Intent: legal_qa (keyword match: "punishment", "BNS")
  → Embed query via BGE-M3
  → FAISS retrieves top-20 chunks about theft + BNS
  → PageIndex resolves: BNS Chapter XVII, Section 303-305
  → Reranker selects top-5 most relevant
  → Context assembled with citations
  → GPT-4o generates structured LegalQAOutput
  → Response includes: answer, BNS §303 details, sources, confidence
```

**Flow 2: FIR Generation**
```
User submits complaint: "My phone was snatched near Hazratganj, Lucknow on March 15th..."
  → Intent: fir_generation
  → Extract entities: location=Hazratganj, date=2026-03-15, item=phone, crime_type=snatching
  → FAISS retrieves chunks on snatching/robbery under BNS
  → BNS Predictor: §304 (Theft), §309 (Snatching)
  → Jurisdiction Detector: Hazratganj PS, Lucknow
  → Completeness Checker: missing witness details, evidence photos
  → GPT-4o generates FIR draft with all structured fields
  → Output: FIRGenerationOutput with score=0.72, gaps=[{field: "witnesses"}]
```

**Flow 3: Case Analysis**
```
Lawyer submits case narrative for analysis
  → Intent: case_analysis
  → Embed narrative, retrieve relevant BNS/BNSS provisions
  → Case Strength Estimator: evidence_count=3, witnesses=2, documentary=yes
  → GPT-4o generates full CaseAnalysisOutput
  → Response: summary, applicable laws, strength=0.68, recommended_actions
```

---

## 6. Complaint & FIR Pipeline

### 6.1 Pipeline Overview

Three input channels converge into a unified FIR generation pipeline:

```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ Manual Input │  │  OCR Upload  │  │  Voice Input │
│  (Form/Text) │  │ (Image/PDF)  │  │  (Audio)     │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                  │
       │           ┌─────┴─────┐      ┌─────┴─────┐
       │           │ Tesseract │      │  Whisper   │
       │           │   OCR     │      │   STT      │
       │           └─────┬─────┘      └─────┬─────┘
       │                 │                  │
       ▼                 ▼                  ▼
┌──────────────────────────────────────────────────┐
│              TEXT NORMALIZATION                    │
│  • Remove noise, fix encoding                     │
│  • Standardize dates, names, locations            │
│  • Language detection + transliteration            │
└──────────────────────┬───────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────┐
│            ENTITY EXTRACTION (LLM)                │
│  • Incident date/time/location                    │
│  • Accused details (name, description)            │
│  • Victim details                                 │
│  • Witness info                                   │
│  • Evidence references                            │
│  • Crime type classification                      │
└──────────────────────┬───────────────────────────┘
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
   ┌────────────┐ ┌──────────┐ ┌──────────────┐
   │BNS Section │ │Jurisdic- │ │Completeness  │
   │ Predictor  │ │tion Det. │ │  Checker     │
   └─────┬──────┘ └────┬─────┘ └──────┬───────┘
         │             │              │
         ▼             ▼              ▼
┌──────────────────────────────────────────────────┐
│          FIR DRAFT GENERATION (LLM)               │
│  • Structured FIR format                          │
│  • Legal reasoning                                │
│  • Version 1 created                              │
└──────────────────────┬───────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────┐
│          CASE STRENGTH ESTIMATION                 │
│  • evidence_count, witness_count                  │
│  • documentary_support, recency                   │
│  • jurisdiction_match                             │
│  → Score: 0.0 - 1.0                               │
└──────────────────────────────────────────────────┘
```

### 6.2 Manual Input Pipeline

```python
class ManualComplaintPipeline:
    async def process(self, form_data: ComplaintCreateSchema) -> FIRGenerationOutput:
        # 1. Validate and clean input text
        cleaned = self.text_cleaner.normalize(form_data.description)
        
        # 2. Extract structured entities via LLM
        entities = await self.extract_entities(cleaned)
        
        # 3. Run parallel sub-pipelines
        bns_sections, jurisdiction, completeness = await asyncio.gather(
            self.bns_predictor.predict(cleaned, entities),
            self.jurisdiction_detector.detect(entities.location),
            self.completeness_checker.check(entities)
        )
        
        # 4. Retrieve legal context for FIR generation
        legal_context = await self.rag.retrieve(cleaned, top_k=10, rerank_top=5)
        
        # 5. Generate FIR draft
        fir_draft = await self.fir_generator.generate(
            entities=entities,
            bns_sections=bns_sections,
            jurisdiction=jurisdiction,
            legal_context=legal_context
        )
        
        # 6. Score case strength
        strength = self.case_strength.estimate(entities, bns_sections, completeness)
        
        return FIRGenerationOutput(
            fir_draft=fir_draft,
            mapped_bns_sections=bns_sections,
            jurisdiction=jurisdiction,
            completeness_score=completeness.score,
            completeness_gaps=completeness.gaps,
            case_strength=strength.score
        )
```

### 6.3 OCR Upload Pipeline

```python
class OCRComplaintPipeline:
    async def process(self, file: UploadFile) -> FIRGenerationOutput:
        # 1. Save file, determine type
        file_path = await self.storage.save_upload(file)
        
        # 2. OCR extraction (Celery task for large files)
        if file.size > 2_000_000:  # > 2MB → async
            task = ocr_extract_task.delay(file_path)
            extracted_text = await self.wait_for_task(task)
        else:
            extracted_text = self.ocr_engine.extract(file_path)
        
        # 3. Post-OCR cleaning
        cleaned = self.text_cleaner.normalize_ocr(extracted_text)
        # Fix common OCR errors in legal text
        cleaned = self.text_cleaner.fix_legal_ocr_artifacts(cleaned)
        
        # 4. Feed into standard entity extraction + FIR pipeline
        return await self.manual_pipeline.process(
            ComplaintCreateSchema(description=cleaned, input_type="ocr", raw_input_url=file_path)
        )
```

### 6.4 Voice Filing Pipeline

```python
class VoiceComplaintPipeline:
    async def process(self, audio_file: UploadFile) -> FIRGenerationOutput:
        # 1. Save audio file
        audio_path = await self.storage.save_upload(audio_file)
        
        # 2. Whisper transcription (always async via Celery)
        task = whisper_transcribe_task.delay(audio_path, language="hi")  # default Hindi
        transcript = await self.wait_for_task(task)
        
        # 3. Clean transcript
        cleaned = self.text_cleaner.normalize_speech(transcript.text)
        
        # 4. Feed into standard pipeline
        return await self.manual_pipeline.process(
            ComplaintCreateSchema(description=cleaned, input_type="voice", raw_input_url=audio_path)
        )
```

### 6.5 BNS Section Predictor

```python
class BNSSectionPredictor:
    """Predicts relevant Bharatiya Nyaya Sanhita sections."""
    
    # Rule-based mapping for high-confidence cases
    CRIME_TO_BNS = {
        "theft": ["303", "304"],
        "robbery": ["309", "310"],
        "murder": ["101", "103"],
        "assault": ["115", "117"],
        "fraud": ["316", "318"],
        "kidnapping": ["137", "138"],
        "sexual_assault": ["63", "64", "65"],
        "domestic_violence": ["85", "86"],
        "cybercrime": ["316", "318", "336"],
    }
    
    async def predict(self, text: str, entities: ExtractedEntities) -> list[BNSSection]:
        # 1. Rule-based prediction from crime type
        rule_sections = self.CRIME_TO_BNS.get(entities.crime_type, [])
        
        # 2. Corpus-based: retrieve BNS chunks and extract sections
        bns_chunks = await self.rag.retrieve(text, filter={"source": "BNS"}, top_k=5)
        corpus_sections = self.extract_section_numbers(bns_chunks)
        
        # 3. Merge, deduplicate, rank by relevance
        all_sections = self.merge_and_rank(rule_sections, corpus_sections)
        
        # 4. LLM validation: confirm sections match the incident
        validated = await self.llm_validate(text, all_sections)
        
        return validated
```

### 6.6 FIR Completeness Scoring

Required fields and weights:

| Field | Weight | Check |
|-------|--------|-------|
| incident_date | 0.15 | Non-null, valid date |
| incident_time | 0.05 | Non-null |
| incident_location | 0.15 | Non-empty, geocodeable |
| incident_description | 0.20 | Min 50 chars |
| accused_details | 0.15 | At least name or description |
| victim_details | 0.10 | Name present |
| witness_details | 0.10 | At least 1 witness |
| evidence_refs | 0.10 | At least 1 evidence item |

Score = Σ(weight × field_present). Gaps returned as actionable suggestions.

---

## 7. Workflow & State Management

### 7.1 FIR Lifecycle State Machine

```
                    ┌──────────────────────────────┐
                    │                              │
                    ▼                              │
┌────────┐    ┌──────────┐    ┌───────────┐    ┌────────────────┐    ┌────────┐
│ DRAFT  │───►│  REVIEW  │───►│ SUBMITTED │───►│ POLICE_REVIEW  │───►│ CLOSED │
└────────┘    └──────────┘    └───────────┘    └────────────────┘    └────────┘
     │              │               │                  │                  │
     │              │               │                  │                  │
     ▼              ▼               ▼                  ▼                  │
  [citizen       [citizen        [system           [police             [final]
   creates]      reviews/        auto-submit       officer
                 edits]          or citizen         reviews,
                                 confirms]          requests
                                                    changes]
```

**Transition Rules:**
```python
FIR_TRANSITIONS = {
    "draft": {
        "allowed_next": ["review"],
        "allowed_roles": ["citizen"],
        "conditions": ["has_description"]
    },
    "review": {
        "allowed_next": ["draft", "submitted"],
        "allowed_roles": ["citizen"],
        "conditions": ["completeness_score >= 0.5"]
    },
    "submitted": {
        "allowed_next": ["police_review"],
        "allowed_roles": ["system"],
        "conditions": ["auto_assign_officer"]
    },
    "police_review": {
        "allowed_next": ["review", "closed"],
        "allowed_roles": ["police"],
        "conditions": ["officer_assigned"]
    },
    "closed": {
        "allowed_next": [],
        "allowed_roles": ["police", "admin"],
        "conditions": ["has_resolution_note"]
    }
}
```

### 7.2 Case Lifecycle State Machine

```
┌─────────┐    ┌──────────┐    ┌──────────┐    ┌─────────────┐    ┌──────────┐    ┌────────┐
│ CREATED │───►│ ANALYZED │───►│ ASSIGNED │───►│ IN_PROGRESS │───►│ RESOLVED │───►│ CLOSED │
└─────────┘    └──────────┘    └──────────┘    └─────────────┘    └──────────┘    └────────┘
```

**Transition Rules:**
- `CREATED → ANALYZED`: Triggered by AI case analysis completion.
- `ANALYZED → ASSIGNED`: Lawyer accepts or is assigned to the case.
- `ASSIGNED → IN_PROGRESS`: Lawyer begins active work.
- `IN_PROGRESS → RESOLVED`: Case marked resolved by lawyer or complainant.
- `RESOLVED → CLOSED`: Admin closes after review.

### 7.3 Complaint Status Flow

```
SUBMITTED → PROCESSING → CONVERTED (to FIR) | REJECTED
```

### 7.4 Role Approval Workflow

```
User registers (base_role = citizen)
  │
  ├─ User requests lawyer/police role
  │    │
  │    ▼
  │  requested_role = "lawyer" | "police"
  │    │
  │    ▼
  │  Upload verification documents
  │    │
  │    ▼
  │  Admin reviews → APPROVE / REJECT
  │    │
  │    ├─ APPROVE: approved_role = requested_role
  │    │           role_approved_at = NOW()
  │    │           role_approved_by = admin.id
  │    │
  │    └─ REJECT:  approved_role = NULL
  │               notification sent with reason
```

---

## 8. Real-Time System Design

### 8.1 WebSocket Architecture

```
┌─────────────┐     ┌───────────────────┐     ┌─────────────┐
│   Client     │◄───►│  FastAPI WS       │◄───►│   Redis     │
│  (Browser/   │     │  Endpoint         │     │  Pub/Sub    │
│   Mobile)    │     │                   │     │             │
└─────────────┘     └───────────────────┘     └─────────────┘
                              │
                    ┌─────────┴─────────┐
                    │  Connection Mgr   │
                    │  • per-user rooms  │
                    │  • per-convo rooms │
                    │  • heartbeat       │
                    └───────────────────┘
```

**Connection Manager Implementation:**
```python
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = {}  # user_id → [ws]
        self.redis = aioredis.from_url(settings.REDIS_URL)
        self.pubsub = self.redis.pubsub()
    
    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        await self.pubsub.subscribe(f"user:{user_id}")
    
    async def disconnect(self, websocket: WebSocket, user_id: str):
        self.active_connections[user_id].remove(websocket)
        if not self.active_connections[user_id]:
            del self.active_connections[user_id]
            await self.pubsub.unsubscribe(f"user:{user_id}")
    
    async def send_to_user(self, user_id: str, event: dict):
        # Publish to Redis (handles multi-instance)
        await self.redis.publish(f"user:{user_id}", json.dumps(event))
    
    async def broadcast_to_conversation(self, conversation_id: str, event: dict):
        participants = await get_conversation_participants(conversation_id)
        for p in participants:
            await self.send_to_user(p.user_id, event)
```

### 8.2 Event Types

```python
class WSEventType(str, Enum):
    # FIR Events
    FIR_CREATED = "fir.created"
    FIR_STATUS_CHANGED = "fir.status_changed"
    FIR_ASSIGNED = "fir.assigned"
    FIR_COMMENT = "fir.comment"
    
    # Messaging Events
    MESSAGE_NEW = "message.new"
    MESSAGE_READ = "message.read"
    MESSAGE_TYPING = "message.typing"
    
    # Case Events
    CASE_UPDATED = "case.updated"
    CASE_ASSIGNED = "case.assigned"
    CASE_ANALYZED = "case.analyzed"
    
    # System Events
    NOTIFICATION = "notification"
    ROLE_APPROVED = "role.approved"
    ROLE_REJECTED = "role.rejected"

# Event payload structure
class WSEvent(BaseModel):
    type: WSEventType
    data: dict
    timestamp: datetime
    target_user_id: str | None = None
```

### 8.3 Notification System

```python
class NotificationService:
    async def notify(self, user_id: str, notif_type: str, title: str, body: str, data: dict = None):
        # 1. Persist to DB
        notification = Notification(
            user_id=user_id, type=notif_type,
            title=title, body=body, data=data
        )
        await self.db.add(notification)
        
        # 2. Push via WebSocket (if online)
        await self.ws_manager.send_to_user(user_id, {
            "type": "notification",
            "data": {"id": str(notification.id), "title": title, "body": body, "notif_type": notif_type}
        })
        
        # 3. Queue push notification for mobile (if offline)
        if user_id not in self.ws_manager.active_connections:
            await push_notification_task.delay(user_id, title, body, data)
```

---

## 9. Lawyer Marketplace

### 9.1 Search System

```python
# GET /api/v1/lawyers/search
class LawyerSearchParams(BaseModel):
    query: str | None = None                    # free-text search
    specialization: str | None = None           # e.g., "criminal", "family"
    city: str | None = None
    state: str | None = None
    min_experience: int | None = None
    max_fee: float | None = None
    min_rating: float | None = None
    language: str | None = None
    is_available: bool = True
    sort_by: str = "relevance"                  # relevance | rating | experience | fee_low | fee_high
    page: int = 1
    page_size: int = 20
```

**Search Query Builder:**
```python
async def search_lawyers(params: LawyerSearchParams) -> PaginatedResponse:
    query = select(LawyerProfile).join(User)
    
    if params.query:
        query = query.where(
            or_(
                User.full_name.ilike(f"%{params.query}%"),
                LawyerProfile.bio.ilike(f"%{params.query}%"),
                LawyerProfile.specializations.any(params.query.lower())
            )
        )
    if params.specialization:
        query = query.where(LawyerProfile.specializations.any(params.specialization))
    if params.city:
        query = query.where(LawyerProfile.location_city == params.city)
    if params.min_experience:
        query = query.where(LawyerProfile.experience_years >= params.min_experience)
    if params.max_fee:
        query = query.where(LawyerProfile.consultation_fee <= params.max_fee)
    if params.min_rating:
        query = query.where(LawyerProfile.rating_avg >= params.min_rating)
    
    # Only show verified lawyers
    query = query.where(LawyerProfile.verification_status == "approved")
    query = query.where(User.approved_role == "lawyer")
    
    # Sorting
    sort_map = {
        "rating": LawyerProfile.rating_avg.desc(),
        "experience": LawyerProfile.experience_years.desc(),
        "fee_low": LawyerProfile.consultation_fee.asc(),
        "fee_high": LawyerProfile.consultation_fee.desc(),
    }
    query = query.order_by(sort_map.get(params.sort_by, LawyerProfile.rating_avg.desc()))
    
    return await paginate(query, params.page, params.page_size)
```

### 9.2 Lawyer Profile Structure

```python
class LawyerProfileResponse(BaseModel):
    id: str
    user: UserBrief                             # name, avatar
    bar_council_id: str
    specializations: list[str]
    experience_years: int
    bio: str
    education: str
    courts_practiced: list[str]
    languages: list[str]
    consultation_fee: float
    is_available: bool
    rating_avg: float
    rating_count: int
    location: LocationInfo
    recent_reviews: list[ReviewBrief]           # last 3 reviews
    case_count: int                             # total cases handled
```

### 9.3 Recommendation Logic

```python
class LawyerRecommender:
    """Recommends lawyers based on case context."""
    
    async def recommend(self, case: Case, user_location: str, top_k: int = 5) -> list[LawyerProfileResponse]:
        # 1. Extract required specializations from case analysis
        needed_specs = self.extract_specializations(case.ai_analysis)
        
        # 2. Query matching lawyers
        candidates = await self.search_lawyers(LawyerSearchParams(
            specialization=needed_specs[0] if needed_specs else None,
            city=user_location,
            is_available=True,
            sort_by="rating"
        ))
        
        # 3. Score candidates
        scored = []
        for lawyer in candidates.items:
            score = self.compute_match_score(lawyer, needed_specs, user_location)
            scored.append((lawyer, score))
        
        # 4. Return top-k
        scored.sort(key=lambda x: x[1], reverse=True)
        return [s[0] for s in scored[:top_k]]
    
    def compute_match_score(self, lawyer, needed_specs, user_location) -> float:
        spec_overlap = len(set(lawyer.specializations) & set(needed_specs)) / max(len(needed_specs), 1)
        location_match = 1.0 if lawyer.location.city == user_location else 0.5
        rating_norm = lawyer.rating_avg / 5.0
        exp_norm = min(lawyer.experience_years / 20.0, 1.0)
        return (spec_overlap * 0.4) + (rating_norm * 0.3) + (location_match * 0.2) + (exp_norm * 0.1)
```

---

## 10. Messaging System

### 10.1 Architecture

```
┌──────────┐    WebSocket     ┌──────────────┐    Redis Pub/Sub    ┌──────────┐
│ Client A │◄────────────────►│  WS Handler  │◄──────────────────►│  Redis   │
└──────────┘                  └──────┬───────┘                    └──────────┘
                                     │                                  ▲
                                     │ persist                          │
                                     ▼                                  │
                              ┌──────────────┐                    ┌─────┴──────┐
                              │ PostgreSQL   │                    │ WS Handler │
                              │ (messages)   │                    │ (Instance2)│
                              └──────────────┘                    └────────────┘
                                                                        ▲
                                                                        │
                                                                  ┌─────┴──────┐
                                                                  │ Client B   │
                                                                  └────────────┘
```

### 10.2 Message Flow

```python
# WebSocket endpoint: /ws/chat/{conversation_id}
async def chat_websocket(websocket: WebSocket, conversation_id: str, token: str):
    user = await authenticate_ws(token)
    await verify_participant(user.id, conversation_id)
    await manager.connect(websocket, user.id)
    
    try:
        while True:
            data = await websocket.receive_json()
            
            if data["type"] == "message":
                # 1. Persist message
                message = await message_service.create(
                    conversation_id=conversation_id,
                    sender_id=user.id,
                    content=data["content"],
                    message_type=data.get("message_type", "text")
                )
                
                # 2. Broadcast to all participants via Redis
                await manager.broadcast_to_conversation(conversation_id, {
                    "type": "message.new",
                    "data": message.to_dict()
                })
            
            elif data["type"] == "typing":
                await manager.broadcast_to_conversation(conversation_id, {
                    "type": "message.typing",
                    "data": {"user_id": str(user.id), "is_typing": data["is_typing"]}
                })
            
            elif data["type"] == "read":
                await message_service.mark_read(conversation_id, user.id)
                await manager.broadcast_to_conversation(conversation_id, {
                    "type": "message.read",
                    "data": {"user_id": str(user.id), "read_at": datetime.utcnow().isoformat()}
                })
    except WebSocketDisconnect:
        await manager.disconnect(websocket, user.id)
```

### 10.3 Message Caching Strategy

```python
# Redis caching for recent messages
CACHE_KEY_PATTERN = "conv:{conversation_id}:messages"
CACHE_TTL = 3600  # 1 hour
MAX_CACHED_MESSAGES = 50

class MessageCache:
    async def get_recent(self, conversation_id: str) -> list[dict] | None:
        cached = await self.redis.lrange(f"conv:{conversation_id}:messages", 0, MAX_CACHED_MESSAGES - 1)
        return [json.loads(m) for m in cached] if cached else None
    
    async def add_message(self, conversation_id: str, message: dict):
        key = f"conv:{conversation_id}:messages"
        await self.redis.lpush(key, json.dumps(message))
        await self.redis.ltrim(key, 0, MAX_CACHED_MESSAGES - 1)
        await self.redis.expire(key, CACHE_TTL)
    
    async def invalidate(self, conversation_id: str):
        await self.redis.delete(f"conv:{conversation_id}:messages")
```

### 10.4 Read/Delivery Status

- **Sent**: Message persisted in DB. Server sends ACK with `message_id`.
- **Delivered**: Redis confirms target user has active WebSocket connection and event was published.
- **Read**: Recipient sends `read` event → `last_read_at` updated in `conversation_participants`.
- Unread count = `COUNT(messages WHERE created_at > participant.last_read_at)`.

---

## 11. API Design

### 11.1 Authentication Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/auth/register` | Register new user (citizen) | Public |
| POST | `/api/v1/auth/login` | Login, returns JWT access + refresh tokens | Public |
| POST | `/api/v1/auth/refresh` | Refresh access token | Refresh token |
| POST | `/api/v1/auth/logout` | Invalidate refresh token | JWT |
| POST | `/api/v1/auth/forgot-password` | Send password reset email | Public |
| POST | `/api/v1/auth/reset-password` | Reset password with token | Public |
| GET | `/api/v1/auth/me` | Get current user profile | JWT |

### 11.2 Users Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/users/profile` | Get own profile | JWT |
| PUT | `/api/v1/users/profile` | Update profile | JWT |
| POST | `/api/v1/users/request-role` | Request lawyer/police role upgrade | JWT |
| POST | `/api/v1/users/upload-verification` | Upload verification docs | JWT |
| GET | `/api/v1/users/{user_id}/public` | Get public profile | JWT |

### 11.3 Complaints Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/complaints/create` | Create manual complaint | JWT |
| POST | `/api/v1/complaints/upload-ocr` | Create complaint via image/PDF upload | JWT |
| POST | `/api/v1/complaints/upload-voice` | Create complaint via voice | JWT |
| GET | `/api/v1/complaints/` | List user's complaints | JWT |
| GET | `/api/v1/complaints/{id}` | Get complaint detail | JWT |
| PUT | `/api/v1/complaints/{id}` | Update complaint | JWT (owner) |
| DELETE | `/api/v1/complaints/{id}` | Delete draft complaint | JWT (owner) |

### 11.4 FIR Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/fir/generate` | Generate FIR from complaint | JWT |
| GET | `/api/v1/fir/` | List FIRs (filtered by role) | JWT |
| GET | `/api/v1/fir/{id}` | Get FIR detail | JWT |
| PUT | `/api/v1/fir/{id}` | Update FIR (creates new version) | JWT (owner/police) |
| POST | `/api/v1/fir/{id}/submit` | Submit FIR for police review | JWT (owner) |
| POST | `/api/v1/fir/{id}/review` | Police review action (approve/request-changes) | JWT (police) |
| POST | `/api/v1/fir/{id}/close` | Close FIR | JWT (police) |
| GET | `/api/v1/fir/{id}/versions` | Get FIR version history | JWT |
| GET | `/api/v1/fir/{id}/versions/{version}` | Get specific version | JWT |

### 11.5 AI Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/ai/query` | General AI legal query (routed by orchestrator) | JWT |
| POST | `/api/v1/ai/research` | Legal research query | JWT |
| POST | `/api/v1/ai/analyze-case` | Case analysis | JWT |
| POST | `/api/v1/ai/draft-document` | Generate legal document draft | JWT |
| POST | `/api/v1/ai/review-contract` | Analyze contract | JWT |
| POST | `/api/v1/ai/analyze-evidence` | Analyze uploaded evidence | JWT |
| POST | `/api/v1/ai/predict-bns` | Predict BNS sections from description | JWT |
| GET | `/api/v1/ai/corpus/stats` | Get corpus statistics (DuckDB) | JWT (admin) |

### 11.6 Cases Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/cases/create` | Create case from FIR | JWT |
| GET | `/api/v1/cases/` | List cases | JWT |
| GET | `/api/v1/cases/{id}` | Get case detail | JWT |
| POST | `/api/v1/cases/{id}/analyze` | Trigger AI case analysis | JWT |
| POST | `/api/v1/cases/{id}/assign-lawyer` | Assign lawyer to case | JWT (admin/citizen) |
| PUT | `/api/v1/cases/{id}/status` | Update case status | JWT (lawyer/admin) |

### 11.7 Lawyers Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/lawyers/search` | Search lawyers (filters, sorting) | JWT |
| GET | `/api/v1/lawyers/{id}` | Get lawyer profile | JWT |
| GET | `/api/v1/lawyers/{id}/reviews` | Get lawyer reviews | JWT |
| POST | `/api/v1/lawyers/{id}/review` | Submit review for lawyer | JWT |
| GET | `/api/v1/lawyers/recommend` | Get AI-recommended lawyers for a case | JWT |

### 11.8 Messaging Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/messages/conversations` | Create conversation | JWT |
| GET | `/api/v1/messages/conversations` | List user's conversations | JWT |
| GET | `/api/v1/messages/conversations/{id}` | Get conversation messages (paginated) | JWT |
| POST | `/api/v1/messages/conversations/{id}/send` | Send message (REST fallback) | JWT |
| WS | `/ws/chat/{conversation_id}` | Real-time WebSocket chat | JWT |
| WS | `/ws/notifications` | Real-time notification stream | JWT |

### 11.9 Documents Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/documents/draft` | Generate document (AI) | JWT |
| GET | `/api/v1/documents/` | List user's documents | JWT |
| GET | `/api/v1/documents/{id}` | Get document | JWT |
| PUT | `/api/v1/documents/{id}` | Edit document | JWT (owner) |
| POST | `/api/v1/documents/{id}/finalize` | Mark document as final | JWT (owner) |
| GET | `/api/v1/documents/{id}/download` | Download as PDF | JWT |

### 11.10 Evidence Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/evidence/upload` | Upload evidence file | JWT |
| GET | `/api/v1/evidence/{id}` | Get evidence detail + AI analysis | JWT |
| POST | `/api/v1/evidence/{id}/analyze` | Trigger AI analysis | JWT |
| DELETE | `/api/v1/evidence/{id}` | Delete evidence | JWT (owner) |

### 11.11 Admin Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/admin/pending-approvals` | List pending role requests | JWT (admin) |
| POST | `/api/v1/admin/approve-role/{user_id}` | Approve role request | JWT (admin) |
| POST | `/api/v1/admin/reject-role/{user_id}` | Reject role request (with reason) | JWT (admin) |
| GET | `/api/v1/admin/users` | List all users (paginated) | JWT (admin) |
| GET | `/api/v1/admin/analytics/dashboard` | Platform analytics | JWT (admin) |
| POST | `/api/v1/admin/corpus/refresh` | Trigger corpus reindexing | JWT (admin) |
| GET | `/api/v1/admin/corpus/status` | Corpus ingestion status | JWT (admin) |
| GET | `/api/v1/admin/audit-log` | View audit log | JWT (admin) |

### 11.12 Tracking & Social Module

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/tracking/fir/{id}/timeline` | FIR status timeline | JWT |
| GET | `/api/v1/tracking/case/{id}/timeline` | Case status timeline | JWT |
| POST | `/api/v1/social/posts` | Create social post | JWT (lawyer) |
| GET | `/api/v1/social/feed` | Get social feed (paginated) | JWT |
| POST | `/api/v1/social/posts/{id}/like` | Like a post | JWT |
| POST | `/api/v1/social/posts/{id}/comment` | Comment on post | JWT |

### 11.13 Police Dashboard Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/police/dashboard` | Police officer dashboard stats | JWT (police) |
| GET | `/api/v1/police/assigned-firs` | FIRs assigned to officer | JWT (police) |
| GET | `/api/v1/police/station-firs` | All FIRs for officer's station | JWT (police) |
| GET | `/api/v1/police/crime-patterns` | Crime pattern analytics | JWT (police) |
| POST | `/api/v1/police/fir/{id}/action` | Take action on FIR | JWT (police) |

---

## 12. Frontend Architecture

### 12.1 Project Structure

```
nyaysetu-web/
├── public/
│   └── assets/
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── router.tsx                    # React Router v6 routes
│   │
│   ├── api/                          # API client layer
│   │   ├── client.ts                 # Axios instance with JWT interceptor
│   │   ├── auth.ts
│   │   ├── complaints.ts
│   │   ├── fir.ts
│   │   ├── ai.ts
│   │   ├── lawyers.ts
│   │   ├── messages.ts
│   │   ├── documents.ts
│   │   ├── evidence.ts
│   │   ├── admin.ts
│   │   └── ws.ts                     # WebSocket client
│   │
│   ├── store/                        # Zustand state stores
│   │   ├── authStore.ts
│   │   ├── chatStore.ts
│   │   ├── notificationStore.ts
│   │   └── uiStore.ts
│   │
│   ├── hooks/                        # Custom React hooks
│   │   ├── useAuth.ts
│   │   ├── useWebSocket.ts
│   │   ├── useAI.ts
│   │   └── usePagination.ts
│   │
│   ├── components/                   # Reusable UI components
│   │   ├── common/
│   │   │   ├── Navbar.tsx
│   │   │   ├── Sidebar.tsx
│   │   │   ├── Modal.tsx
│   │   │   ├── LoadingSpinner.tsx
│   │   │   ├── Toast.tsx
│   │   │   └── RoleGuard.tsx         # Role-based rendering wrapper
│   │   ├── ai/
│   │   │   ├── ChatInterface.tsx
│   │   │   ├── AIResponseCard.tsx
│   │   │   └── SourceCitation.tsx
│   │   ├── fir/
│   │   │   ├── FIRForm.tsx
│   │   │   ├── FIRPreview.tsx
│   │   │   ├── FIRTimeline.tsx
│   │   │   └── CompletenessBar.tsx
│   │   ├── lawyers/
│   │   │   ├── LawyerCard.tsx
│   │   │   ├── LawyerSearchFilters.tsx
│   │   │   └── ReviewForm.tsx
│   │   ├── messaging/
│   │   │   ├── ConversationList.tsx
│   │   │   ├── ChatWindow.tsx
│   │   │   └── MessageBubble.tsx
│   │   └── documents/
│   │       ├── DocumentEditor.tsx
│   │       └── DocumentPreview.tsx
│   │
│   ├── pages/                        # Route-level page components
│   │   ├── auth/
│   │   │   ├── LoginPage.tsx
│   │   │   └── RegisterPage.tsx
│   │   ├── dashboard/
│   │   │   ├── CitizenDashboard.tsx
│   │   │   ├── LawyerDashboard.tsx
│   │   │   ├── PoliceDashboard.tsx
│   │   │   └── AdminDashboard.tsx
│   │   ├── ai/
│   │   │   ├── AIAssistantPage.tsx
│   │   │   └── LegalResearchPage.tsx
│   │   ├── complaints/
│   │   │   ├── NewComplaintPage.tsx
│   │   │   └── ComplaintDetailPage.tsx
│   │   ├── fir/
│   │   │   ├── FIRStudioPage.tsx
│   │   │   ├── FIRDetailPage.tsx
│   │   │   └── FIRVersionsPage.tsx
│   │   ├── cases/
│   │   │   ├── CaseListPage.tsx
│   │   │   └── CaseDetailPage.tsx
│   │   ├── lawyers/
│   │   │   ├── LawyerSearchPage.tsx
│   │   │   └── LawyerProfilePage.tsx
│   │   ├── messaging/
│   │   │   └── MessagingPage.tsx
│   │   ├── documents/
│   │   │   ├── DocumentListPage.tsx
│   │   │   └── DocumentEditorPage.tsx
│   │   ├── social/
│   │   │   └── SocialFeedPage.tsx
│   │   └── admin/
│   │       ├── UserManagementPage.tsx
│   │       ├── ApprovalQueuePage.tsx
│   │       └── AnalyticsDashboardPage.tsx
│   │
│   ├── types/                        # TypeScript type definitions
│   │   ├── user.ts
│   │   ├── complaint.ts
│   │   ├── fir.ts
│   │   ├── case.ts
│   │   ├── ai.ts
│   │   └── message.ts
│   │
│   └── utils/
│       ├── formatters.ts
│       ├── validators.ts
│       └── constants.ts
│
├── index.html
├── vite.config.ts
├── tsconfig.json
└── package.json
```

### 12.2 State Management (Zustand)

```typescript
// authStore.ts
interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  effectiveRole: 'citizen' | 'lawyer' | 'police' | 'admin';

  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshToken: () => Promise<void>;
}

// Effective role resolution
const getEffectiveRole = (user: User): string => {
  if (user.is_admin) return 'admin';
  if (user.approved_role) return user.approved_role;
  return user.base_role;  // 'citizen'
};
```

### 12.3 Role-Based UI Rendering

```typescript
// RoleGuard component
interface RoleGuardProps {
  allowedRoles: string[];
  children: React.ReactNode;
  fallback?: React.ReactNode;
}

const RoleGuard: React.FC<RoleGuardProps> = ({ allowedRoles, children, fallback }) => {
  const { effectiveRole } = useAuthStore();
  if (!allowedRoles.includes(effectiveRole)) {
    return fallback || null;
  }
  return <>{children}</>;
};

// Usage in pages:
<RoleGuard allowedRoles={['police', 'admin']}>
  <PoliceDashboard />
</RoleGuard>
```

### 12.4 Module Navigation (by Role)

| Module | Citizen | Lawyer | Police | Admin |
|--------|---------|--------|--------|-------|
| AI Assistant | ✅ | ✅ | ✅ | ✅ |
| Complaints | ✅ Create/View | ✅ View assigned | ✅ View assigned | ✅ View all |
| FIR Studio | ✅ File | ✅ Review/Analyze | ✅ Review/Action | ✅ View all |
| Cases | ✅ View own | ✅ Manage | ❌ | ✅ View all |
| Lawyer Search | ✅ | ❌ | ❌ | ✅ |
| Messaging | ✅ | ✅ | ✅ | ✅ |
| Documents | ✅ | ✅ | ✅ | ✅ |
| Social Feed | ✅ Read | ✅ Read/Write | ✅ Read | ✅ Moderate |
| Police Dashboard | ❌ | ❌ | ✅ | ✅ |
| Admin Panel | ❌ | ❌ | ❌ | ✅ |

### 12.5 Dashboard Routing

```typescript
// router.tsx
const DashboardRouter: React.FC = () => {
  const { effectiveRole } = useAuthStore();

  const dashboardMap: Record<string, React.FC> = {
    citizen: CitizenDashboard,
    lawyer: LawyerDashboard,
    police: PoliceDashboard,
    admin: AdminDashboard,
  };

  const DashboardComponent = dashboardMap[effectiveRole] || CitizenDashboard;
  return <DashboardComponent />;
};
```

---

## 13. Mobile App Strategy (Android - Kotlin)

### 13.1 Architecture

- **Pattern**: MVVM + Repository + Use Cases
- **UI Framework**: Jetpack Compose
- **DI**: Hilt
- **Networking**: Retrofit + OkHttp + Kotlin Serialization
- **WebSocket**: OkHttp WebSocket client
- **Local Storage**: Room (SQLite) for offline caching
- **Image Loading**: Coil

### 13.2 Feature Parity Matrix

| Feature | Web | Android | Notes |
|---------|-----|---------|-------|
| Auth (register/login) | ✅ | ✅ | Same JWT flow |
| AI Legal Assistant | ✅ | ✅ | Streaming responses |
| File Complaint (text) | ✅ | ✅ | |
| File Complaint (OCR) | ✅ | ✅ | Camera capture + upload |
| File Complaint (voice) | ✅ | ✅ | Native audio recorder |
| FIR Tracking | ✅ | ✅ | Push notifications |
| Lawyer Search | ✅ | ✅ | |
| Messaging | ✅ | ✅ | WebSocket with background service |
| Documents | ✅ | ✅ Read-only | PDF viewing |
| Social Feed | ✅ | ✅ | |
| Police Dashboard | ✅ | ❌ Phase 3 | Web-first for complex UI |
| Admin Panel | ✅ | ❌ | Web-only |

### 13.3 API Integration

```kotlin
// Retrofit interface
interface NyayaSetuApi {
    @POST("auth/login")
    suspend fun login(@Body request: LoginRequest): AuthResponse

    @POST("ai/query")
    suspend fun aiQuery(@Body request: AIQueryRequest): AIQueryResponse

    @POST("complaints/create")
    suspend fun createComplaint(@Body request: ComplaintRequest): ComplaintResponse

    @Multipart
    @POST("complaints/upload-ocr")
    suspend fun uploadOCR(@Part file: MultipartBody.Part): ComplaintResponse

    @Multipart
    @POST("complaints/upload-voice")
    suspend fun uploadVoice(@Part audio: MultipartBody.Part): ComplaintResponse

    @GET("fir/")
    suspend fun listFIRs(@Query("page") page: Int): PaginatedResponse<FIRResponse>

    @GET("lawyers/search")
    suspend fun searchLawyers(@QueryMap filters: Map<String, String>): PaginatedResponse<LawyerResponse>
}
```

### 13.4 Real-Time Sync

```kotlin
// WebSocket service for background notifications
class NyayaSetuWebSocketService : Service() {
    private var webSocket: WebSocket? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        connectWebSocket()
        return START_STICKY
    }

    private fun connectWebSocket() {
        val token = authRepository.getToken()
        val request = Request.Builder()
            .url("${BASE_WS_URL}/ws/notifications?token=$token")
            .build()

        webSocket = okHttpClient.newWebSocket(request, object : WebSocketListener() {
            override fun onMessage(webSocket: WebSocket, text: String) {
                val event = json.decodeFromString<WSEvent>(text)
                handleEvent(event)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                // Exponential backoff reconnect
                reconnectWithBackoff()
            }
        })
    }

    private fun handleEvent(event: WSEvent) {
        when (event.type) {
            "fir.status_changed" -> showNotification("FIR Update", event.data["message"])
            "message.new" -> showNotification("New Message", event.data["preview"])
            "case.updated" -> showNotification("Case Update", event.data["message"])
            "notification" -> showNotification(event.data["title"], event.data["body"])
        }
    }
}
```

---

## 14. Security & Access Control

### 14.1 JWT Authentication

```python
# Token configuration
JWT_CONFIG = {
    "SECRET_KEY": os.getenv("JWT_SECRET"),
    "ALGORITHM": "HS256",
    "ACCESS_TOKEN_EXPIRE_MINUTES": 30,
    "REFRESH_TOKEN_EXPIRE_DAYS": 7,
}

# Token payload structure
{
    "sub": "user_uuid",
    "base_role": "citizen",
    "approved_role": "lawyer",  # or null
    "exp": 1717200000,
    "iat": 1717198200,
    "type": "access"  # or "refresh"
}
```

### 14.2 Role-Based Middleware

```python
class RoleChecker:
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    async def __call__(self, current_user: User = Depends(get_current_user)):
        effective_role = current_user.approved_role or current_user.base_role
        if effective_role not in self.allowed_roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user

# Usage in routes
@router.get("/police/dashboard")
async def police_dashboard(user: User = Depends(RoleChecker(["police", "admin"]))):
    return await police_service.get_dashboard(user)

# Shortcut decorators
require_citizen = Depends(RoleChecker(["citizen", "lawyer", "police", "admin"]))
require_lawyer = Depends(RoleChecker(["lawyer", "admin"]))
require_police = Depends(RoleChecker(["police", "admin"]))
require_admin = Depends(RoleChecker(["admin"]))
```

### 14.3 Data Protection

| Measure | Implementation |
|---------|---------------|
| Password hashing | bcrypt with 12 rounds |
| JWT secret rotation | Environment variable, rotatable |
| Rate limiting | Redis-based, 100 req/min per user, 10 req/min for AI endpoints |
| Input sanitization | Pydantic validators on all input schemas |
| SQL injection | SQLAlchemy ORM (parameterized queries) |
| XSS prevention | React's default escaping + Content-Security-Policy header |
| CORS | Strict origin whitelist |
| File upload validation | MIME type checking, max size 10MB, virus scan via ClamAV (optional) |
| Audit logging | All state-changing operations logged to `audit_log` table |
| Data encryption at rest | PostgreSQL with TDE (production), uploaded files encrypted |
| HTTPS | Nginx TLS termination with Let's Encrypt |

### 14.4 API Security Headers

```python
# Middleware
@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    return response
```

---

## 15. Deployment Strategy

### 15.1 Docker Compose (Development + Production)

```yaml
# docker-compose.yml
version: "3.9"
services:
  backend:
    build:
      context: ./nyaysetu-backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+asyncpg://nyaysetu:password@postgres:5432/nyaysetu
      - REDIS_URL=redis://redis:6379/0
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - JWT_SECRET=${JWT_SECRET}
      - FAISS_INDEX_PATH=/app/corpus/data/indices/legal.index
      - CELERY_BROKER_URL=redis://redis:6379/1
    volumes:
      - corpus_data:/app/corpus/data
      - uploads:/app/uploads
    depends_on:
      - postgres
      - redis
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

  celery_worker:
    build:
      context: ./nyaysetu-backend
      dockerfile: Dockerfile
    environment:
      - DATABASE_URL=postgresql+asyncpg://nyaysetu:password@postgres:5432/nyaysetu
      - REDIS_URL=redis://redis:6379/0
      - CELERY_BROKER_URL=redis://redis:6379/1
    volumes:
      - corpus_data:/app/corpus/data
      - uploads:/app/uploads
    depends_on:
      - postgres
      - redis
    command: celery -A app.tasks worker --loglevel=info --concurrency=2

  frontend:
    build:
      context: ./nyaysetu-web
      dockerfile: Dockerfile
    ports:
      - "3000:80"
    depends_on:
      - backend

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: nyaysetu
      POSTGRES_USER: nyaysetu
      POSTGRES_PASSWORD: password
    volumes:
      - pg_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./nginx/certs:/etc/nginx/certs
    depends_on:
      - backend
      - frontend

volumes:
  pg_data:
  redis_data:
  corpus_data:
  uploads:
```

### 15.2 Backend Dockerfile

```dockerfile
FROM python:3.12-slim

# Install system deps for Tesseract, audio processing
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-hin \
    libsndfile1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Download embedding model on build
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 15.3 Environment Configuration

```bash
# .env.example
# Database
DATABASE_URL=postgresql+asyncpg://nyaysetu:password@localhost:5432/nyaysetu

# Redis
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1

# JWT
JWT_SECRET=your-256-bit-secret-key-here
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# AI
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o
EMBEDDING_MODEL=BAAI/bge-m3
RERANKER_MODEL=BAAI/bge-reranker-v2-m3

# Corpus
FAISS_INDEX_PATH=./corpus/data/indices/legal.index
PAGEINDEX_PATH=./corpus/pageindex/data
CORPUS_CHUNKS_PATH=./corpus/data/chunks

# File Upload
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE=10485760  # 10MB

# Whisper
WHISPER_MODEL=large-v3

# Application
APP_ENV=development  # development | staging | production
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```

### 15.4 Scaling Approach

```
                        Load Balancer (Nginx)
                               │
                 ┌─────────────┼─────────────┐
                 ▼             ▼             ▼
           ┌──────────┐ ┌──────────┐ ┌──────────┐
           │ FastAPI  │ │ FastAPI  │ │ FastAPI  │
           │ Worker 1 │ │ Worker 2 │ │ Worker 3 │
           └────┬─────┘ └────┬─────┘ └────┬─────┘
                │             │             │
                └─────────────┼─────────────┘
                              │
                 ┌────────────┼────────────┐
                 ▼            ▼            ▼
           ┌──────────┐ ┌──────────┐ ┌──────────┐
           │PostgreSQL│ │  Redis   │ │  Celery  │
           │ (Primary)│ │ (Shared) │ │ Workers  │
           └──────────┘ └──────────┘ └──────────┘
```

**Scaling decisions:**
- **Horizontal**: FastAPI workers behind Nginx (stateless, JWT auth).
- **WebSocket stickiness**: Redis Pub/Sub handles cross-instance messaging, no sticky sessions needed.
- **Celery workers**: Scale independently for OCR/Whisper/embedding tasks.
- **Database**: Read replicas for search-heavy queries (lawyer search, case listing).
- **FAISS**: Loaded into shared memory per worker, or served via a dedicated retrieval microservice.

---

## 16. MVP vs Phase-wise Build Plan

### Phase 1 — Core Foundation (Weeks 1–4)

| Module | Deliverables | Priority |
|--------|-------------|----------|
| **Auth** | Register, Login, JWT, Role request, Profile | P0 |
| **AI Assistant** | RAG pipeline, Legal Q&A, Intent classification | P0 |
| **Complaint System** | Manual complaint creation, listing, detail view | P0 |
| **FIR Generator** | Text-based FIR generation, BNS prediction, completeness check | P0 |
| **Lawyer Listing** | Search, filter, profile view (no recommendations yet) | P0 |
| **Admin** | Role approval queue, basic user management | P0 |
| **Frontend** | Auth pages, Dashboard, AI chat, Complaint flow, FIR view, Lawyer search | P0 |
| **Database** | All core tables, migrations, seeding | P0 |
| **Deployment** | Docker Compose, local dev environment | P0 |

**Phase 1 Exit Criteria:**
- User can register, ask legal questions, file a text complaint, generate FIR, search lawyers.
- Admin can approve/reject role requests.
- JWT auth and role-based access working.

---

### Phase 2 — Intelligence Layer (Weeks 5–8)

| Module | Deliverables | Priority |
|--------|-------------|----------|
| **OCR Pipeline** | Complaint via image/PDF upload, Tesseract integration | P1 |
| **Voice Pipeline** | Complaint via audio, Whisper integration | P1 |
| **Case Analysis** | AI case analysis engine, strength prediction | P1 |
| **Legal Research** | Semantic search across legal corpus | P1 |
| **Contract Review** | Contract upload and clause analysis | P1 |
| **Evidence Analyzer** | Upload evidence, AI entity/timeline extraction | P1 |
| **Document Drafting** | AI-generated legal notices, affidavits, complaints | P1 |
| **FIR Enhancements** | Version history, jurisdiction detection, crime pattern analytics | P1 |
| **Corpus Expansion** | Ingest 50K+ legal chunks, add judgment data, DuckDB analytics | P1 |

**Phase 2 Exit Criteria:**
- Multi-modal complaint filing (text + OCR + voice) working end-to-end.
- Case analysis returns structured output with strength score.
- Legal document drafting produces editable documents.

---

### Phase 3 — Collaboration & Scale (Weeks 9–12)

| Module | Deliverables | Priority |
|--------|-------------|----------|
| **Messaging** | Real-time chat with WebSocket, conversations, read receipts | P2 |
| **Police Dashboard** | FIR queue, assigned FIRs, crime pattern visualization, action workflow | P2 |
| **Lawyer Marketplace** | AI recommendations, rating system, review system | P2 |
| **Social Network** | Knowledge posts, comments, likes, lawyer feed | P2 |
| **Notification System** | WebSocket notifications, mobile push via FCM | P2 |
| **Case Management** | Full lifecycle (CREATED → CLOSED), lawyer assignment | P2 |
| **FIR Workflow** | Complete state machine (DRAFT → CLOSED), police review flow | P2 |
| **Android App** | Core features: auth, AI chat, complaint filing, FIR tracking, messaging | P2 |
| **Performance** | Redis caching, query optimization, Celery task monitoring | P2 |
| **Security Hardening** | Rate limiting, audit logging, file validation, CORS lockdown | P2 |

**Phase 3 Exit Criteria:**
- Real-time messaging working between citizens and lawyers.
- Police can manage FIR queue with full workflow.
- Android app live with core feature parity.
- Platform handles 100+ concurrent users.

---

### Post-MVP Roadmap

| Feature | Timeline |
|---------|----------|
| Multilingual support (Hindi, regional languages) | Month 4 |
| Fine-tuned legal models (QLoRA on domain data) | Month 4-5 |
| Advanced crime pattern analytics (heatmaps, trends) | Month 5 |
| E-court integration (case status, order tracking) | Month 5-6 |
| Payment integration for lawyer consultations | Month 6 |
| Advanced reranking with citation-aware generation | Month 6 |
| Microservices migration (AI service, messaging service) | Month 7+ |
| iOS app | Month 8+ |

---

> **Document Status:** Implementation-ready. Every section provides exact schemas, code patterns, folder structures, and pipeline designs. No generic theory — all actionable specifications for Gemini 3.1 Max to build.

