# BolKhata — Voice-First Digital Ledger & Expense Splitter for India

**Live Demo:** https://bholkhata.vercel.app

BolKhata helps small kirana shopkeepers, local vendors, and students/roommates log daily customer credit (`udhar`), payments received, and split bills by speaking in English or code-mixed Indian languages (Hinglish, Tanglish, Tenglish).

## Run with One Command (Docker)
```bash
docker compose up --build
```
Open http://localhost:3000 (mapped via `3000:3000` in `docker-compose.yml`).

No `.env` file or secret keys are required to launch or test the core voice flow. Optional cloud keys are documented in `.env.example`.
