# Dress-Code

ML-powered wardrobe organizer focused on Windows 11/10. Users upload a single piece of clothing, the app removes the background, extracts colors/styles, and lets you tag category and brand for easy search. Future work: train with DeepFashion + ResNet to auto-categorize more precisely and add mobile-first polish (including iOS).

## Architecture diagram (text)
```
User (web/mobile)
  -> Vite/React SPA (uploads image + metadata, calls API with Firebase ID token)
    -> FastAPI (background removal + CLIP/ResNet classification)
      -> rembg (U^2-Net) -> background-removed PNG
      -> torchvision ResNet50 -> 2048-dim embedding
      -> OpenAI CLIP -> type/style/season labels + text embeddings
      -> OpenCV/Pillow -> dominant colors
      -> AWS S3 -> original + processed image storage
      -> PostgreSQL + pgvector -> WardrobeItem records (type, brand, colors, styles, seasons, embeddings)
        -> Semantic search (vector cosine distance) and filters
    -> Firebase Authentication (ID tokens verified by backend)
```

## Tech stack
- Frontend: React + Vite
- Backend: FastAPI + SQLAlchemy + psycopg3
- ML: rembg, torchvision ResNet50, OpenAI CLIP, Pillow (color extraction)
- Vector DB: PostgreSQL + pgvector
- Storage: AWS S3 (works with compatible providers)
- Auth: Firebase
- Tested path: Windows 11 + WSL Ubuntu (no Docker)

## Future features
1. Use ResNet + DeepFashion dataset to enrich category/style predictions.
2. Mobile UX improvements (including iOS Safari/Chrome).

---

## 2. Prerequisites (Windows 11)
- **Windows 11/10** with admin rights.
- **Python 3.11+** (add to PATH during install).
- **Node.js 20+** (comes with npm).
- **Git** (for cloning).
- **Visual Studio Code** (recommended) with Python + ESLint extensions.
- **WSL 2 + Ubuntu** for PostgreSQL/pgvector (no Docker required).
- **AWS account** (for S3) or S3-compatible storage.
- **Firebase project** (for authentication).

## 3. WSL Ubuntu + PostgreSQL + pgvector (No Docker)
Run these in **Ubuntu (WSL)**.

```bash
# Update packages
sudo apt update && sudo apt upgrade -y

# Install PostgreSQL and dev headers
sudo apt install -y postgresql postgresql-contrib libpq-dev build-essential

# Install pgvector extension
sudo apt install -y postgresql-16-pgvector  # adjust version if apt prompts

# Start Postgres and set password (example: postgres / postgres)
sudo service postgresql start
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'postgres';"
sudo -u postgres psql -c "CREATE DATABASE wardrobe;"
sudo -u postgres psql -d wardrobe -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

> If you run FastAPI on Windows and Postgres in WSL, keep the default `localhost` host—Windows resolves to WSL automatically. If you change ports, update `DATABASE_URL`.

## 4. Firebase Authentication Setup
1. In [Firebase Console](https://console.firebase.google.com/) create a project.
2. Add a Web app, copy the Firebase config for the frontend.
3. Enable **Email/Password** (and any other) sign-in methods in **Authentication → Sign-in method**.
4. Create a service account: **Project Settings → Service Accounts → Generate new private key**. Save the JSON somewhere safe (e.g., `C:\secrets\firebase_service_account.json`) and point `FIREBASE_SERVICE_ACCOUNT_JSON` to it.
5. In production, restrict API keys and rotate secrets as needed.

## 5. AWS S3 Setup (Click-by-click)
1. Sign in to the AWS Console → **S3**.
2. **Create bucket**:
   - Name: `your-wardrobe-bucket`
   - Region: pick closest (e.g., `us-east-1`)
   - Block Public Access: keep ON, then add a bucket policy for read if you need public images.
3. **Permissions → Bucket policy**: allow `s3:GetObject` for `arn:aws:s3:::your-wardrobe-bucket/*` if you want public reads.
4. **Create IAM user** with programmatic access:
   - Add inline policy: `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` on your bucket.
5. Copy **Access key ID** and **Secret access key** into your `.env`.
6. If using an S3-compatible provider, set `AWS_REGION` appropriately and keep the same keys/endpoint (default client works for AWS endpoints).

## 6. Backend Setup (FastAPI, psycopg3) — cmd
In **Windows CMD or PowerShell** (run inside the repo root):
```cmd
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install --upgrade pip
pip install -r ..\requirements.txt
```

Create `backend\.env` (or copy `.env.example`) and set:
```
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/wardrobe
AWS_REGION=us-east-1
AWS_S3_BUCKET=your-bucket
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
FIREBASE_SERVICE_ACCOUNT_JSON=C:\path\to\firebase_service_account.json
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Run the API:
```cmd
cd backend
.venv\Scripts\activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## 7. App Setup (React + Vite) — cmd
In **Windows CMD**:
```cmd
cd frontend
copy .env.example .env
:: edit .env if your API port/host differ
npm install
npm run dev -- --host --port 5173
```
Vite will print a localhost URL. Open it in your browser on Windows.

## 9. Running Everything — cmd
1. Start PostgreSQL in WSL (`sudo service postgresql start`).
2. Start FastAPI in Windows CMD (`uvicorn main:app --reload --port 8000`).
3. Start Vite in another CMD (`npm run dev -- --host --port 5173`).
4. Sign in on the frontend (Firebase) and upload one clothing image. The backend:
   - Removes background (rembg),
   - Classifies category/style/season (CLIP + ResNet),
   - Extracts colors,
   - Stores original + processed images to S3,
   - Saves metadata + embedding to Postgres/pgvector.

## 10. ML Models and Weights (Downloads)
- First run automatically downloads:
  - `openai/clip-vit-base-patch32` (via `transformers`),
  - ResNet50 weights (via `torchvision`),
  - rembg U^2-Net background removal weights.
- Windows note: the first download can be slow; keep the terminal open. Models are cached under your user profile (`%USERPROFILE%/.cache`).
- Optional: set `TORCH_HOME` to redirect cache if disk space is limited.

## 11. Usage Guide
- **Upload via API (example)**:
  ```bash
  curl -X POST http://localhost:8000/items ^
    -H "Authorization: Bearer <firebase_id_token>" ^
    -F "image=@C:/path/to/dress.png" ^
    -F "brand=uniqlo" ^
    -F "category=dress" ^
    -F "color_tags=blue,white" ^
    -F "style_tags=casual" ^
    -F "season_tags=summer"
  ```
  Response contains S3 URLs, colors, styles, seasons, brand, and type.

- **Search**:
  ```
  GET /search?brand=uniqlo&color=blue&q=summer%20dress
  Authorization: Bearer <firebase_id_token>
  ```

- **Delete**:
  ```
  DELETE /items/{item_id}
  Authorization: Bearer <firebase_id_token>
  ```

## 12. Troubleshooting (Windows/WSL/AWS)
- **`vector` extension missing**: run `CREATE EXTENSION vector;` inside the `wardrobe` DB (WSL psql).
- **Cannot reach Postgres from Windows**: ensure `localhost` resolves to WSL; otherwise edit `DATABASE_URL` to `127.0.0.1` and confirm Postgres is listening on IPv4 (`/etc/postgresql/<version>/main/postgresql.conf`).
- **CUDA/GPU errors**: set `CUDA_VISIBLE_DEVICES=` to force CPU. Torch falls back automatically.
- **Large model download stalls**: check firewall/proxy; rerun `pip install -r requirements.txt`.
- **S3 access denied**: verify bucket name/region and IAM policy allows `s3:PutObject/GetObject/DeleteObject`.
- **CORS blocked**: ensure `ALLOWED_ORIGINS` includes your Vite URL.
- **Auth 401**: make sure `Authorization: Bearer <id_token>` header is present and service account JSON path is correct.

## 13. Testing (WSL Ubuntu + pgvector)
- Quick syntax check: `python -m compileall backend`
- FastAPI smoke (with running Postgres): `uvicorn main:app --reload --port 8000` then hit `/health`.
- Frontend lint: `npm run lint`

## 17. Environment Variables
See `.env.example` files in `backend/` and `frontend/`.

| Name | Description |
| --- | --- |
| DATABASE_URL | PostgreSQL connection string with pgvector (`postgresql+psycopg://user:pass@host:5432/wardrobe`) |
| ALLOWED_ORIGINS | Comma-separated origins allowed by CORS (e.g., `http://localhost:5173`) |
| AWS_REGION | AWS region for S3 |
| AWS_S3_BUCKET | Target S3 bucket |
| AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY | IAM user keys with S3 access |
| FIREBASE_SERVICE_ACCOUNT_JSON | Absolute path to Firebase admin JSON on Windows |
| VITE_API_BASE_URL | Frontend → backend URL (in `frontend/.env`) |
| SQL_ECHO | Set to `true` to log SQL (optional) |

## Notes for VS Code on Windows
- Open the repo root in VS Code.
- Install the **Python** extension, select `.venv\Scripts\python.exe`.
- Install **ESLint** extension for JS linting.
- Use integrated terminals: **WSL** terminal for Postgres commands, **CMD/PowerShell** for backend/frontend.

