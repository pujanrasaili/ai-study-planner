# StudyAI — AI-Powered Study Planner

A full-stack web application that helps students plan their studies intelligently using AI. Built with **React + Vite** (frontend) and **Python Flask** (backend), powered by **Groq** for AI schedule generation.

---

## Live Demo
https://ai-study-planner-weld.vercel.app
---

## Features

- **JWT Authentication** — Secure register/login
- **Subject Management** — Add subjects with exam dates, difficulty, and topic tracking
- **AI Schedule Generator** — Groq AI creates a personalized 7-day study plan
- **Pomodoro Timer** — Circular timer with 25min focus, 5min & 15min breaks
- **Progress Tracking** — Charts showing study hours, streaks, and topic completion
- **Study Streaks** — Stay motivated with daily streak tracking
- **Dark UI** — Sleek dark theme with smooth animations

---

## 🛠️ Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | React 18, Vite, React Router v7, Recharts |
| Backend | Python Flask, SQLAlchemy, Flask-JWT-Extended |
| Database | SQLite (dev) / PostgreSQL (prod) |
| AI | Groq API |
| Auth | JWT Tokens |

---

## Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/pujanrasaili/ai-study-planner.git
cd ai-study-planner
```

### 2. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env and add your GROQ_API_KEY

# Run the server
python app.py
```

Backend runs on `http://localhost:5000`

### 3. Frontend Setup
```bash
cd frontend

# Install dependencies
npm ci

# Run dev server
npm run dev
```

Frontend runs on `http://localhost:5173`

---

## Environment Variables

Create `backend/.env`:
```env
DATABASE_URL=sqlite:///studyplanner.db
JWT_SECRET_KEY=your-super-secret-key-here
GROQ_API_KEY=your-groq-api-key-here
GROQ_MODEL=openai/gpt-oss-20b
```

Get your free Groq API key at: https://console.groq.com

---

## Project Structure

```
ai-study-planner/
├── backend/
│   ├── app.py              # Flask app entry point
│   ├── database.py         # SQLAlchemy setup
│   ├── requirements.txt
│   ├── .env.example
│   ├── models/
│   │   ├── user.py
│   │   ├── subject.py
│   │   └── session.py
│   └── routes/
│       ├── auth.py         # Register/Login
│       ├── subjects.py     # CRUD subjects
│       ├── schedule.py     # AI schedule generation
│       └── progress.py     # Stats & sessions
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── index.css
│   │   ├── context/
│   │   │   └── AuthContext.jsx
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   ├── Subjects.jsx
│   │   │   ├── Schedule.jsx
│   │   │   ├── Progress.jsx
│   │   │   └── Pomodoro.jsx
│   │   ├── components/
│   │   │   └── Layout.jsx
│   │   └── utils/
│   │       └── api.js
│   ├── package.json
│   └── vite.config.js
└── README.md
```

---

## Author

**Pujan Rasaili**
Software Engineering Student
GitHub: [@pujanrasaili](https://github.com/pujanrasaili)

---

## License

MIT License — feel free to use and modify.

---

## Testing and Reliability

### Development requirements

- Python 3.13
- Node.js 24
- npm

### Backend regression tests

Run the following commands:

    cd backend
    python -m pip install -r requirements.txt
    python -m pip check
    python -B -W error::DeprecationWarning -m unittest discover -v

The automated tests cover authentication, input validation, subject
ownership, study session isolation, malformed AI responses, provider
failures, configurable AI models and CORS behavior.

Tests use isolated in-memory SQLite databases and mocked AI responses.
No Groq credentials or production database access are required.

### Frontend build

    cd frontend
    npm ci
    npm run build
    npm audit

The npm lockfile provides reproducible frontend dependency installations.

### Continuous integration

GitHub Actions runs backend regression tests and frontend production
builds on Windows and Ubuntu for pull requests and pushes to main.

### AI configuration

Set GROQ_API_KEY in the backend environment to enable AI-generated
schedules. GROQ_MODEL selects the Groq model.

The default model is openai/gpt-oss-20b. When the AI service is unavailable
or a response cannot be validated, the application displays general
study tips instead of reporting a successful AI-generated schedule.

### Deployment configuration

Production must use a persistent, securely generated JWT_SECRET_KEY.
Without one, the application generates a temporary key, and existing
authentication tokens may become invalid after a restart.

Configure VITE_API_URL for the deployed backend. Keep production
credentials and database configuration outside the repository.

Dependency audits identify known package vulnerabilities but do not
guarantee that the entire application is vulnerability-free.
