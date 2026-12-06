# QueryLens — Visual SQL Execution Profiler & Hypothetical Index Simulator
![CI](https://github.com/SyncAnkit/querylens/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16_%2B_HypoPG-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)

# QueryLens — Visual SQL Execution Profiler & Hypothetical Index Simulator

QueryLens is a full-stack database performance workbench for PostgreSQL. Paste any slow `SELECT` query to:
1. **Validate & Parse SQL ASTs (`sqlglot`):** Enforces strict read-only safety and extracts candidate filter, join, and sort columns across table aliases.
2. **Visualize `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` Plans:** Transforms nested PostgreSQL execution plans into an interactive node graph with loop-adjusted **exclusive self-time**, **buffer cache hit ratios**, and **cardinality estimation drift** alerts.
3. **Simulate Zero-Cost Indexes (`HypoPG`):** Test `CREATE INDEX` hypotheses in session memory without disk I/O or production locks, comparing before/after planner costs and verifying whether the PostgreSQL optimizer actually chooses your index.

---

## Architecture

```text
React + @xyflow/react UI  ──►  FastAPI + asyncpg  ──►  PostgreSQL 16 + HypoPG
                                     │
                        ┌────────────┴────────────┐
                        ▼                         ▼
                sqlglot AST Parser        EXPLAIN JSON Normalizer
                & Read-Only Guard         & Heuristic Index Advisor
```

---

## Quickstart

### 1. Start PostgreSQL 16 with `HypoPG`
```bash
docker compose up -d --build
```

### 2. Set Up Backend & Seed Benchmark Data
```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux / macOS:
# source venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # or: cp .env.example .env

# Populate 50k customers, 2k products, 250k orders, 750k order_items (use --quick for 5x faster seed)
python ../db/seed.py

# Start FastAPI server
uvicorn main:app --reload --port 8000
```

### 3. Start Frontend Workbench
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` and pick one of the built-in slow-query presets from the dropdown.

---

## Running Backend Unit Tests
```bash
cd backend
pytest -v
```
