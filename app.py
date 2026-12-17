import os
import re
import hmac
import uuid
import hashlib
import sqlite3
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st
from PIL import Image

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "pet_station.db"
UPLOAD_DIR = APP_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="Pet Station", page_icon="🐾", layout="wide")

# ---------- Styling ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background: #F5F7F0; color: #26382D; }
[data-testid="stHeader"] { background: rgba(245,247,240,.88); }
[data-testid="stSidebar"] { background: #E8EEE2; border-right: 1px solid #D8E2D3; }
h1,h2,h3 { color: #263F31; font-family: 'Manrope', sans-serif; }
.hero { background: linear-gradient(115deg,#E4EDDF,#F5F7F0); border:1px solid #D6E2D2; padding:28px; border-radius:22px; }
.eyebrow { color:#66816B; font-size:12px; letter-spacing:2px; font-weight:700; }
.small-muted { color:#718174; font-size:13px; }
div.stButton > button { border-radius:12px; border:1px solid #9FB49D; background:#496B50; color:white; font-weight:600; }
div.stButton > button:hover { background:#38563F; border-color:#38563F; color:white; }
[data-testid="stForm"] { background:#FFFFFF; border:1px solid #E0E8DC; border-radius:16px; padding:18px; }
.pet-card { background:white; border:1px solid #E0E8DC; border-radius:16px; padding:14px; }
</style>
""", unsafe_allow_html=True)

# ---------- Database ----------
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS pets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            species TEXT NOT NULL,
            breed TEXT,
            age REAL,
            age_unit TEXT,
            weight REAL,
            gender TEXT,
            notes TEXT,
            photo_path TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""")

def make_password_hash(password, salt=None):
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000)
    return salt.hex() + "$" + digest.hex()

def verify_password(password, stored):
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        candidate = make_password_hash(password, bytes.fromhex(salt_hex)).split("$", 1)[1]
        return hmac.compare_digest(candidate, digest_hex)
    except Exception:
        return False

def register_user(name, email, password):
    try:
        with db() as conn:
            cur = conn.execute(
                "INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
                (name.strip(), email.strip().lower(), make_password_hash(password))
            )
            return cur.lastrowid, None
    except sqlite3.IntegrityError:
        return None, "An account with this email already exists."

def login_user(email, password):
    with db() as conn:
        user = conn.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
    if user and verify_password(password, user["password_hash"]):
        return {"id": user["id"], "name": user["name"], "email": user["email"]}
    return None

def get_pets(user_id):
    with db() as conn:
        return conn.execute("SELECT * FROM pets WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()

def add_pet(user_id, values):
    with db() as conn:
        conn.execute("""INSERT INTO pets
            (user_id,name,category,species,breed,age,age_unit,weight,gender,notes,photo_path)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (user_id, *values))

def delete_pet(user_id, pet_id):
    with db() as conn:
        row = conn.execute("SELECT photo_path FROM pets WHERE id=? AND user_id=?", (pet_id,user_id)).fetchone()
        conn.execute("DELETE FROM pets WHERE id=? AND user_id=?", (pet_id,user_id))
    if row and row["photo_path"]:
        try:
            Path(row["photo_path"]).unlink(missing_ok=True)
        except Exception:
            pass

init_db()

# ---------- Helpers ----------
def get_secret(key, default=None):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return os.getenv(key, default)

def save_photo(uploaded):
    if uploaded is None:
        return None
    allowed = {"jpg", "jpeg", "png", "webp"}
    ext = uploaded.name.rsplit(".", 1)[-1].lower()
    if ext not in allowed:
        st.error("Please upload a JPG, JPEG, PNG or WEBP image.")
        return None
    if uploaded.size > 5 * 1024 * 1024:
        st.error("Please keep pet photos under 5 MB.")
        return None
    filename = f"{uuid.uuid4().hex}.{ext}"
    path = UPLOAD_DIR / filename
    image = Image.open(uploaded).convert("RGB")
    image.thumbnail((1200, 1200))
    image.save(path, format="JPEG", quality=88)
    return str(path)

def show_pet_image(path, width=220):
    if path and Path(path).exists():
        st.image(path, width=width)
    else:
        st.markdown("<div style='font-size:64px;text-align:center;background:#E8EEE2;border-radius:14px;padding:25px'>🐾</div>", unsafe_allow_html=True)

def age_text(pet):
    return f'{pet["age"]:g} {pet["age_unit"]}' if pet["age"] is not None else "Not specified"

def maps_link(place, query):
    q = quote_plus(f"{query} near {place}")
    return f"https://www.google.com/maps/search/?api=1&query={q}"

# ---------- Authentication ----------
if "user" not in st.session_state:
    st.session_state.user = None

if not st.session_state.user:
    st.markdown("<div class='hero'> <div class='eyebrow'>WELCOME TO YOUR PET CARE WORLD</div><h1 style='font-size:42px;margin-bottom:4px'>🐾 Pet Station</h1><p style='font-size:17px;color:#617765'>Better care starts with knowing your pet.</p></div>", unsafe_allow_html=True)
    st.write("")
    left, right = st.columns([1.1, 1])
    with left:
        st.subheader("Care for every kind of companion")
        st.write("Create pet profiles, keep track of their details, explore care guides and ask our AI pet assistant questions.")
        st.markdown("🌿 Dogs · Cats · Birds · Rabbits · Small pets · And more")
        st.info("Your first version stores account and pet data in a local SQLite database.")
    with right:
        tab_login, tab_signup = st.tabs(["Log in", "Create account"])
        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email address", key="login_email")
                password = st.text_input("Password", type="password", key="login_password")
                submitted = st.form_submit_button("Log in", use_container_width=True)
            if submitted:
                user = login_user(email, password)
                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.error("Email or password is incorrect.")
        with tab_signup:
            with st.form("signup_form"):
                name = st.text_input("Your name")
                email_new = st.text_input("Email address")
                password_new = st.text_input("Create password", type="password")
                password_confirm = st.text_input("Confirm password", type="password")
                agreed = st.checkbox("I understand this is an early version and not a veterinary service.")
                create = st.form_submit_button("Create account", use_container_width=True)
            if create:
                if not name.strip() or not email_new.strip():
                    st.error("Please enter your name and email.")
                elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email_new.strip()):
                    st.error("Please enter a valid email address.")
                elif len(password_new) < 10:
                    st.error("Use a password with at least 10 characters.")
                elif password_new != password_confirm:
                    st.error("The passwords do not match.")
                elif not agreed:
                    st.error("Please confirm the note above.")
                else:
                    user_id, error = register_user(name, email_new, password_new)
                    if error:
                        st.error(error)
                    else:
                        st.success("Account created! You can now log in.")
    st.stop()

user = st.session_state.user

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("# 🐾 Pet Station")
    st.caption("Your pet care companion")
    st.write(f"Welcome, **{user['name']}**")
    page = st.radio("NAVIGATION", [
        "Dashboard", "Add a Pet", "My Pets", "Diet & Nutrition",
        "Health & Weight", "Find a Vet", "Pet Shops",
        "Care Guides", "AI Pet Assistant"
    ])
    st.divider()
    if st.button("Log out", use_container_width=True):
        st.session_state.user = None
        st.rerun()
    st.caption("Pet Station · Early version")

pets = get_pets(user["id"])

# ---------- Dashboard ----------
if page == "Dashboard":
    st.markdown("<div class='hero'><div class='eyebrow'>YOUR PET CARE SPACE</div><h1>Welcome to Pet Station 🌿</h1><p style='color:#617765'>Everything you need to care for your companions, in one place.</p></div>", unsafe_allow_html=True)
    st.write("")
    c1,c2,c3 = st.columns(3)
    c1.metric("Your pets", len(pets))
    c2.metric("Pet categories", len(set(p["category"] for p in pets)) if pets else 0)
    c3.metric("AI assistant", "Ready" if get_secret("GROQ_API_KEY") else "Needs API key")
    st.subheader("Your companions")
    if not pets:
        st.info("You haven't added a pet yet. Choose **Add a Pet** in the sidebar to create your first profile.")
        if st.button("＋ Add your first pet"):
            st.session_state["go_add_pet"] = True
            st.rerun()
    else:
        cols = st.columns(3)
        for i, pet in enumerate(pets):
            with cols[i % 3]:
                with st.container(border=True):
                    show_pet_image(pet["photo_path"], 180)
                    st.markdown(f"**{pet['name']}**")
                    st.caption(f"{pet['species']} · {pet['category']}")
                    st.write(f"Age: {age_text(pet)}")
                    st.write(f"Weight: {str(pet['weight']) + ' kg' if pet['weight'] is not None else 'Not added'}")

# ---------- Add Pet ----------
elif page == "Add a Pet":
    st.title("Add a new pet 🐾")
    st.write("Create a profile for an animal or a bird.")
    with st.form("add_pet_form", clear_on_submit=True):
        name = st.text_input("Pet name *", placeholder="e.g. Buddy")
        category = st.selectbox("Pet category *", ["Animal", "Bird"])
        if category == "Bird":
            species_options = ["Parrot", "Cockatiel", "Budgerigar (Budgie)", "Lovebird", "Canary", "Finch", "Other bird"]
        else:
            species_options = ["Dog", "Cat", "Rabbit", "Hamster", "Guinea pig", "Tortoise", "Fish", "Other animal"]
        species = st.selectbox("Pet type / species *", species_options)
        breed = st.text_input("Breed (optional)", placeholder="e.g. Golden Retriever")
        a,b = st.columns(2)
        with a:
            age = st.number_input("Age", min_value=0.0, max_value=150.0, value=1.0, step=0.5)
            age_unit = st.selectbox("Age unit", ["years", "months"])
        with b:
            weight = st.number_input("Current weight (kg)", min_value=0.0, max_value=2000.0, value=0.0, step=0.1)
            gender = st.selectbox("Gender", ["Not specified", "Female", "Male"])
        notes = st.text_area("Notes (optional)", placeholder="Allergies, preferences, background...")
        photo = st.file_uploader("Pet photo (JPG, PNG or WEBP; max 5 MB)", type=["jpg","jpeg","png","webp"])
        saved = st.form_submit_button("Save pet profile", use_container_width=True)
    if saved:
        if not name.strip():
            st.error("Please enter your pet's name.")
        else:
            photo_path = save_photo(photo)
            add_pet(user["id"], (name.strip(), category, species, breed.strip(), age, age_unit,
                                 weight if weight > 0 else None, gender, notes.strip(), photo_path))
            st.success(f"{name} has been added to your pet profiles!")
            st.rerun()

# ---------- My Pets ----------
elif page == "My Pets":
    st.title("My Pets")
    if not pets:
        st.info("No pet profiles yet. Add your first pet from the sidebar.")
    for pet in pets:
        with st.container(border=True):
            col1,col2 = st.columns([1,2])
            with col1:
                show_pet_image(pet["photo_path"], 210)
            with col2:
                st.subheader(pet["name"])
                st.write(f"**Category:** {pet['category']}  ·  **Species:** {pet['species']}")
                st.write(f"**Breed:** {pet['breed'] or 'Not specified'}")
                st.write(f"**Age:** {age_text(pet)}  ·  **Weight:** {str(pet['weight']) + ' kg' if pet['weight'] is not None else 'Not specified'}")
                st.write(f"**Gender:** {pet['gender'] or 'Not specified'}")
                if pet["notes"]:
                    st.write(f"**Notes:** {pet['notes']}")
                if st.button("Delete this pet", key=f"delete_{pet['id']}"):
                    delete_pet(user["id"], pet["id"])
                    st.success("Pet profile deleted.")
                    st.rerun()

# ---------- Diet ----------
elif page == "Diet & Nutrition":
    st.title("Diet & Nutrition 🥕")
    st.warning("Feeding amounts depend on species, breed, life stage, body condition, activity and health. This page gives general education, not a measured feeding prescription.")
    selected = st.selectbox("Choose a pet", ["General guidance"] + [f'{p["name"]} ({p["species"]})' for p in pets])
    pet = next((p for p in pets if selected.startswith(p["name"] + " (")), None)
    if pet:
        st.subheader(f"Nutrition notes for {pet['name']}")
        st.write(f"Species: **{pet['species']}** · Age: **{age_text(pet)}** · Weight: **{pet['weight'] if pet['weight'] is not None else 'Not recorded'} kg**")
        st.info("Ask the AI assistant for a species-specific overview. For exact daily portions, use the food label and confirm the amount with a veterinarian, especially for young, elderly, pregnant or unwell pets.")
    st.subheader("General nutrition principles")
    st.markdown("""
    - **Dogs and cats:** Use a complete, age-appropriate food formulated for that species. Cats have specific nutritional needs and should not be fed a dog-only diet.
    - **Rabbits and guinea pigs:** Hay is a major part of their diet; introduce fresh greens carefully and provide suitable species-specific pellets.
    - **Parrots and budgies:** Use an appropriate formulated diet with safe vegetables; seed-only diets can be nutritionally unbalanced.
    - **Hamsters:** Offer a balanced species-specific food and small, safe portions of suitable fresh foods.
    - **All pets:** Provide clean water and avoid sudden diet changes.
    """)
    st.subheader("Foods to keep away from pets")
    st.markdown("- **Dogs and cats:** Chocolate, grapes/raisins, onion, garlic, alcohol and xylitol-containing products can be dangerous.\n- **Birds:** Avocado, chocolate, caffeine and alcohol should be avoided.\n- Never assume a food is safe just because humans eat it. Check with a veterinarian or trusted species-specific source.")

# ---------- Health ----------
elif page == "Health & Weight":
    st.title("Health & Weight ❤️")
    if pets:
        selected = st.selectbox("Choose a pet", [f'{p["name"]} ({p["species"]})' for p in pets])
        pet = next(p for p in pets if selected.startswith(p["name"] + " ("))
        st.subheader(f"{pet['name']}'s health snapshot")
        x,y,z = st.columns(3)
        x.metric("Age", age_text(pet))
        y.metric("Current weight", f'{pet["weight"]} kg' if pet["weight"] is not None else "Not recorded")
        z.metric("Species", pet["species"])
        st.info("A healthy weight is individual. Breed, frame size, age and body condition matter; there is no single healthy-weight number for every dog, cat or bird.")
    else:
        st.info("Add a pet first to view its health snapshot.")
    st.subheader("At-home body condition checks")
    st.markdown("""
    - You should generally be able to feel the ribs with light pressure, without them being sharply visible (species-specific differences apply).
    - Look for a visible waist and a gentle abdominal tuck in many dogs and cats.
    - Monitor weight trends over time rather than relying on one measurement.
    - For birds, rabbits and small mammals, weight changes can be especially important; seek an experienced vet if you notice a change.
    """)
    st.subheader("When to contact a veterinarian")
    st.error("Seek urgent veterinary help for breathing difficulty, collapse, seizures, severe bleeding, suspected poisoning, inability to urinate, or a bird sitting fluffed up and unusually inactive. Do not wait for an AI response.")

# ---------- Vet Finder ----------
elif page == "Find a Vet":
    st.title("Find a veterinary clinic 🩺")
    st.write("Search for veterinary clinics near a town, city or postcode. Results open in a mapping service; check clinic details and availability before travelling.")
    location = st.text_input("Enter your city, area or postcode", placeholder="e.g. London, UK")
    if location.strip():
        st.markdown(f"**Search options for {location}:**")
        st.link_button("Find vets on Google Maps", maps_link(location, "veterinary clinic"))
        st.link_button("Find vets on OpenStreetMap", f"https://www.openstreetmap.org/search?query={quote_plus('veterinary clinic ' + location)}")
        st.caption("This first version links to live map searches. It does not independently verify clinic hours, ratings or emergency availability.")
    else:
        st.info("Enter a location to search for nearby veterinary clinics.")

# ---------- Pet Shops ----------
elif page == "Pet Shops":
    st.title("Pet shops near you 🛍️")
    location = st.text_input("Enter your city, area or postcode", placeholder="e.g. Toronto, Canada")
    if location.strip():
        st.link_button("Find pet shops on Google Maps", maps_link(location, "pet shop"))
        st.link_button("Find pet supplies on OpenStreetMap", f"https://www.openstreetmap.org/search?query={quote_plus('pet shop ' + location)}")
        st.caption("Call the shop to confirm stock, prices and opening hours.")
    else:
        st.info("Enter a location to find pet shops.")

# ---------- Care Guides ----------
elif page == "Care Guides":
    st.title("Pet Care Guides 📚")
    guides = {
        "Dogs": "Provide daily exercise suited to age and health, enrichment, clean water, grooming, dental care and regular veterinary check-ups. Keep vaccinations and parasite prevention up to date.",
        "Cats": "Provide fresh water, a clean litter tray, scratching opportunities, play and safe resting places. Keep cats indoors or provide a secure outdoor area where possible.",
        "Birds": "Use a species-appropriate, spacious enclosure, safe perches and daily enrichment. Avoid kitchen fumes, smoke, aerosols and non-stick cookware fumes. Arrange check-ups with an avian vet.",
        "Rabbits": "Provide constant access to suitable hay, fresh water, hiding places, room to move and gentle handling. Find a vet experienced with rabbits.",
        "Hamsters": "Provide a secure, appropriately sized enclosure, deep safe bedding for burrowing, an exercise wheel suited to the species and a quiet environment.",
        "Guinea pigs": "Provide constant hay, fresh water, suitable vitamin-C sources and companionship where appropriate. Find a vet familiar with guinea pigs."
    }
    for animal, guide in guides.items():
        with st.expander(animal):
            st.write(guide)
    st.caption("These are introductory guides, not a substitute for species-specific veterinary advice.")

# ---------- AI Assistant ----------
elif page == "AI Pet Assistant":
    st.title("AI Pet Assistant ✨")
    api_key = get_secret("GROQ_API_KEY")
    if not api_key:
        st.warning("Groq API key is not configured yet. Add GROQ_API_KEY to .streamlit/secrets.toml to enable the assistant.")
        st.code('GROQ_API_KEY = "your_groq_api_key_here"', language="toml")
    selected_pet = st.selectbox("Pet context", ["No specific pet"] + [f'{p["name"]} ({p["species"]})' for p in pets])
    pet = next((p for p in pets if selected_pet.startswith(p["name"] + " (")), None)
    question = st.text_area("What would you like to ask?", placeholder="Example: What should I know about feeding a cockatiel?")
    if st.button("Ask Pet Station AI", type="primary", disabled=not bool(api_key) or not question.strip()):
        try:
            from groq import Groq
            client = Groq(api_key=api_key)
            context = ""
            if pet:
                context = f"Pet profile: name={pet['name']}, species={pet['species']}, breed={pet['breed']}, age={age_text(pet)}, weight_kg={pet['weight']}."
            with st.spinner("Preparing a helpful answer..."):
                completion = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role":"system","content":"""You are Pet Station's educational pet-care assistant. Answer in clear English. Tailor general information to the species and profile when available. Do not diagnose, prescribe medicine, or claim certainty. Do not invent exact feeding quantities or healthy weight ranges without adequate species, breed, life-stage and food details. Explain uncertainty and recommend a licensed veterinarian for individual medical or nutrition plans. For emergency warning signs, tell the user to seek urgent veterinary care. Never present yourself as a veterinarian."""},
                        {"role":"user","content":context + "\n\nQuestion: " + question}
                    ],
                    temperature=0.4,
                    max_tokens=900
                )
            st.markdown("### Pet Station AI says")
            st.write(completion.choices[0].message.content)
            st.caption("AI information is educational only and is not a veterinary diagnosis.")
        except Exception as e:
            st.error(f"Could not contact Groq. Check your API key and internet connection. Details: {e}")
    st.divider()
    st.caption("For emergencies, contact a veterinary clinic directly rather than waiting for an AI answer.")

st.markdown("---")
st.caption("© Pet Station · Built with Python, Streamlit and Groq · Educational information only")
