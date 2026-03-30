# 🏢 Enterprise Agent Hub: The Next-Gen Autonomous AI Platform

The **Enterprise Agent Hub (EAH)** is a highly scalable, multi-tenant AI orchestration platform built to revolutionize high-level enterprise workflows. By integrating a suite of highly specialized Autonomous AI Agents, EAH empowers organizations to streamline HR operations, automate marketing collateral generation, perform deep quantitative analytics, and algorithmically evaluate strategic brand collaborations using RAG (Retrieval-Augmented Generation).

---

## 📖 Table of Contents
1. [Executive Summary](#executive-summary)
2. [Tech Stack & Architecture](#tech-stack--architecture)
3. [Multi-Tenant Database Architecture](#multi-tenant-database-architecture)
4. [Agent Execution Engines](#agent-execution-engines)
   - [General Assistant (HR/Info) & RAG](#1-general-assistant-agent-hrinfo--rag)
   - [Analytics Execution Engine (The "Quant")](#2-analytics-execution-engine-the-quant)
   - [Brand Collaborator Agent](#3-brand-collaborator-agent)
5. [Frontend & Data Visualization](#frontend--data-visualization)
6. [API Integrations & External Libraries](#api-integrations--external-libraries)
7. [Security & Data Isolation](#security--data-isolation)
8. [Setup & Deployment](#setup--deployment)

---

## 🎯 Executive Summary
Modern enterprises suffer from highly fragmented data silos. HR has disparate PDF policies, Analytics requires manual SQL and dashboard configurations, and strategic partnerships are assessed on qualitative "gut-feelings". 

The **Enterprise Agent Hub** solves this by bridging state-of-the-art LLMs (Google Gemini 2.5 Flash) directly into the company's data ecosystem. Instead of a single chatbot, EAH routes user queries to specific "Specialist Agents" that can autonomously fetch live web data, query Google BigQuery, read internal vectorized PDFs, mathematically score proposals, write custom Python Code to render plots, and upload those plots to a CDN—all in real time, securely nested inside an isolated tenant database.

---

## 🛠️ Tech Stack & Architecture

### Frontend (Client-Side)
- **Framework:** React 18 powered by Vite for instant HMR compilation.
- **Styling:** Tailwind CSS. We explicitly leverage complex utilities (glass-morphism, gradients, animations, exact grid/flexbox snapping) to create a premium, dashboard-centric UX.
- **Routing:** `react-router-dom` v6 with custom `<ProtectedRoute>` wrappers that subscribe to the global `<AuthContext>`.
- **Data Visualization:** `recharts`. Features advanced SVG-based rendering for dynamic `RadarCharts` and weighted `ScatterCharts`.
- **Markdown Rendering:** `react-markdown` with `remark-gfm` to perfectly parse and display agent reasoning, tables, and lists.
- **Iconography:** `lucide-react` for crisp, consistent vector icons.

### Backend (Server-Side)
- **Language/Framework:** Python 3.10+ using `Flask` (with Flask-CORS).
- **Core LLM Engine:** Google Gemini Pro & Gemini 2.5 Flash (`google-generativeai` SDK).
- **Authentication:** Custom UID generation via `uuid`, password hashing via `werkzeug.security.generate_password_hash` (PBKDF2/SHA-256), and session state management via Flask secure cookies.
- **Vector Database:** `ChromaDB` running completely locally for absolute data privacy during semantic searches.

---

## 🏗️ Multi-Tenant Database Architecture (MongoDB)

To ensure bank-grade data isolation across multiple onboarding companies, the platform utilizes a dynamic database routing mechanism in MongoDB (`pymongo`).

1. **The Master Database (`EAH_Master`):** 
   - Acts as the central directory.
   - Stores the `companies` collection. 
   - When a "Platform Admin" onboard a new enterprise, a `company_uuid` is cryptographically generated. E.g., `company_uuid: 8f7b...` -> `company_db_name: EAH_Tenant_TechCorp`.
2. **The Tenant Database:**
   - 100% isolated databases dynamically provisioned per company.
   - Every read/write operation on the `/api` passes through a custom `get_tenant_db(company_uuid)` resolver.
   - Contain isolated collections: `users` (employees), `chat_sessions` (saved analytics and general agent conversations), and `collaborations` (inbound brand proposals).
3. **Impossibility of Contamination:** If an employee from Company A asks the HR agent a question, the backend exclusively mounts Company A's MongoDB database and Company A's localized ChromaDB vector store. 

---

## 🧠 Agent Execution Engines

EAH utilizes an elaborate Orchestrator-Worker pattern to route user queries seamlessly to the correct highly-specialized agent.

### 1. General Assistant Agent (HR/Info) & RAG
- **Role:** Handles generic workflows and parses internal company documents.
- **Algorithm (Retrieval-Augmented Generation):**
  1. **Ingestion:** A user uploads a PDF. Python's `PyPDF2` strips the text.
  2. **Chunking:** `langchain.text_splitter.RecursiveCharacterTextSplitter` cuts the text into 1,000-character chunks with a 100-character semantic overlap.
  3. **Embedding:** Chunks are embedded via a pre-trained embedding model and stored in the tenant's isolated `ChromaDB` collection.
  4. **Retrieval:** On user query, ChromaDB performs a Cosine-Similarity vector mathematical search, pulling the Top-K most relevant chunks.
  5. **Synthesis:** The LLM is strictly prompted to anchor its response *exclusively* to the retrieved RAG context to prevent hallucinations.

### 2. Analytics Execution Engine (The "Quant")
- **Role:** A world-class data analyst capable of querying SQL, writing Python, and generating live charts.
- **Exhaustive Flow:**
  - **Intent Parsing:** A preliminary LLM extracts a standardized JSON indicating the target `companies` and determining if `needs_internal_data` (BigQuery) or external data (Web Search API) is required.
  - **Data Aggregation:** 
    - *External:* Hits Google Custom Search API to scrape the top 3 live financial URLs.
    - *Internal:* Uses `google.cloud.bigquery` to execute raw SQL against proprietary datasets.
  - **LLM Synthesis:** The LLM consumes the aggregated data and is prompted to extract key datapoints into a standardized CSV string and a markdown summary.
  - **Autonomous Code Execution:** The Agent *writes its own python code* using `pandas` and `matplotlib`.
  - **Safety Sandbox:** The Flask backend safely executes the python script using `exec()`, catching `matplotlib` output streams and converting the buffer into a physical `.png` file representing the plot.
  - **Cloud Hosting:** The generated plot is instantly shipped via the `cloudinary` SDK to a live CDN, returning a URL embedded seamlessly back into the chat interface UI.
  - **Error Healing:** Custom built JSON-repair algorithms utilize `strict=False` in `json.loads` and custom markdown block-stripping to recover corrupted multi-line LLM payloads natively.

### 3. Brand Collaborator Agent
- **Role:** Evaluates inbound B2B marketing proposals by cross-referencing brand alignment.
- **Scoring Algorithm:**
  - The UI passes raw texts of two competing proposals to the Gemini API.
  - **The 5-Axis Metric Paradigm:** The Agent parses the text and evaluates the collaboration mathematically across five criteria:
    1. **Financial Offer (Money)**
    2. **Growth Potential**
    3. **Audience / Platform Fit**
    4. **Brand Value & Trust**
    5. **Risk Safety Score** (Scored out of 100, where higher is mathematically safer).
  - **Normalization:** All disparate metrics are normalized by the prompt into absolute values from 0.0 to 100.0.
  - **Verdict Engine:** A weighted geometric average produces a fractional `final` score. The Agent then generates a rich-text markdown "Overall Verdict" justifying the math against the company's core values.

### 4. The Passive & Utility Worker Agents
While the General, Analytics, and Collaborator agents act as public-facing Orchestrators, EAH relies on a suite of "Headless" Worker Agents that execute discrete, high-privilege tasks transparently in the background.
- **Worker Agent: Global Web Search (`run_worker_agent_search`):** Bypasses LLM training cutoffs by directly querying Google's Custom Search API to scrape live market data, Wikipedia, or competitor news into the agent context window.
- **Worker Agent: Enterprise BigQuery (`run_worker_agent_bigquery`):** Securely binds to GCP BigQuery to execute structured SQL against proprietary massive datasets, returning results asynchronously.
- **Worker Agent: Python Execution Sandbox (`run_worker_agent_code_execution`):** A rigid security sandbox that blindly executes LLM-generated `pandas` and `matplotlib` code via Python's `exec()`. It intercepts outputs and writes binary `.png` files to the native OS filesystem securely.
- **Worker Agent: Cloud CDN Uploader (`run_worker_agent_upload_cloudinary`):** Silently intercepts OS-level generated chart files, authenticates with the Cloudinary REST API, uploads the buffer stream, and injects the live CDN URL back into the LLM context flow.
- **Platform Admin Agent:** An invisible system-level agent responsible for initializing, authenticating, and provisioning new multi-tenant MongoDB clusters on-the-fly when a new Enterprise onboard onto the EAH platform.
- **Marketing Agent:** A highly-tuned creative director agent specialized in SEO and copywriting without RAG contamination.

---

## 📊 Frontend & Data Visualization (Recharts)

The frontend `Analytics Studio` and `BrandCollaborations` dashboards are built using cutting-edge data visualization.

- **Radar Charting (`<RadarChart>`):** The 5-axis metric outputs from the Collaborator Agent are mapped onto a polar grid. The UI injects dynamic `<PolarAngleAxis>` tags and maps the dual-brands to translucent SVG overlays. This instantly reveals which brand outperforms the other visually (e.g. Brand A covers more total area indicating superiority).
- **Risk vs. Reward Inversion Matrix (`<ScatterChart>`):**
  - **X-Axis (Risk Index):** The backend mathematical `safeRisk` metric is scored where higher = safer. The frontend *inverts* this dynamically (`100 - metrics.safeRisk`) to create a true Left-to-Right Risk continuum.
  - **Y-Axis (Reward):** Bound directly to the `final` composite score.
  - **Z-Axis Weighting:** An invisible `ZAxis` weight natively blows up the precise X/Y scatter points into beautiful, translucent "bubbles," creating a premium UI feel.

---

## 🔌 API Integrations & External Libraries

1. **Google Gemini API (`google-generativeai`):** The absolute core intelligence framework. Drives JSON intent parsing, markdown structural generation, Python code writing, and comparative arithmetic reasoning.
2. **Google Search API (`google-api-python-client`):** Used strictly by the Analytics Engine to retrieve real-time financial metrics from the live internet, sidestepping the LLM's inherently static knowledge cutoff.
3. **Google Cloud BigQuery (`google.cloud.bigquery`):** Native hook directly into Google Cloud Data Warehouses for querying raw SQL databases.
4. **ChromaDB (`chromadb`):** Local vectorized NoSQL data store for offline, secure RAG capabilities.
5. **Cloudinary (`cloudinary`):** Acts as the live image CDN. Catches natively generated `matplotlib` PNG files generated by the agent's code execution sandboxes, uploads them silently, and serves them at edge speeds to the React UI.

---

## 🔒 Security & Data Isolation
- **Multi-Tenant Separation:** All database read/write actions are fully containerized. A master global API checks `session.get('company_uuid')` mid-flight on a Flask request.
- **Authentication Guards:** React `react-router` utilizes an `<AuthContext>` check on component mount. Without a valid Backend HTTP-Only session token bridging the gap to a recognized User UID, the `<ProtectedRoute>` logic forcibly ejects the user to `/login`.
- **Sanitized Execution Sandbox:** The Agent's Python script execution (`exec()` block) is strictly confined, intercepting crash errors (`JSONDecodeError`) and forcing silent failure logouts without crashing the main WSGI server.

---

## ⚙️ Setup & Deployment

### 1. Environment Configurations
Create a `.env` file in the `backend/` directory:
```env
# MongoDB Local/Atlas Connection
MONGO_URI="mongodb://localhost:27017/"
MONGO_DB_NAME="EAH_Master"

# Google AI Core Engine
GEMINI_API_KEY="your_gemini_api_key_here"

# Google Search (For Analytics Agent live web-scraping)
GOOGLE_SEARCH_API_KEY="your_gcp_search_key"
GOOGLE_SEARCH_CX="your_search_engine_id"

# Cloudinary CDN for Matplotlib Image Hosting
CLOUDINARY_CLOUD_NAME="your_cloud_name"
CLOUDINARY_API_KEY="your_api_key"
CLOUDINARY_API_SECRET="your_api_secret"
```

### 2. Backend Boot
```bash
cd backend
# Highly recommended: Create a python venv before installing
pip install -r requirements.txt
python app.py
```
*(Runs securely on `http://127.0.0.1:5000`)*

### 3. Frontend Compilation
```bash
cd enterprise-agent-hub
npm install
npm run dev
```
*(Vite HMR compiler runs on `http://localhost:5173`)*

---
*Developed with absolute precision to redefine autonomous enterprise operations.*
