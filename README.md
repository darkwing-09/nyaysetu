# NyayaSetu
AI-powered legal platform containing Complaint Filing, FIR Generation (BNS), Offline RAG Knowledge Base, and a curated legal professional marketplace.

## Project Structure
- `/nyaysetu-backend` - FastAPI Python Backend 
   - PostgreSQL (asyncpg)
   - OpenAI Integration
   - FAISS offline vector storage (Retrieval-Augmented Generation)
   - EasyOCR Text Extraction
   - Whisper Base model integration (Experimental - Currently Disabled)

- `/nyaysetu-app` - React Native (Expo) Android App

## Quick Setup (Backend)
1. `cd /nyaysetu-backend`
2. `python3 -m venv venv`
3. `source venv/bin/activate`
4. `pip install -r requirements.txt`
5. Copy `.env.example` -> `.env` and configure it
6. Run server: `uvicorn app.main:app --host 0.0.0.0 --port 8000`

## Quick Setup (Android App)
1. `cd /nyaysetu-app`
2. `npm install`
3. Adjust `API_URL` under `app/index.tsx`
4. Start dev server: `npm run android` veya `npx expo start`
5. Generate APK: `eas build -p android --profile preview` (Requires EAS CLI Setup)

## Status
- **Phase 1:** Core Authentication, DB Models, Manual complaint routing, basic mocked endpoints -> **COMPLETED**
- **Phase 2:** Live OpenAI Integration, FAISS/RAG deployment for Offline Search, App Drawer System Upgrade -> **COMPLETED**
- **Phase 3:** Advanced inputs (OCR image extractions pipeline merged successfully. Voice experimental pipeline stabilized & temporarily disabled) -> **COMPLETED**
