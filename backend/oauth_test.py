import os
import datetime
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

# --- CONFIGURATION ---
# 1. The Scopes we need (Docs + Drive access)
SCOPES = [
    'https://www.googleapis.com/auth/documents',
    'https://www.googleapis.com/auth/drive.file' 
    # 'drive.file' means "only files created by this app" (safer/cleaner)
]

# 2. File Paths
CLIENT_SECRET_FILE = 'D:\\Kaggle Project\\backend\\client_secret.json'
TOKEN_FILE = 'token.json' # This will be created automatically after you log in

def get_user_credentials():
    creds = None
    # A. Check if we already have a saved login token
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    
    # B. If no valid token, let's log in!
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # This triggers the "Login with Google" popup
            flow = InstalledAppFlow.from_client_secrets_file(
                CLIENT_SECRET_FILE, SCOPES)
            
            # IMPORTANT: We use port 3000 because you registered http://localhost:3000
            creds = flow.run_local_server(port=3000)
            
        # Save the credentials for next time so you don't have to log in every run
        with open(TOKEN_FILE, 'w') as token:
            token.write(creds.to_json())
            
    return creds

def create_personal_doc():
    print("🚀 Starting OAuth 2.0 Flow...")
    
    # 1. Get Authenticated User Credentials
    try:
        creds = get_user_credentials()
    except Exception as e:
        print(f"❌ Authentication Failed: {e}")
        print("Tip: Did you rename your JSON file to 'client_secret.json'?")
        return

    # 2. Build the Service (acting as YOU, not a robot)
    service = build('docs', 'v1', credentials=creds)

    # 3. Create the Document
    title = f"My Personal OAuth Report - {datetime.datetime.now().strftime('%H:%M')}"
    body = {'title': title}
    
    print(f"📄 Creating doc '{title}' in YOUR Google Drive...")
    doc = service.documents().create(body=body).execute()
    
    doc_id = doc.get('documentId')
    print(f"✅ SUCCESS! Created Doc ID: {doc_id}")
    print(f"🔗 Link: https://docs.google.com/document/d/{doc_id}/edit")

if __name__ == '__main__':
    create_personal_doc()