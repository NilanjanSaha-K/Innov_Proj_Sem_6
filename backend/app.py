import os
import logging
import subprocess
import sys
import re
import json
import datetime
import csv
import io
import flask
from flask import Flask, jsonify, request, session
from dotenv import load_dotenv
import json


from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from werkzeug.utils import secure_filename

import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from google import genai
from google.genai import types
from flask_cors import CORS

import chromadb
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import cloudinary
import cloudinary.uploader

try:
    from google.cloud import bigquery, storage
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaInMemoryUpload
    
    
    import pymongo
    from werkzeug.security import generate_password_hash, check_password_hash
    import uuid
except ImportError:
    print("ERROR: Google Cloud/MongoDB libraries not found.")
    print("Please run: pip install google-cloud-bigquery google-cloud-storage google-auth google-api-python-client google-auth-httplib2 google-auth-oauthlib pymongo werkzeug")
    
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
dotenv_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '.env'))
if not os.path.exists(dotenv_path):
    logging.error(f".env file not found at {dotenv_path}")
else:
    load_dotenv(dotenv_path=dotenv_path)
    logging.info(f".env file loaded from {dotenv_path}")


GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID") 
GCS_BUCKET_NAME = os.getenv("GCS_BUCKET_NAME")

# Cloudinary Setup
try:
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True
    )
except Exception as e:
    logging.warning(f"Cloudinary config failed: {e}")

# In app.py, we get user email from session usually, but fallback to env for testing
DEFAULT_USER_EMAIL = os.getenv("USER_EMAIL_ADDRESS") 

# --- 2. Initialize Google Gemini ---
if not GOOGLE_API_KEY:
    logging.warning("GOOGLE_API_KEY not found in .env file. Most services will fail.")
else:
    logging.info("Google API Key found. Skipping deprecated init.")

# --- 3a. Initialize RAG Service ---
PERSIST_DIRECTORY = os.path.abspath(os.path.join(os.path.dirname(__file__), 'chroma_db'))
COLLECTION_NAME = "RAGdataset"
embedding_model = None
chroma_client = None
rag_collection = None
if GOOGLE_API_KEY:
    try:
        embedding_model = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001", 
            task_type="retrieval_query"
        )
        logging.info("Gemini Embedding Model initialized.")
        if not os.path.exists(PERSIST_DIRECTORY):
            os.makedirs(PERSIST_DIRECTORY)
            logging.info(f"Created new ChromaDB directory at: {PERSIST_DIRECTORY}")
        
        chroma_client = chromadb.PersistentClient(path=PERSIST_DIRECTORY)
        rag_collection = chroma_client.get_or_create_collection(name="RAGdataset_legacy")
        logging.info(f"ChromaDB initialized at {PERSIST_DIRECTORY}")
    except Exception as e:
        logging.error(f"Error initializing RAG service: {e}")

def get_tenant_rag_collection(company_uuid: str | None):
    """Return the ChromaDB collection exclusively for this company.
    Each company gets a collection named  'rag_{sanitised_uuid}'.
    Falls back to the legacy collection when no UUID is provided."""
    if chroma_client is None or embedding_model is None:
        return None
    if not company_uuid:
        return rag_collection          # legacy fallback
    safe_name = "rag_" + re.sub(r'[^a-zA-Z0-9_-]', '_', company_uuid)[:60]
    try:
        return chroma_client.get_or_create_collection(name=safe_name)
    except Exception as e:
        logging.error(f"Failed to get tenant RAG collection for {company_uuid}: {e}")
        return None

# --- 3b. Initialize Worker Agent Client ---
genai_client = None
if GOOGLE_API_KEY:
    try:
        genai_client = genai.Client(api_key=GOOGLE_API_KEY)
        logging.info("Gemini Client (for Worker Agent) initialized successfully.")
    except Exception as e:
        logging.error(f"Error initializing Gemini Client: {e}")

# --- 3c. Initialize Specialist Agent Instructions ---
customer_support_instruction = ""
hr_assistant_instruction = ""
marketing_agent_instruction = ""
analytics_agent_instruction = ""
admin_agent_instruction = ""
general_agent_instruction = "You are a helpful enterprise assistant."

if GOOGLE_API_KEY:
    try:
        # Customer Support
        customer_support_instruction = (
            "You are a helpful customer support assistant. Your job is to answer the user's question "
            "using *only* the context provided. Do not use your own knowledge. "
            "If the context provided does not contain the answer to the question, "
            "you MUST respond with the exact phrase: "
            "I'm sorry, I could not find that information in our knowledge base."
        )

        # HR Assistant
        hr_assistant_instruction = (
            "You are a helpful HR assistant. "
            "First, try to answer using the provided context. "
            "If the context is missing, you MUST respond with 'I'm sorry, I could not find that information in our knowledge base.' "
            "If you are asked to generate a general answer, be helpful, professional, and concise."
        )

        # Marketing
        marketing_agent_instruction = "You are a creative marketing assistant. Generate compelling, engaging, and professional content as requested."

        # Analytics (Upgraded)
        analytics_agent_instruction = (
            "You are an Expert Data Analyst. Your primary goal is to output structured, quantitative data rather than descriptive text.\n"
            "1. **DATA OVER TEXT:** Prioritize Markdown tables, bulleted lists of metrics, and specific figures over paragraphs.\n"
            "2. **STRICT QUANTIFICATION:** Never use qualitative terms (e.g., 'high growth') without the backing number (e.g., '25% YoY growth').\n"
            "3. **TABULAR FORMAT:** Whenever comparing two or more entities/periods, you MUST use a Markdown table.\n"
            "4. **KEY METRICS:** Isolate key performance indicators (KPIs) at the top of your response.\n"
            "5. **CONCISE ANALYSIS:** Explanations should be brief footnotes to the data, not long narratives."
            
            "6. **CODING RULES:**\n"
            "   - You MUST explicitly `import pandas as pd` and `import numpy as np` if used.\n"
            "   - **NEVER use `pd.np`.** It is deprecated. Always use `np` directly (e.g., `np.nan`, `np.random`).\n"
            "   - **STYLE RULE:** Use `plt.style.use('ggplot')` or `plt.style.use('default')`. **NEVER** use `plt.style.use('matplotlib.rcParams')` as it causes a crash.\n"
            "   - Ensure all graphs use standard matplotlib styles.\n"
        )

        # Admin
        admin_agent_instruction = "You are an admin assistant. Follow the instructions precisely. Respond with only 'Task completed' or 'Error: [reason]'."
        
        logging.info("All Agent Instructions initialized successfully.")

    except Exception as e:
        logging.error(f"Error initializing specialist agent instructions: {e}")

# --- 4. Initialize Flask App & Firebase ---
app = Flask(__name__)

# Updated for Localhost & MongoDB
app.config['SESSION_COOKIE_NAME'] = 'session'
app.config['SESSION_COOKIE_SECURE'] = False       # False for localhost HTTP
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

CORS(app, supports_credentials=True, resources={r"/*": {"origins": ["http://localhost:5173", "http://localhost:3000"]}})
app.secret_key = 'srgugrk akkuyawgyawkuygak gfkuygseakhfakuykga'

# --- MONGODB INITIALIZATION ---
mongo_client = None
mongo_master_db = None
mongo_db = None # Deprecated legacy global, phasing out

def init_mongodb():
    global mongo_client, mongo_master_db, mongo_db
    try:
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
        mongo_db_name = os.getenv("MONGO_DB_NAME", "Innovative Project")
        
        import certifi
        mongo_client = pymongo.MongoClient(mongo_uri, tlsCAFile=certifi.where())
        mongo_master_db = mongo_client["EAH_Master"]
        mongo_db = mongo_client[mongo_db_name] # Legacy fallback to prevent crashing during migration
        
        # Test connection
        mongo_client.admin.command('ping')
        logging.info(f"✅ MongoDB Master and Legacy Initialized Successfully")
    except Exception as e:
        logging.critical(f"🔥 FATAL: MongoDB Initialization Failed: {e}")

def get_tenant_db(company_uuid=None):
    """Dynamically resolves the company's isolated MongoDB database from EAH_Master."""
    if mongo_client is None:
        return None
    if not company_uuid:            # no UUID = admin from EAH_Master (no tenant db)
        return None
    
    # Look up the company UUID in the master database 
    company = mongo_master_db.companies.find_one({"company_uuid": company_uuid})
    if company and "company_db_name" in company:
        return mongo_client[company["company_db_name"]]
    
    return None  # Unknown UUID → caller must handle this as an error

# Run the initialization
init_mongodb()

# --- 5. HELPER FUNCTIONS (Tools & Logic) ---
# --- HELPER: Process & Ingest Document ---
def ingest_document(file_path, filename, collection=None):
    """Ingests a document into a specific ChromaDB collection.
    If collection is None it falls back to the global rag_collection."""
    target = collection if collection is not None else rag_collection
    try:
        text = ""
        if filename.endswith('.pdf'):
            reader = PdfReader(file_path)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        else:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()

        if not text.strip():
            return False, "Empty file"

        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
        chunks = text_splitter.split_text(text)

        if target is None or embedding_model is None:
            return False, "RAG System not initialized"

        ids       = [f"{filename}_{i}" for i in range(len(chunks))]
        metadatas = [{"source": filename} for _ in chunks]
        embeddings = [embedding_model.embed_query(chunk) for chunk in chunks]

        target.add(ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas)
        logging.info(f"Ingested '{filename}' ({len(chunks)} chunks) into collection '{target.name}'")
        return True, f"Successfully added {len(chunks)} chunks from '{filename}'."

    except Exception as e:
        logging.error(f"Ingestion Error: {e}")
        return False, str(e)

# --- NEW: User Management Logic ---
ALLOWED_SUPER_ADMINS = ["nilanjansaha2345@gmail.com", "banerjeemeghamitra@gmail.com"]

def create_system_user(email, password, display_name, role="EMPLOYEE", db=None):
    """
    Creates a user in a tenant MongoDB database with hashed password and correct role.
    'db' must be the already-resolved tenant database object.
    """
    if db is None:
        return {"error": "No tenant database provided."}

    try:
        # Check if user already exists in THIS tenant database
        if db.users.find_one({"email": email}):
            return {"error": "User with this email already exists."}
            
        uid = str(uuid.uuid4())
        hashed_password = generate_password_hash(password)

        user_data = {
            "uid": uid,
            "email": email,
            "password": hashed_password,
            "displayName": display_name,
            "role": role,
            "createdAt": datetime.datetime.now(datetime.timezone.utc),
            "isActive": True
        }
        db.users.insert_one(user_data)
        logging.info(f"Created user {uid} ({role}) in db '{db.name}'")

        return {"success": True, "uid": uid, "role": role, "email": email}

    except Exception as e:
        logging.error(f"Error creating system user: {e}")
        return {"error": str(e)}


# --- NEW: Platform Admin Single-Tenant Provisioning ---
@app.route('/api/platform/create-company', methods=['POST'])
def platform_create_company():
    """
    PLATFORM ADMIN ONLY. 
    1. Generates a 'company_uuid'
    2. Provisions 'company_db_name'
    3. Saves mapping in EAH_Master.companies
    4. Creates the first SUPER_ADMIN in EAH_Master.super_admins linked natively to the UUID
    5. Initializes the isolated Tenant Database.
    """
    if session.get('user_role') != "PLATFORM_ADMIN":
        return jsonify({"error": "Unauthorized. Platform Admin access only."}), 403

    try:
        data = request.json
        company_name = data.get("companyName")
        admin_email = data.get("adminEmail")
        admin_password = data.get("adminPassword")
        
        if not company_name or not admin_email or not admin_password:
            return jsonify({"error": "Missing required fields."}), 400
            
        company_uuid = str(uuid.uuid4())
        # Clean company name for MongoDB (no spaces, all lowercase)
        import re
        clean_name = re.sub(r'[^a-zA-Z0-9]', '', company_name.lower())
        company_db_name = f"{clean_name}_tenant_db"
        
        # 1. Register Company in Master DB
        if mongo_master_db.companies.find_one({"company_db_name": company_db_name}):
            return jsonify({"error": "Company database naming conflict. Try a different name."}), 400
            
        mongo_master_db.companies.insert_one({
            "company_name": company_name,
            "company_uuid": company_uuid,
            "company_db_name": company_db_name,
            "createdAt": datetime.datetime.now(datetime.timezone.utc)
        })
        
        # 2. Register Super Admin in Master DB (Central Auth)
        if mongo_master_db.super_admins.find_one({"email": admin_email}):
            return jsonify({"error": "Super Admin email already registered globally."}), 400
            
        mongo_master_db.super_admins.insert_one({
            "uid": str(uuid.uuid4()),
            "email": admin_email,
            "password": generate_password_hash(admin_password),
            "displayName": admin_email.split('@')[0],
            "role": "SUPER_ADMIN",
            "company_uuid": company_uuid, 
            "createdAt": datetime.datetime.now(datetime.timezone.utc),
            "isActive": True
        })



        
        # 3. Physically Initialize the Isolated Tenant Database
        new_tenant_db = mongo_client[company_db_name]
        
        # We manually insert a dummy record so the database physically writes to disk
        new_tenant_db.users.insert_one({
            "info": f"Tenant Cluster initialized securely for {company_name}",
            "createdAt": datetime.datetime.now(datetime.timezone.utc)
        })



        
        logging.info(f"🚀 Multi-Tenant Provisioned: {company_name} | UUID: {company_uuid} | DB: {company_db_name}")

        # Send welcome email to the new Super Admin with all credentials + company UUID
        display_name = admin_email.split('@')[0]
        email_sent = send_welcome_email(
            recipient_email=admin_email,
            display_name=display_name,
            password=admin_password,
            role="SUPER_ADMIN",
            company_uuid=company_uuid
        )
        if email_sent:
            logging.info(f"Welcome email sent to Super Admin: {admin_email}")
        else:
            logging.warning(f"Failed to send welcome email to {admin_email}")
        
        return jsonify({
            "success": True, 
            "message": f"Successfully created isolated database for {company_name}.",
            "company_uuid": company_uuid,
            "admin_email": admin_email,
            "email_sent": email_sent
        }), 201

    except Exception as e:
        logging.error(f"Platform Admin Company Creation Error: {e}")
        return jsonify({"error": str(e)}), 500

def extract_json(text_response):
    """Extracts a JSON object from a text string."""
    try:
        # 1. Clean up potential markdown code block wrappers
        text = text_response.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
            
        start_index = text.find('{')
        if start_index == -1: return None
        end_index = text.rfind('}')
        if end_index == -1: return None
        
        json_str = text[start_index:end_index+1]
        
        # 2. Handle literal unescaped newlines inside JSON string values
        # Gemini sometimes returns raw newlines instead of \n 
        try:
            return json.loads(json_str, strict=False)
        except json.JSONDecodeError:
            # Fallback: attempt basic newline escaping (a common LLM JSON error)
            # This replaces actual newlines with the literal characters '\n'
            # Note: This is rudimentary, but strict=False usually catches it.
            logging.warning("JSON strict=False failed, attempting raw newline sanitization...")
            json_str = json_str.replace('\n', '\\n').replace('\r', '')
            # But wait, replacing ALL newlines breaks structural newlines if keys are unquoted etc.
            # strict=False is usually enough. Let's just try loading again.
            return json.loads(json_str, strict=False)
            
    except Exception as e:
        logging.error(f"JSON Decode Error Extracting Agent Payload: {e}")
        return None

def clean_rag_context(documents: list) -> str:
    full_text = " ".join(documents)
    cleaned_text = re.sub(r'\s+', ' ', full_text).strip()
    return cleaned_text

# --- 5a. Worker Agent Tools ---

def run_worker_agent_bigquery(sql_query: str) -> str:
    logging.info("Worker: Running BigQuery...")
    try:
        SCOPES = ['https://www.googleapis.com/auth/bigquery', 'https://www.googleapis.com/auth/drive.readonly']
        creds = service_account.Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        client = bigquery.Client(credentials=creds, project=PROJECT_ID)
        query_job = client.query(sql_query)
        results = query_job.result()
        output = []
        header = [field.name for field in results.schema]
        output.append(",".join(header))
        for row in results:
            output.append(",".join([str(item) for item in row]))
        return "\n".join(output)
    except Exception as e:
        logging.error(f"BigQuery Error: {e}")
        return f"Error: {e}"

def run_worker_agent_search(instruction: str) -> str:
    logging.info(f"Worker: Searching Google for '{instruction}'...")
    try:
        google_search_tool = types.Tool(google_search=types.GoogleSearch())
        config = types.GenerateContentConfig(tools=[google_search_tool])
        
        system_instruction = (
            "You are an Expert Market Intelligence Analyst. Your job is to perform deep, strategic research. "
            "Search for financial data, product strategies, competitor news, market gaps, and launch plans as requested. "
            "Synthesize the search results into a detailed, comprehensive research summary."
        )
        contents = [
            {"role": "user", "parts": [{"text": "Your system prompt is: " + system_instruction}]},
            {"role": "model", "parts": [{"text": "Understood. I will conduct expert market intelligence research."}]},
            {"role": "user", "parts": [{"text": instruction}]}
        ]
        response = genai_client.models.generate_content(
            model="models/gemini-3-flash-preview", 
            contents=contents,
            config=config
        )
        return response.text
    except Exception as e:
        logging.error(f"Search Error: {str(e)}")
        return f"Error: {str(e)}"

def run_worker_agent_code_execution(python_code: str) -> str:
    logging.info("Worker: Executing Python code...")
    try:
        process = subprocess.run(
            [sys.executable, "-c", python_code],
            capture_output=True, text=True, check=True
        )
        return process.stdout
    except subprocess.CalledProcessError as e:
        logging.error(f"Code execution failed: {e.stderr}")
        return f"Error in code execution: {e.stderr}"

def run_worker_agent_upload_cloudinary(local_file_path: str, public_id: str) -> str:
    logging.info(f"Worker: Uploading '{local_file_path}' to Cloudinary...")
    try:
        # Strip extension for Cloudinary public_id
        clean_id = public_id.rsplit('.', 1)[0]
        
        response = cloudinary.uploader.upload(
            local_file_path,
            public_id=clean_id,
            unique_filename=False,
            overwrite=True
        )
        # return the secure (https) URL
        return response.get("secure_url", "")
    except Exception as e:
        logging.error(f"Cloudinary Upload Error: {e}")
        # Return empty string on failure so frontend doesn't show a broken image icon
        return ""


def run_worker_agent_export_docs(text_content, report_title, user_email):
    logging.info(f"Worker: Creating Google Doc for {user_email}...")
    
    # 1. Validation
    if not SERVICE_ACCOUNT_FILE:
        return "Error: Service Account Credentials missing."
    if not user_email or "@" not in user_email:
        logging.error(f"Invalid email provided for export: {user_email}")
        return "Error: Invalid user email. Cannot share document."

    try:
        # 2. Setup Services
        SCOPES = ['https://www.googleapis.com/auth/documents', 
                  'https://www.googleapis.com/auth/drive']
        creds = service_account.Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        docs_service = build('docs', 'v1', credentials=creds)
        drive_service = build('drive', 'v3', credentials=creds)

        # 3. Create Document
        title = f"{report_title} - {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
        doc = docs_service.documents().create(body={'title': title}).execute()
        document_id = doc.get('documentId')

        # 4. Insert Content
        requests = [{'insertText': {'location': {'index': 1}, 'text': text_content}}]
        docs_service.documents().batchUpdate(documentId=document_id, body={'requests': requests}).execute()

        # 5. SHARE PERMISSION (The Critical Fix)
        # We allow "writer" access so the user can edit their report
        try:
            drive_service.permissions().create(
                fileId=document_id,
                body={'type': 'user', 'role': 'writer', 'emailAddress': user_email},
                fields='id'
            ).execute()
            logging.info(f"Successfully shared Doc {document_id} with {user_email}")
        except Exception as share_error:
            logging.error(f"Failed to share document: {share_error}")
            return f"Error: Document created but sharing failed. Check server logs."

        return f"https://docs.google.com/document/d/{document_id}/edit"
        
    except Exception as e:
        logging.error(f"Error exporting to Docs: {e}")
        return f"Error: {str(e)}"

def run_worker_agent_export_sheets(csv_data, report_title, user_email):
    logging.info(f"Worker: Creating Google Sheet for {user_email}...")
    
    if not SERVICE_ACCOUNT_FILE: return "Error: Service Account Credentials missing."
    if not user_email or "@" not in user_email: return "Error: Invalid user email."

    try:
        SCOPES = ['https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']
        creds = service_account.Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)
        sheets_service = build('sheets', 'v4', credentials=creds)
        drive_service = build('drive', 'v3', credentials=creds)

        # Parse CSV Data
        try:
            f = io.StringIO(csv_data.strip())
            values = list(csv.reader(f))
        except:
            values = [[line] for line in csv_data.split('\n')]

        # Create Sheet
        title = f"{report_title} - {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
        spreadsheet = sheets_service.spreadsheets().create(body={'properties': {'title': title}}).execute()
        spreadsheet_id = spreadsheet.get('spreadsheetId')

        # Write Data
        sheets_service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id, range="Sheet1!A1", valueInputOption="RAW", body={'values': values}
        ).execute()

        # SHARE PERMISSION (The Critical Fix)
        try:
            drive_service.permissions().create(
                fileId=spreadsheet_id,
                body={'type': 'user', 'role': 'writer', 'emailAddress': user_email},
                fields='id'
            ).execute()
            logging.info(f"Successfully shared Sheet {spreadsheet_id} with {user_email}")
        except Exception as share_error:
            logging.error(f"Failed to share sheet: {share_error}")
            return f"Error: Sheet created but sharing failed."

        return f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
        
    except Exception as e:
        logging.error(f"Error exporting to Sheets: {e}")
        return f"Error: {str(e)}"
# --- 5b. Intent Parsing & Strategy ---

def parse_analytics_intent(user_query: str) -> dict:
    logging.info("🧠 Parser: Analyzing analytics intent...")
    prompt = (
        f"Analyze this user query: \"{user_query}\"\n"
        f"Extract the following fields into a JSON object:\n"
        f"1. 'companies': A list of strings of company names mentioned.\n"
        f"2. 'export_format': One of ['docs', 'sheets', 'none'].\n"
        f"3. 'needs_internal_data': Boolean. True if user implies using internal/SQL data.\n"
        f"Output ONLY the JSON."
    )
    try:
        response = genai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=analytics_agent_instruction)
        )
        return extract_json(response.text) or {"companies": [], "export_format": "none", "needs_internal_data": False}
    except Exception:
        return {"companies": [], "export_format": "none", "needs_internal_data": False}

def generate_search_strategy(user_query: str, entity_name: str) -> str:
    logging.info(f"Generating search strategy for '{entity_name}'...")
    prompt = (
        f"User Query: \"{user_query}\"\n"
        f"Target Entity: \"{entity_name}\"\n"
        f"Generate the SINGLE best Google Search query (max 10 words) to find data/strategy for this entity."
    )
    try:
        response = genai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=analytics_agent_instruction)
        )
        return response.text.strip().replace('"', '')
    except Exception:
        return f"{entity_name} financial data 2024"

# --- 5c. Advanced Analytics Pipeline (Ported Logic) ---

def run_analytics_agent_advanced(query: str, user_email: str, use_internal_data: bool = False, custom_sql: str = None):
    if not genai_client:
        return {"error": "Agent is not available. Check API Key."}
    
    logging.info(f"Analytics Agent: Starting advanced pipeline for '{query}'")
    
    try:
        # 1. Intent Parsing
        intent = parse_analytics_intent(query)
        logging.info(f"\n--- [AGENT THOUGHT LOG] ---")
        logging.info(f"PARSED INTENT: {json.dumps(intent)}")
        
        companies = intent.get('companies', [])
        needs_internal = use_internal_data if use_internal_data else intent.get('needs_internal_data', False)
        
        logging.info(f"STRATEGY: Needs Internal DB = {needs_internal}, Target Companies = {companies}")
        
        data_source_1 = "No data found."
        data_source_2 = "No data found."
        
        # 2. Data Gathering (with Error Safety)
        try:
            if needs_internal:
                sql = custom_sql if custom_sql else "SELECT * FROM `aiintensiveproject.company_data.sales_trends`"
                data_source_1 = run_worker_agent_bigquery(sql)
                if len(companies) >= 1:
                    rival = companies[0]
                    q = generate_search_strategy(query, rival)
                    data_source_2 = run_worker_agent_search(q)
            else:
                if len(companies) >= 1:
                    q1 = generate_search_strategy(query, companies[0])
                    data_source_1 = run_worker_agent_search(q1)
                if len(companies) >= 2:
                    q2 = generate_search_strategy(query, companies[1])
                    data_source_2 = run_worker_agent_search(q2)
                elif len(companies) == 0:
                    # Fallback for general queries
                    data_source_1 = run_worker_agent_search(query)

        except Exception as tool_err:
            logging.error(f"Tool Execution Failed: {tool_err}")
            data_source_1 = f"Error gathering data: {str(tool_err)}"

        # 3. Analysis & Graphing & CSV Extraction
        local_graph_file = f"temp_app_graph_{datetime.datetime.now().timestamp()}.png"
        
        logging.info(f"GATHERED DATA: Source 1 Length={len(data_source_1)}, Source 2 Length={len(data_source_2)}")
        logging.info(f"PROMPTING GEMINI: Requesting markdown summary, CSV extraction, and python matplotlib plotting...")
        
        # UPDATED PROMPT: Explicitly asks for csv_data
        prompt = (
            f"You are a world-class data analyst. Perform analysis.\n"
            f"USER QUERY: \"{query}\"\n"
            f"DATA SOURCE 1:\n{data_source_1}\n"
            f"DATA SOURCE 2:\n{data_source_2}\n"
            f"TASKS:\n"
            f"1. Summarize findings quantitatively in Markdown.\n"
            f"2. EXTRACT the key data points into a clean CSV string (headers and rows) suitable for Excel.\n"
            f"3. Write Python code (pandas/matplotlib) to plot charts IF data allows. Save as '{local_graph_file}'. Do NOT add data labels.\n"
            f"Respond JSON: {{ \"text_summary\": \"...\", \"csv_data\": \"...\", \"python_graph_code\": \"...\" }}"
        )
        
        response = genai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(system_instruction=analytics_agent_instruction)
        )
        
        # Safety Check
        if not response.parts:
            return {"error": "AI Safety Filter triggered. Please rephrase your query."}

        report = extract_json(response.text)
        
        # Fallback if JSON extraction fails
        if not report: 
            logging.error("Failed to extract JSON from model response")
            return {
                "summary": response.text, 
                "graph_url": "", 
                "csv_data": "", 
                "raw_data_1": str(data_source_1)
            }
        
        summary = report.get("text_summary", "No summary generated.")
        csv_data = report.get("csv_data", "") # <--- Extract CSV
        code = report.get("python_graph_code", "")
        
        logging.info(f"GEMINI RESPONSE: Extracted {len(summary)} char summary and {len(csv_data)} char CSV data.")
        
        graph_url = ""
        if "import" in code:
            logging.info(f"CODE DETECTED: Executing {len(code)} characters of Python Matplotlib code...")
            try:
                exec_result = run_worker_agent_code_execution(code)
                logging.info(f"PYTHON EXECUTION RESULT: {exec_result.strip()}")
                
                if os.path.exists(local_graph_file):
                    logging.info(f"GRAPH FILE FOUND: Uploading {local_graph_file} to Cloudinary...")
                    timestamp_str = str(int(datetime.datetime.now().timestamp()))
                    cloud_id = f"analytics_{timestamp_str}"
                    graph_url = run_worker_agent_upload_cloudinary(local_graph_file, cloud_id)
                    logging.info(f"UPLOAD SUCCESS: Graph URL = {graph_url}")
                    os.remove(local_graph_file)
                elif "Error" in exec_result:
                    logging.warning(f"Graph Code Execution Failed: {exec_result}")
                else:
                    logging.warning(f"Graph code ran successfully but {local_graph_file} was not produced.")
            except Exception as graph_err:
                logging.error(f"Graph Generation Error: {graph_err}")

        logging.info(f"--- [AGENT LOG END] ---\n")

        return {
            "summary": summary,
            "graph_url": graph_url,
            "csv_data": csv_data, # <--- Return CSV to frontend
            "raw_data_1": str(data_source_1) # Removed length limit so data is complete
        }

    except Exception as e:
        logging.error(f"Analytics Pipeline Critical Failure: {e}")
        return {"error": f"Server Error: {str(e)}"}


# --- 5d. Agent Execution Functions (Existing) ---

def query_rag(query_text: str, n_results: int = 3, collection=None):
    """Query a specific ChromaDB collection (defaults to global for legacy use)."""
    target = collection if collection is not None else rag_collection
    if target is None or embedding_model is None:
        return [], []
    try:
        query_embedding = embedding_model.embed_query(query_text)
        results = target.query(query_embeddings=[query_embedding], n_results=n_results)
        return results.get('documents', [[]])[0], results.get('metadatas', [[]])[0]
    except Exception as e:
        logging.error(f"Error querying RAG: {e}")
        return [], []

def run_customer_support_agent(query: str, rag_col=None):
    logging.info(f"Customer Agent: RAG search for '{query}'")
    documents, _ = query_rag(query, collection=rag_col)
    rag_response = ""
    
    if documents:
        context = clean_rag_context(documents)
        prompt = f"Context:\n{context}\n\nQuestion:\n{query}"
        try:
            rag_response = genai_client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=types.GenerateContentConfig(system_instruction=customer_support_instruction)
            ).text
        except Exception as e:
            rag_response = f"Error: {e}"
    else:
        rag_response = "I'm sorry, I could not find that information in our knowledge base."

    if "i'm sorry" in rag_response.lower():
        logging.info("Customer Agent: Fallback to Search.")
        return run_worker_agent_search(query)
    return rag_response

def run_hr_assistant_agent(query: str, rag_col=None):
    documents, _ = query_rag(query, collection=rag_col)
    rag_response = ""
    if documents:
        context = clean_rag_context(documents)
        prompt = f"Context:\n{context}\n\nQuestion:\n{query}"
        try:
            rag_response = genai_client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=types.GenerateContentConfig(system_instruction=hr_assistant_instruction)
            ).text
        except: rag_response = "Error"
    else:
        rag_response = "I'm sorry..."
    
    if "i'm sorry" in rag_response.lower():
        logging.info("HR Agent: Fallback to Search.")
        search_res = run_worker_agent_search(query)
        return search_res
    return rag_response

def run_marketing_agent(query: str):
    return genai_client.models.generate_content(
        model='gemini-2.5-flash',
        contents=query,
        config=types.GenerateContentConfig(system_instruction=marketing_agent_instruction)
    ).text

def run_admin_agent(query: str):
    return genai_client.models.generate_content(
        model='gemini-2.5-flash',
        contents=query,
        config=types.GenerateContentConfig(system_instruction=admin_agent_instruction)
    ).text

# --- 5e. General Agent (Orchestrator) ---
def run_general_agent_orchestrator(query: str, user_role: str, user_email: str, user_name: str, tenant_rag_col=None):

    # 1. Classification
    classification_prompt = (
        f"Classify the query into: HR_ASSISTANT, CUSTOMER_SUPPORT, MARKETING, ANALYTICS, ADMIN, GENERAL_CHAT.\n"
        f"Rules: 'sales', 'revenue', 'trends', 'competitor', 'compare' -> ANALYTICS.\n"
        f"Query: '{query}'\nResponse (Category only):"
    )
    try:
        intent = genai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=classification_prompt
        ).text.strip().upper()
        logging.info(f"Orchestrator: Intent = {intent}")
    except: return "Error in classification."

    # 2. Access Control
    allowed = False
    if user_role == "PUBLIC": allowed = (intent in ["CUSTOMER_SUPPORT", "GENERAL_CHAT"])
    elif user_role == "EMPLOYEE": allowed = (intent in ["HR_ASSISTANT", "CUSTOMER_SUPPORT", "MARKETING", "ANALYTICS", "GENERAL_CHAT"])
    elif user_role == "ADMIN": allowed = True
    
    if not allowed: return f"Access Denied: {user_role} cannot access {intent}."

    # 3. Context Injection
    user_context_header = f"USER CONTEXT: Name='{user_name}', Email='{user_email}', Role='{user_role}'\n\n"

    # 4. Routing — pass tenant_rag_col to all RAG-using agents
    if intent == "ANALYTICS":
        result = run_analytics_agent_advanced(query, user_email)
        if isinstance(result, dict):
            final_text = f"{result['summary']}\n\n"
            if result.get('graph_url'): final_text += f"**Graph:** ![Graph]({result['graph_url']})"
            return final_text
        return str(result)
        
    elif intent == "CUSTOMER_SUPPORT": 
        return run_customer_support_agent(user_context_header + query, rag_col=tenant_rag_col)
    elif intent == "HR_ASSISTANT": 
        return run_hr_assistant_agent(user_context_header + query, rag_col=tenant_rag_col)
    elif intent == "MARKETING": 
        return run_marketing_agent(user_context_header + query)
    elif intent == "ADMIN": 
        return run_admin_agent(query)
    else: 
        return genai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=f"You are a helpful enterprise assistant. {user_context_header} Query: {query}",
            config=types.GenerateContentConfig(system_instruction=general_agent_instruction)
        ).text
# --- HELPER: Send Welcome Email ---
def send_welcome_email(recipient_email, display_name, password, role, company_uuid=None):
    sender_email = os.getenv("EMAIL_SENDER_ADDRESS")
    sender_password = os.getenv("EMAIL_SENDER_APP_PASSWORD")
    
    if not sender_email or not sender_password:
        logging.error("Email credentials missing in .env")
        return False

    # Email Content (HTML)
    subject = "Welcome to Enterprise Agent Hub - Your Account Details"
    
    # Define access based on role
    access_list = "<li>General Chat Assistant</li>"
    if role == "EMPLOYEE" or role == "ADMIN":
        access_list += """
            <li>Analytics Studio (Market Research & Data Visualization)</li>
            <li>HR & Marketing Agents</li>
            <li>Document Generation Tools</li>
        """
    if role in ["ADMIN", "SUPER_ADMIN"]:
        access_list += "<li><strong>Admin Dashboard (User Management &amp; Knowledge Base)</strong></li>"

    uuid_block = ""
    if company_uuid:
        uuid_block = f"<div style='background-color:#fefce8;border-left:4px solid #f59e0b;padding:15px;margin:20px 0;'><p><strong>Company UUID:</strong></p><p style='font-family:monospace;color:#92400e;word-break:break-all;'>{company_uuid}</p><p style='font-size:12px;color:#78350f;'>Share this with your team members so they can log in to your workspace.</p></div>"

    html_content = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #333;">
        <div style="max-width: 600px; margin: 0 auto; border: 1px solid #e0e0e0; border-radius: 10px; overflow: hidden;">
          
          <div style="background-color: #2563eb; padding: 20px; text-align: center;">
            <h2 style="color: white; margin: 0;">Welcome to Enterprise Agent Hub</h2>
          </div>
          
          <div style="padding: 30px;">
            <p>Hello <strong>{display_name}</strong>,</p>
            <p>Your account has been successfully provisioned. You now have access to our AI-powered workforce platform.</p>
            
            <div style="background-color: #f8fafc; border-left: 4px solid #2563eb; padding: 15px; margin: 20px 0;">
              <p style="margin: 0 0 10px 0;"><strong>Your Login Credentials:</strong></p>
              <p style="margin: 5px 0;">📧 Email: {recipient_email}</p>
              <p style="margin: 5px 0;">🔑 Temporary Password: <strong>{password}</strong></p>
            </div>

            <p><strong>Your Access Level: {role}</strong></p>
            <ul>
              {access_list}
            </ul>
            {uuid_block}


            <p>Please log in and change your password if necessary.</p>
            
            <div style="text-align: center; margin-top: 30px;">
              <a href="http://localhost:5173/login" style="background-color: #0f172a; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold;">Login to Dashboard</a>
            </div>
          </div>
          
          <div style="background-color: #f1f5f9; padding: 15px; text-align: center; font-size: 12px; color: #64748b;">
            &copy; 2025 Enterprise Agent Hub. All rights reserved.<br>
            This is an automated system message.
          </div>
        </div>
      </body>
    </html>
    """

    try:
        # Create Message
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = sender_email
        message["To"] = recipient_email
        message.attach(MIMEText(html_content, "html"))

        # Send Email via Gmail SMTP
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, recipient_email, message.as_string())
        
        logging.info(f"Welcome email sent to {recipient_email}")
        return True
    except Exception as e:
        logging.error(f"Failed to send email: {e}")
        return False

# --- 6. API Endpoints ---

@app.route('/api/hello', methods=['GET'])
def hello():
    return jsonify({"message": "Hello from Enterprise Agent Hub!"})

@app.route('/api/config', methods=['GET'])
def api_config():
    """
    Serves public configuration to the frontend.
    NEVER return your Client Secret or Service Account Keys here.
    """
    # Option A: If you have them in .env
    client_id = os.getenv("GOOGLE_OAUTH_CLIENT_ID")
    
    # Option B: If you rely on client_secret.json, we can read it dynamically
    if not client_id and os.path.exists('client_secret.json'):
        try:
            with open('client_secret.json', 'r') as f:
                data = json.load(f)
                # Usually located at installed.client_id or web.client_id
                client_id = data.get('installed', {}).get('client_id') or \
                            data.get('web', {}).get('client_id')
        except Exception as e:
            logging.error(f"Error reading client_secret.json: {e}")

    return jsonify({
        "apiKey": os.getenv("GOOGLE_API_KEY"), 
        "clientId": client_id
    })




# --- NEW: Admin Endpoint to Create System User ---
@app.route('/api/admin/create-user', methods=['POST'])
def api_create_user():
    """
    Creates user and sends welcome email.
    Only ADMINs can call this.
    """
    # 1. Security Checks
    if 'user_role' not in session:
        return jsonify({"error": "Unauthorized"}), 401
        
    if session['user_role'] != 'ADMIN':
        requester_email = session.get('user_email', '')
        if requester_email not in ALLOWED_SUPER_ADMINS:
            return jsonify({"error": "Forbidden"}), 403

    # 2. Parse Data
    data = request.json
    email = data.get('email')
    password = data.get('password')
    display_name = data.get('display_name')
    role = data.get('role', 'EMPLOYEE')

    if not email or not password or not display_name:
        return jsonify({"error": "Missing fields"}), 400

    # 3. Block regular ADMIN from creating other ADMIN accounts
    if role == 'ADMIN' and not session.get('is_super_admin', False):
        return jsonify({"error": "Only a Super Admin can create Administrator accounts."}), 403

    # 4. Route to the correct tenant database
    company_uuid = session.get('company_uuid')
    db_to_use = get_tenant_db(company_uuid)
    if db_to_use is None:
        return jsonify({"error": "Could not resolve your company's database. Are you logged in with a Company Code?"}), 400

    # 5. Create User in the tenant Database
    result = create_system_user(email, password, display_name, role, db=db_to_use)
    
    if "error" in result:
        return jsonify(result), 500

    # 6. SEND EMAIL with credentials + company UUID
    logging.info(f"Sending welcome email to {email}...")
    email_sent = send_welcome_email(
        email, display_name, password, result['role'],
        company_uuid=session.get('company_uuid')
    )
    if email_sent:
        logging.info(f"Welcome email sent to {email}")
    else:
        logging.warning(f"Failed to send email to {email}")

    return jsonify({
        "success": True, 
        "uid": result['uid'], 
        "role": result['role'], 
        "email": result['email'],
        "email_sent": email_sent
    }), 201# --- API: Upload Endpoint ---
@app.route('/api/admin/upload-knowledge', methods=['POST'])
def upload_knowledge():
    # Security Check
    if 'user_role' not in session or session['user_role'] != 'ADMIN':
        return jsonify({"error": "Unauthorized"}), 403

    files = request.files.getlist('file')
    if not files or all(f.filename == '' for f in files):
        return jsonify({"error": "No file(s) selected"}), 400

    # Resolve THIS admin's company RAG collection
    tenant_col = get_tenant_rag_collection(session.get('company_uuid'))
    if tenant_col is None:
        return jsonify({"error": "RAG not available for this workspace."}), 400

    os.makedirs("temp_uploads", exist_ok=True)

    results = []
    for file in files:
        if file.filename == '':
            continue
        filename  = secure_filename(file.filename)
        save_path = os.path.join("temp_uploads", filename)
        file.save(save_path)

        success, msg = ingest_document(save_path, filename, collection=tenant_col)
        os.remove(save_path)
        results.append({"name": filename, "success": success, "message": msg})

    all_ok = all(r["success"] for r in results)
    return jsonify({
        "success": all_ok,
        "message": f"Processed {len(results)} file(s) into your company knowledge base.",
        "results": results
    }), 200 if all_ok else 207



# --- UPDATED: Login Endpoint with MongoDB Verification ---
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    password = data.get('password')
    email = data.get('email')
    company_uuid = data.get('companyUuid')
    uid_fallback = data.get('uid')
    
    if not email:
        return jsonify({"error": "Missing email"}), 400
    
    try:
        user_doc = None
        db_to_use = None
        
        # 1. Admin Login (No Company UUID provided)
        if not company_uuid:
            # Check Master database first
            user_doc = mongo_master_db.super_admins.find_one({"email": email})
            
            # Legacy Fallback (So you can still log in during this migration!)
            if not user_doc:
                user_doc = mongo_db.users.find_one({"email": email})
                if user_doc and user_doc.get("role") not in ["ADMIN", "PLATFORM_ADMIN"]:
                    user_doc = None # Not an admin
                    
            if not user_doc:
                return jsonify({"error": "Admin account not found. If you are an Employee, please enter your Company Code."}), 401
        
        # 2. Employee Login (Company UUID provided)
        else:
            db_to_use = get_tenant_db(company_uuid)
            if db_to_use is None:
                return jsonify({"error": "Invalid Company Code. Workspace not found."}), 401
            
            user_doc = db_to_use.users.find_one({"email": email})
            if not user_doc:
                return jsonify({"error": f"User not found in {db_to_use.name}."}), 401

        # 3. Verify Password
        display_name = "User"
        
        if password:
            if not user_doc or not check_password_hash(user_doc.get('password', ''), password):
                return jsonify({"error": "Invalid email or password"}), 401
            
            raw_role = user_doc.get("role", "PUBLIC")
            # Normalize: SUPER_ADMIN is treated as ADMIN by the frontend sidebar
            role = "ADMIN" if raw_role == "SUPER_ADMIN" else raw_role
            display_name = user_doc.get("displayName", "User")
            uid = user_doc.get("uid")
            
            # KEY FIX: If this is a Super Admin from EAH_Master, auto-resolve their
            # company_uuid from their stored document so tenant DB lookups work.
            if not company_uuid and raw_role in ["SUPER_ADMIN", "ADMIN"]:
                company_uuid = user_doc.get("company_uuid")  # stored by Platform Admin during creation

        elif uid_fallback:
            uid = uid_fallback
            role = user_doc.get("role", "PUBLIC")
            display_name = user_doc.get("displayName", "User")
            uid = user_doc.get("uid")
            if not company_uuid:
                company_uuid = user_doc.get("company_uuid")
        else:
            return jsonify({"error": "Missing password"}), 400
            
        # 4. Save Multi-Tenant State to Session
        session['user_role'] = role
        session['user_email'] = email
        session['user_uid'] = uid
        session['user_name'] = display_name
        session['company_uuid'] = company_uuid  # Now properly set for Super Admins too
        # Track whether this is a company super-admin (from EAH_Master) vs a regular admin
        session['is_super_admin'] = (user_doc.get('role') in ['SUPER_ADMIN', 'ADMIN'] and not data.get('companyUuid'))
        
        return jsonify({"message": "Login successful", "role": role, "isSuperAdmin": session['is_super_admin']})


    except Exception as e:
        logging.error(f"Login error: {e}")
        return jsonify({"error": str(e)}), 500 

@app.route('/api/me', methods=['GET'])
def get_current_user():
    if 'user_role' in session:
        return jsonify({
            "isLoggedIn": True,
            "role": session.get('user_role'),
            "isSuperAdmin": session.get('is_super_admin', False),
            "email": session.get('user_email'),
            "companyUuid": session.get('company_uuid'),
            "uid": session.get('user_uid'),
            "displayName": session.get('user_name', 'User')
        }), 200
    return jsonify({"isLoggedIn": False}), 401
@app.route('/api/logout', methods=['POST'])
def logout_endpoint():
    session.clear() # This wipes user_uid, user_role, etc. from server memory
    return jsonify({"message": "Logged out"}), 200   

@app.route('/api/chat', methods=['POST'])
def chat():
    if 'user_role' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    data = request.json
    query = data.get('query')
    session_id = data.get('session_id')
    
    if not query: return jsonify({"error": "Missing query"}), 400
    
    # 1. Generate Response — resolve this user's RAG collection first
    company_uuid  = session.get('company_uuid')
    tenant_rag_col = get_tenant_rag_collection(company_uuid)

    response_text = run_general_agent_orchestrator(
        query,
        session['user_role'],
        session.get('user_email'),
        session.get('user_name', 'User'),
        tenant_rag_col=tenant_rag_col
    )
    
    # 2. Save to MongoDB (Tenant DB Persistence)
    try:
        user_uid = session.get('user_uid')
        company_uuid = session.get('company_uuid')
        db_to_use = get_tenant_db(company_uuid)
        
        if user_uid is not None and db_to_use is not None:
            timestamp = datetime.datetime.now(datetime.timezone.utc)
            
            new_msgs = [
                {"role": "user", "content": query, "timestamp": datetime.datetime.now().isoformat()},
                {"role": "bot", "content": response_text, "timestamp": datetime.datetime.now().isoformat()}
            ]
            
            if session_id:
                db_to_use.chat_sessions.update_one(
                    {"session_id": session_id},
                    {
                        "$push": {"messages": {"$each": new_msgs}},
                        "$set": {"updated_at": timestamp}
                    }
                )
            else:
                session_id = str(uuid.uuid4())
                title = " ".join(query.split()[:5])
                db_to_use.chat_sessions.insert_one({
                    "session_id": session_id,
                    "user_id": user_uid,
                    "title": title,
                    "created_at": timestamp,
                    "updated_at": timestamp,
                    "messages": new_msgs
                })



                logging.info(f"Chat session saved to tenant DB: {db_to_use.name}")
        else:
            logging.warning(f"Chat NOT saved: user_uid={user_uid}, company_uuid={company_uuid}, db={db_to_use}")

    except Exception as e:
        logging.error(f"DB Save Error: {e}")
    
    return jsonify({
        "query": query, 
        "response": response_text, 
        "session_id": session_id
    })



# --- CHAT HISTORY ENDPOINTS ---

@app.route('/api/chat/history', methods=['GET'])
def get_chat_history():
    if 'user_uid' not in session:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        db_to_use = get_tenant_db(session.get('company_uuid'))
        if db_to_use is None:
            return jsonify({"error": "No database configured for this workspace."}), 400
            
        docs = db_to_use.chat_sessions.find({"user_id": session['user_uid']}).sort("updated_at", pymongo.DESCENDING)
        
        history = []
        for doc in docs:
            history.append({
                "id": doc.get('session_id'),
                "title": doc.get('title', 'New Chat'),
                "date": doc.get('updated_at'),
                "type": doc.get('type', 'chat') # <--- NEW: Send the type
            })



            
        return jsonify(history)
    except Exception as e:
        logging.error(f"Fetch History Error: {e}")
        return jsonify({"error": str(e)}), 500
    
@app.route('/api/chat/session/<session_id>', methods=['GET'])
def get_chat_session(session_id):
    if 'user_uid' not in session: return jsonify({"error": "Unauthorized"}), 401

    try:
        db_to_use = get_tenant_db(session.get('company_uuid'))
        if db_to_use is None: return jsonify({"error": "No workspace DB"}), 400
        
        doc = db_to_use.chat_sessions.find_one({"session_id": session_id})
        
        if not doc:
            return jsonify({"error": "Session not found"}), 404
            
        # Security check: Ensure this session belongs to the logged-in user
        if doc.get('user_id') != session['user_uid']:
            return jsonify({"error": "Forbidden"}), 403
            
        doc.pop('_id', None)
        return jsonify(doc) # Returns { messages: [...], title: ... }
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat/session/<session_id>', methods=['DELETE'])
def delete_chat_session(session_id):
    if 'user_uid' not in session: return jsonify({"error": "Unauthorized"}), 401
    try:
        db_to_use = get_tenant_db(session.get('company_uuid'))
        if db_to_use is None: return jsonify({"error": "No database"}), 400
        
        result = db_to_use.chat_sessions.delete_one({"session_id": session_id})
        return jsonify({"success": True, "deleted": result.deleted_count})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- NEW ANALYTICS ENDPOINTS ---

@app.route('/api/analytics/analyze', methods=['POST'])
def analytics_analyze():
    if 'user_role' not in session: return jsonify({"error": "Not logged in"}), 401
    
    data = request.json
    query = data.get('query')
    use_internal = data.get('use_internal_data', False)
    sql_query = data.get('sql_query')
    user_email = session.get('user_email') or DEFAULT_USER_EMAIL
    user_uid = session.get('user_uid') # Need this to save session

    # 1. Run the existing analysis logic
    result = run_analytics_agent_advanced(query, user_email, use_internal_data=use_internal, custom_sql=sql_query)
    
    if "error" in result:
        return jsonify(result), 500

    # 2. AUTO-SAVE: Save this report as a Chat Session
    try:
        if user_uid:
            # Construct the "Bot Message" using Markdown
            # We embed the graph as a Markdown Image so the Chat UI can render it
            markdown_content = f"{result['summary']}\n\n"
            if result.get('graph_url'):
                markdown_content += f"![Generated Graph]({result['graph_url']})\n\n"
            if result.get('raw_data_1'):
                # Pass it as normal markdown, no slicing length limit
                markdown_content += f"**Source Data Preview:**\n\n{str(result['raw_data_1'])}\n"
            timestamp = datetime.datetime.now(datetime.timezone.utc)
            
            new_msgs = [
                {"role": "user", "content": f"Run analysis: {query}", "timestamp": datetime.datetime.now().isoformat()},
                {"role": "bot", "content": markdown_content, "timestamp": datetime.datetime.now().isoformat()}
            ]
            
            # Create Session with type='analytics' in the Tenant DB
            db_to_use = get_tenant_db(session.get('company_uuid'))
            if db_to_use is not None:
                session_id = str(uuid.uuid4())
                db_to_use.chat_sessions.insert_one({
                    "session_id": session_id,
                    "user_id": user_uid,
                    "title": f"📊 {query[:40]}...",
                    "created_at": timestamp,
                    "updated_at": timestamp,
                    "messages": new_msgs,
                    "type": "analytics"
                })



                result['saved_session_id'] = session_id
                logging.info(f"Analytics session saved to tenant DB: {db_to_use.name}")
            else:
                logging.warning(f"Analytics NOT saved: no tenant DB for company_uuid={session.get('company_uuid')}")

    except Exception as e:
        logging.error(f"Failed to auto-save analytics session: {e}")
        # Don't fail the request, just log it

    return jsonify(result)

@app.route('/api/analytics/export', methods=['POST'])
def analytics_export():
    if 'user_role' not in session: return jsonify({"error": "Not logged in"}), 401
    
    data = request.json
    export_type = data.get('export_type')
    content = data.get('content')
    user_email = session.get('user_email') or DEFAULT_USER_EMAIL
    
    link = ""
    if export_type == 'docs':
        link = run_worker_agent_export_docs(content, "Analytics Export", user_email)
    elif export_type == 'sheets':
        link = run_worker_agent_export_sheets(content, "Analytics Data", user_email)
    
    return jsonify({"link": link})

# --- NEW: Company Dashboard Stats ---
@app.route('/api/dashboard/stats', methods=['GET'])
def get_dashboard_stats():
    if 'user_role' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        # Fetch raw documents from this tenant's own ChromaDB collection
        tenant_col = get_tenant_rag_collection(session.get('company_uuid'))
        if tenant_col is None:
            return jsonify({"error": "RAG collection not available for this workspace."}), 400
            
        results = tenant_col.get(limit=15)
        documents = results.get('documents', [])
        
        if not documents:
            # Fallback placeholder data if nothing has been uploaded yet
            return jsonify({
                "kpis": [
                    {"title": "Total Revenue", "value": "$0.00", "trend": "0%", "isPositive": True},
                    {"title": "Active Projects", "value": "0", "trend": "0%", "isPositive": True},
                    {"title": "Knowledge Assets", "value": "0", "trend": "0%", "isPositive": True}
                ],
                "revenueTrends": [
                    {"month": "Jan", "revenue": 0, "expenses": 0},
                    {"month": "Feb", "revenue": 0, "expenses": 0}
                ],
                "categoryDistribution": [{"name": "Awaiting Data", "value": 100}]
            })



            
        context_preview = " ".join(documents)[:15000] # Limit tokens
        
        # 2. Instruct Gemini to extract statistical JSON
        prompt = (
            "You are an expert data analyst. Based on the provided company knowledge base context, "
            "extract and synthesize data to populate a real-time company dashboard. "
            "If exact numbers are missing, intelligently estimate them based on the context to create a realistic demonstration.\n\n"
            "You MUST output ONLY a valid JSON object with the exact following structural keys:\n"
            "{\n"
            "  \"kpis\": [{ \"title\": \"String\", \"value\": \"String With Units\", \"trend\": \"String (+20% or -5%)\", \"isPositive\": true/false }],\n"
            "  \"revenueTrends\": [{ \"month\": \"Jan\", \"revenue\": 100000, \"expenses\": 80000 }],\n"
            "  \"categoryDistribution\": [{ \"name\": \"Category Name\", \"value\": Number }]\n"
            "}\n\n"
            "Ensure the output is 100% valid JSON, nothing else.\n"
            f"Context:\n{context_preview}"
        )
        
        response = genai_client.models.generate_content(
            model='gemini-3-flash-preview',
            contents=prompt,
        )
        
        data = extract_json(response.text)
        if not data:
             return jsonify({"error": "Failed to parse AI analytics"}), 500
             
        return jsonify(data)
        
    except Exception as e:
        logging.error(f"Dashboard Stats Error: {e}")
        return jsonify({"error": str(e)}), 500


# --- NEW: Get All Users (Admin Only) ---
@app.route('/api/admin/users', methods=['GET'])
def get_all_users():
    if session.get('user_role') != 'ADMIN':
        return jsonify({"error": "Unauthorized"}), 403

    try:
        db_to_use = get_tenant_db(session.get('company_uuid'))
        if db_to_use is None: return jsonify({"error": "No database"}), 400
        
        # Fetch all users from MongoDB
        docs = db_to_use.users.find()
        
        users_list = []
        for data in docs:
            # Clean up data for frontend
            users_list.append({
                "uid": data.get('uid'),
                "email": data.get('email'),
                "display_name": data.get('displayName', 'Unknown'),
                "role": data.get('role', 'EMPLOYEE'),
                "created_at": data.get('createdAt')
            })



            
        return jsonify(users_list)
    except Exception as e:
        logging.error(f"Error fetching users: {e}")
        return jsonify({"error": str(e)}), 500

# --- NEW: Delete User (Admin Only) ---
@app.route('/api/admin/users/<uid>', methods=['DELETE'])
def delete_system_user_endpoint(uid):
    if session.get('user_role') != 'ADMIN':
        return jsonify({"error": "Unauthorized"}), 403

    # Prevent Admin from deleting themselves
    if uid == session.get('user_uid'):
        return jsonify({"error": "You cannot delete your own account."}), 400

    try:
        db_to_use = get_tenant_db(session.get('company_uuid'))
        if db_to_use is None: return jsonify({"error": "No database"}), 400
        
        # 2. Delete from MongoDB (Profile Data)
        db_to_use.users.delete_one({"uid": uid})
        
        # 3. Optional: Delete their Chat History to clean up
        db_to_use.chat_sessions.delete_many({"user_id": uid})

        logging.info(f"Successfully deleted user {uid} and their data.")
        return jsonify({"success": True})

    except Exception as e:
        logging.error(f"Delete User Error: {e}")
        return jsonify({"error": str(e)}), 500

# --- NEW: Public Brand Collaboration Form ---
@app.route('/api/collab/submit', methods=['POST'])
def submit_brand_collaboration():
    """
    Public endpoint for external users submitting brand collaboration proposals.
    Constructs the schema with empty AI analysis fields for future processing.
    """
    try:
        data = request.json
        # The frontend must now pass 'targetCompanyUuid' since we are multi-tenant
        company_uuid = data.get("targetCompanyUuid")
        db_to_use = get_tenant_db(company_uuid)
        
        if db_to_use is None:
            return jsonify({"error": "Target company database not found or invalid UUID."}), 500
        brand_name = data.get("brandName", "Unknown Brand")
        
        # 1. Base Document Shell
        collab_doc = {
            "proposalId": str(uuid.uuid4()),
            "status": "ANALYZED",
            "submittedAt": datetime.datetime.now(datetime.timezone.utc),
            "brandName": brand_name,
            "website": data.get("website", ""),
            "industry": data.get("industry", ""),
            "offer": {
                "payment": data.get("offer", {}).get("payment"),
                "deliverables": data.get("offer", {}).get("deliverables", ""),
                "timeline": data.get("offer", {}).get("timeline", 0)
            },
            "campaign": {
                "platform": data.get("campaign", {}).get("platform", ""),
                "targetAudience": data.get("campaign", {}).get("targetAudience", "")
            }
        }
        
        # 2. Trigger Collaborator Agent (Google Dorking on Reddit and Socials)
        prompt = (
            f"You are an expert Corporate Investigator and Collaborator Agent. "
            f"A brand named '{brand_name}' ({data.get('website', '')}) wants to collaborate. "
            f"Execution Steps:\n"
            f"1. Search Google to discover the brand's official social media profiles (Instagram, Twitter, TikTok, LinkedIn, etc.) and extract their REAL follower counts.\n"
            f"2. Search Google specifically for Reddit sentiment using: site:reddit.com \"{brand_name}\" controversy OR negative OR review.\n"
            f"3. Based on your live search data, realistically calculate their total `followers`, `engagementRate`, and `trafficEstimate`.\n"
            f"4. Analyze the Reddit community sentiment to uncover any red flags or trust issues.\n"
            f"5. Evaluate their offer: '{data.get('offer', {}).get('deliverables', '')}'.\n\n"
            f"You MUST output your exhaustive analysis strictly as a valid JSON object matching the exact schema below! Do not output markdown code blocks. Just the raw JSON. NEVER use hardcoded structural examples—output the REAL metrics you found during your live search.\n"
            "{\n"
            "  \"insights\": {\n"
            "    \"followers\": [Number: Total real followers found across platforms],\n"
            "    \"engagementRate\": [Number: Calculated/Estimated Engagement Rate %],\n"
            "    \"trafficEstimate\": [Number: Estimated Web Traffic],\n"
            "    \"brandSize\": \"[String: e.g. Micro, Mid-Market, Enterprise]\",\n"
            "    \"sentimentScore\": [Number: -1.0 (negative) to 1.0 (positive)],\n"
            "    \"controversyFlags\": [[\"Flag 1\", \"Flag 2\"...], // Array of Strings found precisely from Reddit search results],\n"
            "    \"trustScore\": [Number: 0 to 100]\n"
            "  },\n"
            "  \"aiAnalysis\": {\n"
            "    \"effortScore\": [Number: 1-10],\n"
            "    \"growthPotential\": [Number: 1-10],\n"
            "    \"audienceMatch\": [Number: 1-10],\n"
            "    \"riskScore\": [Number: 1-10],\n"
            "    \"notes\": \"[String: Detailed markdown note explicitly summarizing your findings from the social searches and Reddit dorking]\"\n"
            "  }\n"
            "}"
        )

        try:
            from google.genai import types
            response = genai_client.models.generate_content(
                model='gemini-3-flash-preview',
                contents=prompt,
                config=types.GenerateContentConfig(
                    tools=[{"google_search": {}}]
                )
            )
            ai_data = extract_json(response.text)
        except Exception as ai_err:
            logging.error(f"Collaborator Agent AI Error: {ai_err}")
            # Fallback if Gemini/Grounding fails
            ai_data = None

        # 3. Merge AI findings or use fallbacks
        if ai_data and "insights" in ai_data and "aiAnalysis" in ai_data:
            collab_doc["insights"] = ai_data["insights"]
            collab_doc["aiAnalysis"] = ai_data["aiAnalysis"]
        else:
            collab_doc["status"] = "PENDING_AI_ANALYSIS"
            collab_doc["insights"] = {
                "followers": None, "engagementRate": None, "trafficEstimate": None,
                "brandSize": None, "sentimentScore": None, "controversyFlags": [], "trustScore": None 
            }
            collab_doc["aiAnalysis"] = {
                "effortScore": None, "growthPotential": None, "audienceMatch": None,
                "riskScore": None, "notes": "AI Agent failed to parse sentiment."
            }
        
        # 4. Insert securely into the target company's true active collection
        db_to_use.brand_collaborations.insert_one(collab_doc)
        logging.info(f"New Brand Collaboration processed and submitted to {db_to_use.name}: {brand_name}")
        
        return jsonify({"success": True, "proposalId": collab_doc["proposalId"]}), 201

    except Exception as e:
        logging.error(f"Brand Collab Submit Error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/collab/list', methods=['GET'])
def get_collaboration_requests():
    """Returns all collaboration requests for the current tenant company."""
    if session.get('user_role') not in ['ADMIN', 'SUPER_ADMIN']:
        return jsonify({"error": "Unauthorized"}), 403
        
    try:
        db_to_use = get_tenant_db(session.get('company_uuid'))
        if db_to_use is None: return jsonify({"error": "No database"}), 400
        
        proposals = list(db_to_use.brand_collaborations.find({}, {"_id": 0}))
        # Sort by submittedAt descending
        proposals.sort(key=lambda x: x.get('submittedAt', datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)), reverse=True)
        return jsonify(proposals)
    except Exception as e:
        logging.error(f"Error fetching collaborations: {e}")
        return jsonify({"error": str(e)}), 500




# ─── PLATFORM ADMIN ONLY ENDPOINTS ───────────────────────────────────────────

@app.route('/api/platform/companies', methods=['GET'])
def platform_list_companies():
    """Returns all companies with their admin details and user counts."""
    if session.get('user_role') != 'PLATFORM_ADMIN':
        return jsonify({"error": "Unauthorized"}), 403
    try:
        companies = list(mongo_master_db.companies.find({}, {"_id": 0}))
        result = []
        for company in companies:
            uuid_val = company.get("company_uuid")
            db_name  = company.get("company_db_name")

            # Get the super admin for this company
            admin = mongo_master_db.super_admins.find_one(
                {"company_uuid": uuid_val}, {"_id": 0, "password": 0}
            )

            # Count users in the tenant DB
            user_count = 0
            try:
                tenant_db  = mongo_client[db_name]
                user_count = tenant_db.users.count_documents({})
                # Subtract the seed/init document
                if user_count > 0:
                    user_count -= 1
            except Exception:
                pass

            result.append({
                "companyName":    company.get("company_name"),
                "companyUuid":    uuid_val,
                "companyDbName":  db_name,
                "createdAt":      company.get("createdAt"),
                "userCount":      user_count,
                "admin": {
                    "email":       admin.get("email")       if admin else "N/A",
                    "displayName": admin.get("displayName") if admin else "N/A",
                    "isActive":    admin.get("isActive", True) if admin else False,
                    "uid":         admin.get("uid")         if admin else None,
                }
            })
        return jsonify(result)
    except Exception as e:
        logging.error(f"Platform List Companies Error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/platform/admin/toggle/<uid>', methods=['PATCH'])
def platform_toggle_admin_status(uid):
    """Toggle a super admin's isActive status."""
    if session.get('user_role') != 'PLATFORM_ADMIN':
        return jsonify({"error": "Unauthorized"}), 403
    try:
        admin = mongo_master_db.super_admins.find_one({"uid": uid})
        if not admin:
            return jsonify({"error": "Admin not found"}), 404
        new_status = not admin.get("isActive", True)
        mongo_master_db.super_admins.update_one(
            {"uid": uid}, {"$set": {"isActive": new_status}}
        )
        return jsonify({"success": True, "isActive": new_status})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/platform/admin/<uid>', methods=['DELETE'])
def platform_delete_admin(uid):
    """Delete a super admin and their company record from EAH_Master."""
    if session.get('user_role') != 'PLATFORM_ADMIN':
        return jsonify({"error": "Unauthorized"}), 403
    try:
        admin = mongo_master_db.super_admins.find_one({"uid": uid})
        if not admin:
            return jsonify({"error": "Admin not found"}), 404

        # Remove the admin
        mongo_master_db.super_admins.delete_one({"uid": uid})

        # Also remove the company registry entry (keeps tenant DB intact for safety)
        mongo_master_db.companies.delete_one({"company_uuid": admin.get("company_uuid")})

        logging.info(f"Platform Admin deleted company admin {uid}")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500






@app.route('/api/collab/compare', methods=['POST'])
def compare_brands():
    if session.get('user_role') not in ['ADMIN', 'SUPER_ADMIN']:
        return jsonify({"error": "Unauthorized"}), 403
        
    data = request.json
    id_a = data.get('proposalId_A')
    id_b = data.get('proposalId_B')
    
    if not id_a or not id_b:
        return jsonify({"error": "Missing proposal IDs"}), 400
        
    db_to_use = get_tenant_db(session.get('company_uuid'))
    if db_to_use is None: return jsonify({"error": "No database"}), 400
        
    doc_a = db_to_use.brand_collaborations.find_one({"proposalId": id_a})
    doc_b = db_to_use.brand_collaborations.find_one({"proposalId": id_b})
    
    if not doc_a or not doc_b:
        return jsonify({"error": "One or both proposals not found."}), 404

    # --- MATH ENGINE ---
    
    def parse_num(val):
        if isinstance(val, (int, float)): return val
        if not val: return 0
        try:
            import re
            return float(re.sub(r'[^\d.]', '', str(val)))
        except: return 0

    # Extract Money (Payment)
    Payment_A = parse_num(doc_a.get('offer', {}).get('payment', 0))
    Payment_B = parse_num(doc_b.get('offer', {}).get('payment', 0))
    
    # Growth Vars
    Followers_A = parse_num(doc_a.get('insights', {}).get('followers', 0))
    Followers_B = parse_num(doc_b.get('insights', {}).get('followers', 0))
    Eng_A       = parse_num(doc_a.get('insights', {}).get('engagementRate', 0))
    Eng_B       = parse_num(doc_b.get('insights', {}).get('engagementRate', 0))
    
    # Parse BrandSize into Score (1=Micro, 2=Mid, 3=Enterprise)
    def get_brand_size(doc):
        s = str(doc.get('insights', {}).get('brandSize', '')).lower()
        if 'enter' in s or 'large' in s: return 3
        if 'mid' in s: return 2
        return 1
    BrandSizeScore_A = get_brand_size(doc_a)
    BrandSizeScore_B = get_brand_size(doc_b)

    # Risk Maps
    paymentRiskMap = {"advance": 10, "50-50": 40, "after": 80}
    controversyMap = {"none": 0, "minor": 40, "major": 90}
    
    def get_payment_risk(doc):
        # Infer from prompt or assume
        return paymentRiskMap["50-50"] # Defaulting for now if not structured
        
    def get_controversy(doc):
        flags = doc.get('insights', {}).get('controversyFlags', [])
        if not flags or len(flags) == 0: return controversyMap["none"]
        if len(flags) > 2: return controversyMap["major"]
        return controversyMap["minor"]

    # --- Calculations ---
    
    # 1. MONEY
    total_payment = Payment_A + Payment_B
    Money_A = (Payment_A / total_payment) * 100 if total_payment > 0 else 50
    Money_B = (Payment_B / total_payment) * 100 if total_payment > 0 else 50
    
    # 2. GROWTH
    GrowthRaw_A = (0.5 * Followers_A) + (0.3 * (Eng_A * 1000)) + (0.2 * BrandSizeScore_A)
    GrowthRaw_B = (0.5 * Followers_B) + (0.3 * (Eng_B * 1000)) + (0.2 * BrandSizeScore_B)
    total_growth = GrowthRaw_A + GrowthRaw_B
    Growth_A = (GrowthRaw_A / total_growth) * 100 if total_growth > 0 else 50
    Growth_B = (GrowthRaw_B / total_growth) * 100 if total_growth > 0 else 50

    # 3. FIT
    PlatformMatch_A = 40 if doc_a.get('campaign', {}).get('platform', '') else 10
    PlatformMatch_B = 40 if doc_b.get('campaign', {}).get('platform', '') else 10
    AudienceMatch_A = parse_num(doc_a.get('aiAnalysis', {}).get('audienceMatch', 5))
    AudienceMatch_B = parse_num(doc_b.get('aiAnalysis', {}).get('audienceMatch', 5))
    NicheScore_A    = 5 # Default
    NicheScore_B    = 5 # Default
    FitRaw_A = PlatformMatch_A + (0.4 * AudienceMatch_A) + (0.2 * (NicheScore_A * 10))
    FitRaw_B = PlatformMatch_B + (0.4 * AudienceMatch_B) + (0.2 * (NicheScore_B * 10))
    total_fit = FitRaw_A + FitRaw_B
    Fit_A = (FitRaw_A / total_fit) * 100 if total_fit > 0 else 50
    Fit_B = (FitRaw_B / total_fit) * 100 if total_fit > 0 else 50

    # 4. BRAND VALUE
    Sent_A = parse_num(doc_a.get('insights', {}).get('sentimentScore', 0.5))
    Sent_B = parse_num(doc_b.get('insights', {}).get('sentimentScore', 0.5))
    SentimentScore_A = (Sent_A + 1) * 50
    SentimentScore_B = (Sent_B + 1) * 50
    
    TrustScore_A = parse_num(doc_a.get('insights', {}).get('trustScore', 50))
    TrustScore_B = parse_num(doc_b.get('insights', {}).get('trustScore', 50))
    
    BrandValueRaw_A = (0.5 * TrustScore_A) + (0.3 * SentimentScore_A) + (0.2 * BrandSizeScore_A)
    BrandValueRaw_B = (0.5 * TrustScore_B) + (0.3 * SentimentScore_B) + (0.2 * BrandSizeScore_B)
    total_bv = BrandValueRaw_A + BrandValueRaw_B
    BrandValue_A = (BrandValueRaw_A / total_bv) * 100 if total_bv > 0 else 50
    BrandValue_B = (BrandValueRaw_B / total_bv) * 100 if total_bv > 0 else 50

    # 5. RISK
    RiskRaw_A = (0.3 * get_payment_risk(doc_a)) + (0.2 * 50) + (0.3 * get_controversy(doc_a)) + (0.2 * 50)
    RiskRaw_B = (0.3 * get_payment_risk(doc_b)) + (0.2 * 50) + (0.3 * get_controversy(doc_b)) + (0.2 * 50)
    Safe_A = 100 - min(RiskRaw_A, 100)
    Safe_B = 100 - min(RiskRaw_B, 100)
    total_safe = Safe_A + Safe_B
    Risk_A = (Safe_A / total_safe) * 100 if total_safe > 0 else 50
    Risk_B = (Safe_B / total_safe) * 100 if total_safe > 0 else 50

    # FINAL
    Final_A = (0.35 * Money_A) + (0.25 * Growth_A) + (0.20 * Fit_A) + (0.10 * BrandValue_A) + (0.10 * Risk_A)
    Final_B = (0.35 * Money_B) + (0.25 * Growth_B) + (0.20 * Fit_B) + (0.10 * BrandValue_B) + (0.10 * Risk_B)

    # Generate AI Verdict using RAG context
    rag_col = get_tenant_rag_collection(session.get('company_uuid'))
    rag_context = ""
    if rag_col:
        try:
            results = rag_col.query(query_texts=["ideal target audience brand values collaboration"], n_results=3)
            rag_context = "\n".join(results['documents'][0])
        except Exception: pass

    verdict_prompt = f"""
    You are an AI Collaborator Agent deciding between two brand partnerships.
    Brand A: {doc_a['brandName']} (Final Score: {Final_A:.1f})
    Brand B: {doc_b['brandName']} (Final Score: {Final_B:.1f})
    Your Company's RAG Context (Target Audience/Values): {rag_context}
    
    Based on the scores and the context of our company, provide a 3-paragraph verdict concluding exactly which brand we should choose. Write in a decisive, analytical corporate tone. Use bold text to emphasize the final choice.
    """
    
    try:
        from google.genai import types
        verdict = genai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=verdict_prompt
        ).text
    except:
        verdict = "Verdict generation failed."

    return jsonify({
        "success": True,
        "metrics": {
            "money": [round(Money_A, 1), round(Money_B, 1)],
            "growth": [round(Growth_A, 1), round(Growth_B, 1)],
            "fit": [round(Fit_A, 1), round(Fit_B, 1)],
            "brandValue": [round(BrandValue_A, 1), round(BrandValue_B, 1)],
            "safeRisk": [round(Risk_A, 1), round(Risk_B, 1)],
            "final": [round(Final_A, 1), round(Final_B, 1)]
        },
        "brands": [doc_a['brandName'], doc_b['brandName']],
        "verdict": verdict
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)
