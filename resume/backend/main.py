import json
import os
import re
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DATA_FILE = os.path.join(DATA_DIR, "resumes.json")

os.makedirs(DATA_DIR, exist_ok=True)


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"resumes": [], "next_id": 1}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ─── Models ───────────────────────────────────────────────────────────────────

class PersonalInfo(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = "Ciudad de México, México"
    linkedin: str = ""
    website: str = ""


class Experience(BaseModel):
    company: str = ""
    position: str = ""
    start_date: str = ""
    end_date: str = ""
    current: bool = False
    description: str = ""
    achievements: list[str] = []


class Education(BaseModel):
    institution: str = ""
    degree: str = ""
    field: str = ""
    start_date: str = ""
    end_date: str = ""
    gpa: str = ""


class Skill(BaseModel):
    name: str = ""
    level: str = "Intermedio"


class Language(BaseModel):
    name: str = "Español"
    level: str = "Nativo"


class Certification(BaseModel):
    name: str = ""
    issuer: str = ""
    date: str = ""


class ResumeCreate(BaseModel):
    pass


class ResumeUpdate(BaseModel):
    personal: Optional[PersonalInfo] = None
    professional_summary: Optional[str] = None
    experience: Optional[list[Experience]] = None
    education: Optional[list[Education]] = None
    skills: Optional[list[Skill]] = None
    languages: Optional[list[Language]] = None
    certifications: Optional[list[Certification]] = None


class ValidateEmail(BaseModel):
    email: str


# ─── Scoring Engine ───────────────────────────────────────────────────────────

KEYWORDS = [
    "gestión", "liderazgo", "equipo", "resultados", "desarrollo",
    "análisis", "proyecto", "cliente", "ventas", "tecnología"
]


def score_resume(resume: dict) -> dict:
    # Flatten the resume
    personal = resume.get("personal", {})
    summary = resume.get("professional_summary", "") or ""
    experience = resume.get("experience", [])
    education = resume.get("education", [])
    skills = resume.get("skills", [])
    languages = resume.get("languages", [])
    certifications = resume.get("certifications", [])

    breakdown = {}
    suggestions = []

    # 1. Completitud (30 pts)
    comp_score = 0
    comp_detail_parts = []

    # Personal info filled
    name_filled = bool(personal.get("name", "").strip())
    if name_filled:
        comp_score += 5
    else:
        comp_detail_parts.append("Nombre no ingresado")

    # Professional summary written (5 pts)
    if len(summary.strip()) >= 10:
        comp_score += 5
    else:
        comp_detail_parts.append("Falta resumen profesional")

    # At least 1 experience (5 pts)
    if len(experience) >= 1:
        comp_score += 5
    else:
        comp_detail_parts.append("Agrega al menos una experiencia laboral")

    # At least 1 education (5 pts)
    if len(education) >= 1:
        comp_score += 5
    else:
        comp_detail_parts.append("Agrega al menos una formación educativa")

    # At least 3 skills (5 pts)
    valid_skills = [s for s in skills if s.get("name", "").strip()]
    if len(valid_skills) >= 3:
        comp_score += 5
    else:
        comp_detail_parts.append("Agrega al menos 3 habilidades")

    # Contact info (5 pts)
    if personal.get("email", "").strip() and personal.get("phone", "").strip():
        comp_score += 5
    else:
        comp_detail_parts.append("Completa correo y teléfono")

    breakdown["completitud"] = {
        "score": comp_score,
        "max": 30,
        "detail": ". ".join(comp_detail_parts) if comp_detail_parts else ""
    }

    # 2. Calidad de contenido (25 pts)
    qual_score = 0
    qual_detail_parts = []

    # Experience descriptions detailed (>20 words each)
    detailed_exp = 0
    for exp in experience:
        desc = exp.get("description", "") or ""
        if len(desc.split()) >= 20:
            detailed_exp += 1
    if detailed_exp >= 1 and len(experience) > 0:
        qual_score += min(detailed_exp * 5, 10)
    else:
        qual_detail_parts.append("Describe tus experiencias con más detalle (>20 palabras)")

    # Achievements quantified
    quantified_achievements = 0
    for exp in experience:
        for ach in exp.get("achievements", []):
            if any(char in ach for char in "0123456789%"):
                quantified_achievements += 1
    if quantified_achievements >= 2:
        qual_score += 10
    elif quantified_achievements >= 1:
        qual_score += 5
        qual_detail_parts.append("Agrega más logros cuantificables")
    else:
        qual_detail_parts.append("Agrega logros cuantificables (ej: 'Aumenté ventas en 20%')")

    # Professional summary compelling (>30 words)
    if len(summary.split()) >= 30:
        qual_score += 5
    elif len(summary.split()) >= 15:
        qual_score += 2
        qual_detail_parts.append("Amplía tu resumen profesional a más de 30 palabras")
    else:
        qual_detail_parts.append("Escribe un resumen profesional convincente de al menos 30 palabras")

    breakdown["calidad_contenido"] = {
        "score": qual_score,
        "max": 25,
        "detail": ". ".join(qual_detail_parts) if qual_detail_parts else ""
    }

    # 3. Formato y presentación (15 pts)
    fmt_score = 0
    fmt_detail_parts = []

    # Consistent date formats
    date_pattern = re.compile(r"^\d{4}-\d{2}$")
    all_dates_ok = True
    for exp in experience:
        if exp.get("start_date") and not date_pattern.match(exp["start_date"]):
            all_dates_ok = False
        if exp.get("end_date") and not exp.get("current") and not date_pattern.match(exp.get("end_date", "")):
            all_dates_ok = False
    if all_dates_ok:
        fmt_score += 5
    else:
        fmt_detail_parts.append("Usa formato de fecha consistente (AAAA-MM)")

    # No empty sections
    has_summary = len(summary.strip()) >= 10
    has_exp = len(experience) >= 1
    has_edu = len(education) >= 1
    has_skills = len(valid_skills) >= 1
    if has_summary and has_exp and has_edu and has_skills:
        fmt_score += 5
    else:
        fmt_detail_parts.append("Completa todas las secciones principales")

    # Skills have levels assigned
    all_skills_leveled = all(s.get("level", "") for s in skills if s.get("name", "").strip())
    if all_skills_leveled and valid_skills:
        fmt_score += 5
    else:
        fmt_detail_parts.append("Asigna nivel a todas tus habilidades")

    breakdown["formato"] = {
        "score": fmt_score,
        "max": 15,
        "detail": ". ".join(fmt_detail_parts) if fmt_detail_parts else ""
    }

    # 4. Optimización (20 pts)
    opt_score = 0
    opt_detail_parts = []

    # Keywords present
    all_text = (
        summary.lower() + " " +
        " ".join(exp.get("description", "") for exp in experience) + " " +
        " ".join(s.get("name", "") for s in skills)
    ).lower()
    keyword_count = sum(1 for kw in KEYWORDS if kw in all_text)
    opt_score += min(keyword_count, 10)
    if keyword_count < 3:
        opt_detail_parts.append("Incluye palabras clave como: gestión, liderazgo, resultados")

    # LinkedIn or website
    if personal.get("linkedin", "").strip() or personal.get("website", "").strip():
        opt_score += 5
    else:
        opt_detail_parts.append("Agrega tu perfil de LinkedIn o sitio web")

    # Certifications
    valid_certs = [c for c in certifications if c.get("name", "").strip()]
    if len(valid_certs) >= 1:
        opt_score += 5
    else:
        opt_detail_parts.append("Incluye certificaciones relevantes para destacar")

    breakdown["optimizacion"] = {
        "score": opt_score,
        "max": 20,
        "detail": ". ".join(opt_detail_parts) if opt_detail_parts else ""
    }

    # 5. Personalización (10 pts)
    pers_score = 0
    pers_detail_parts = []

    # Summary tailored with specific role
    role_keywords = ["profesional", "ingeniero", "analista", "coordinador", "gerente",
                     "desarrollador", "consultor", "especialista", "director", "líder"]
    if any(role in summary.lower() for role in role_keywords):
        pers_score += 5
    else:
        pers_detail_parts.append("Menciona tu rol objetivo en el resumen profesional")

    # Skills match experience field
    exp_fields = " ".join(e.get("position", "") + " " + e.get("company", "") for e in experience).lower()
    skill_names = " ".join(s.get("name", "").lower() for s in valid_skills)
    overlap = sum(1 for word in exp_fields.split() if word in skill_names and len(word) > 3)
    if overlap >= 2:
        pers_score += 5
    elif overlap >= 1:
        pers_score += 2
        pers_detail_parts.append("Alinea mejor tus habilidades con tu experiencia")
    else:
        pers_detail_parts.append("Las habilidades deben coincidir con tu campo de experiencia")

    breakdown["personalizacion"] = {
        "score": pers_score,
        "max": 10,
        "detail": ". ".join(pers_detail_parts) if pers_detail_parts else ""
    }

    # Total score
    total = comp_score + qual_score + fmt_score + opt_score + pers_score

    # Suggestions from details
    for key in ["completitud", "calidad_contenido", "formato", "optimizacion", "personalizacion"]:
        detail = breakdown[key].get("detail", "")
        if detail:
            parts = [p.strip() for p in detail.split(".") if p.strip()]
            suggestions.extend(parts)

    # Rating
    if total <= 30:
        rating = "Necesita mejorar"
    elif total <= 50:
        rating = "Básico"
    elif total <= 70:
        rating = "Bueno"
    elif total <= 85:
        rating = "Muy bueno"
    else:
        rating = "Excelente"

    return {
        "score": total,
        "max_score": 100,
        "breakdown": breakdown,
        "suggestions": suggestions[:10],
        "overall_rating": rating
    }


# ─── API Routes ───────────────────────────────────────────────────────────────

@app.post("/api/resumes")
def create_resume():
    data = load_data()
    resume_id = data["next_id"]
    now = datetime.now().strftime("%Y-%m-%d")
    resume = {
        "id": resume_id,
        "created": now,
        "updated": now,
        "personal": {
            "name": "",
            "email": "",
            "phone": "",
            "location": "Ciudad de México, México",
            "linkedin": "",
            "website": ""
        },
        "professional_summary": "",
        "experience": [],
        "education": [],
        "skills": [],
        "languages": [{"name": "Español", "level": "Nativo"}],
        "certifications": [],
        "score": 0,
        "suggestions": []
    }
    data["resumes"].append(resume)
    data["next_id"] = resume_id + 1
    save_data(data)
    return {"id": resume_id}


@app.get("/api/resumes")
def list_resumes():
    data = load_data()
    result = []
    for r in data["resumes"]:
        result.append({
            "id": r["id"],
            "name": r["personal"].get("name", ""),
            "created": r["created"],
            "score": r.get("score", 0)
        })
    return {"resumes": result}


@app.get("/api/resumes/{resume_id}")
def get_resume(resume_id: int):
    data = load_data()
    for r in data["resumes"]:
        if r["id"] == resume_id:
            return r
    raise HTTPException(status_code=404, detail="Currículum no encontrado")


@app.put("/api/resumes/{resume_id}")
def update_resume(resume_id: int, update: ResumeUpdate):
    data = load_data()
    for r in data["resumes"]:
        if r["id"] == resume_id:
            upd = update.model_dump(exclude_unset=True)
            for key, value in upd.items():
                if value is not None:
                    if key == "personal" and isinstance(value, dict):
                        r["personal"].update(value)
                    else:
                        r[key] = value
            r["updated"] = datetime.now().strftime("%Y-%m-%d")
            save_data(data)
            return r
    raise HTTPException(status_code=404, detail="Currículum no encontrado")


@app.delete("/api/resumes/{resume_id}")
def delete_resume(resume_id: int):
    data = load_data()
    for i, r in enumerate(data["resumes"]):
        if r["id"] == resume_id:
            data["resumes"].pop(i)
            save_data(data)
            return {"ok": True}
    raise HTTPException(status_code=404, detail="Currículum no encontrado")


@app.post("/api/resumes/{resume_id}/score")
def analyze_resume(resume_id: int):
    data = load_data()
    for r in data["resumes"]:
        if r["id"] == resume_id:
            result = score_resume(r)
            r["score"] = result["score"]
            r["suggestions"] = result["suggestions"]
            r["updated"] = datetime.now().strftime("%Y-%m-%d")
            save_data(data)
            return result
    raise HTTPException(status_code=404, detail="Currículum no encontrado")


@app.post("/api/validate-email")
def validate_email(body: ValidateEmail):
    pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    valid = bool(re.match(pattern, body.email))
    return {"valid": valid}


# ─── Serve Static Files ───────────────────────────────────────────────────────

static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.isdir(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
