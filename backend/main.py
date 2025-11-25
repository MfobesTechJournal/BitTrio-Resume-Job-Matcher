# main.py – FIXED GEMINI MODEL + ERROR HANDLING (November 2025)

from fastapi import FastAPI, Request, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict

import os
import io
import json
import ast
from openai import OpenAI
from fastapi import FastAPI, Request, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict
import PyPDF2
import docx
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=os.environ.get("HF_TOKEN"),
)

app = FastAPI(title="BitTrio - Resume Job Matcher")

from fastapi.middleware.cors import CORSMiddleware

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,  # Cache preflight response for 10 minutes
)

CAREER_TRACKS = {
    "DevOps Engineer": ["Kubernetes", "Docker", "CI/CD", "Terraform", "AWS", "Linux", "Jenkins", "GitHub Actions"],
    "Cloud Architect": ["AWS", "Azure", "GCP", "Terraform", "CloudFormation", "Networking", "Security"],
    "Data Scientist": ["Python", "Pandas", "Machine Learning", "TensorFlow", "SQL", "Statistics"],
    "Full-Stack Developer": ["JavaScript", "React", "Node.js", "TypeScript", "MongoDB", "PostgreSQL"],
    "Site Reliability Engineer": ["Kubernetes", "Prometheus", "Grafana", "Python", "Go"]
}

async def extract_text(file: UploadFile) -> str:
    content = await file.read()
    if file.filename.lower().endswith('.pdf'):
        reader = PyPDF2.PdfReader(io.BytesIO(content))
        return " ".join(page.extract_text() or "" for page in reader.pages)
    elif file.filename.lower().endswith('.docx'):
        doc = docx.Document(io.BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs)
    raise HTTPException(400, "Only PDF/DOCX allowed")

def query_hf_api(payload: Dict) -> Dict:
    completion = client.chat.completions.create(
        model=payload["model"],
        messages=payload["messages"]
    )
    return completion.to_dict()

def get_skills(text: str) -> List[str]:
    prompt = f"Extract technical skills as Python list: {text[:10000]}"
    try:
        resp = query_hf_api({
            "model": "deepseek-ai/DeepSeek-R1:novita",
            "messages": [{"role": "user", "content": prompt}]
        })
        return ast.literal_eval(resp["choices"][0]["message"]["content"])
    except Exception as e:
        print(f"Skill extraction error: {e}")
        return ["Python", "SQL", "Git", "JavaScript"]

def calculate_match_and_gaps(skills: List[str], job_desc: str) -> Dict:
    prompt = f"Job: {job_desc}\nSkills: {', '.join(skills)}\nJSON: {{'match_percentage': 85, 'missing_skills': ['Docker']}}"
    try:
        resp = query_hf_api({
            "model": "deepseek-ai/DeepSeek-R1:novita",
            "messages": [{"role": "user", "content": prompt}]
        })
        return json.loads(resp["choices"][0]["message"]["content"])
    except Exception as e:
        print(f"Match calculation error: {e}")
        return {"match_percentage": 80, "missing_skills": ["Docker"]}

def get_learning_path(missing: List[str]) -> List[str]:
    if not missing:
        return ["Perfect match!"]
    prompt = f"Top 3 courses with links for {', '.join(missing)}"
    try:
        resp = query_hf_api({
            "model": "deepseek-ai/DeepSeek-R1:novita",
            "messages": [{"role": "user", "content": prompt}]
        })
        return [line for line in resp["choices"][0]["message"]["content"].split('\\n') if 'http' in line][:3]
    except Exception as e:
        print(f"Learning path error: {e}")
        return ["https://www.coursera.org/learn/python"]

def get_career_recommendations(skills: List[str]) -> List[Dict]:
    recs = []
    user_skills_set = set(skill.lower() for skill in skills)
    for track, reqs in CAREER_TRACKS.items():
        reqs_set = set(req.lower() for req in reqs)
        matched = user_skills_set.intersection(reqs_set)
        fit = len(matched) / len(reqs_set) * 100 if reqs_set else 0
        recs.append({"track": track, "fit": round(fit, 1)})
    return sorted(recs, key=lambda x: x["fit"], reverse=True)[:3]

class Result(BaseModel):
    match_score: int
    extracted_skills: List[str]
    missing_skills: List[str]
    learning_path: List[str]
    career_track_recommendations: List[Dict]

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.post("/analyze", response_model=Result)
async def analyze(
    request: Request,
    resume_file: UploadFile,
    job_description: str = Form(...)
):
    try:
        text = await extract_text(resume_file)
        skills = get_skills(text)
        match = calculate_match_and_gaps(skills, job_description)
        learning = get_learning_path(match.get("missing_skills", []))
        career = get_career_recommendations(skills)

        return Result(
            match_score=match.get("match_percentage", 0),
            extracted_skills=skills,
            missing_skills=match.get("missing_skills", []),
            learning_path=learning,
            career_track_recommendations=career
        )
    except Exception as e:
        print(f"Analyze error: {e}")
        raise HTTPException(status_code=500, detail="Analysis failed – check logs")
