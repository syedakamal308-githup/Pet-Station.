# Pet Station

A beginner-friendly Streamlit pet-care web app starter.

## Features
- Email/password registration and login (passwords hashed with PBKDF2)
- Multiple pet profiles per account
- Pet image uploads
- Diet and nutrition education
- Health and weight overview
- Veterinary clinic and pet shop map-search links
- Pet care guides
- Groq-powered AI pet assistant

## Run locally (Windows)

1. Install Python 3.10 or newer.
2. Open this folder in VS Code.
3. Open Terminal > New Terminal.
4. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

5. Install packages:

   ```powershell
   pip install -r requirements.txt
   ```

6. Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and add your Groq API key.
7. Start the app:

   ```powershell
   streamlit run app.py
   ```

## Important deployment note

This starter uses a local SQLite database and local image folder. These are appropriate for learning and local testing, but local files on hosted app instances may not be durable across restarts/redeployments. Before inviting real public users, migrate the database to a managed persistent database (for example PostgreSQL/Supabase) and images to persistent object storage.

Do not commit `.streamlit/secrets.toml`, API keys, database files, or private pet photos to GitHub.

## Health information notice

Pet Station is an educational tool, not a veterinary service. Feeding needs and healthy weights vary by species, breed, age, body condition and health. Contact a qualified veterinarian for individual advice or emergencies.
