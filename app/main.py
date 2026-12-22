import secrets
from fastapi import FastAPI, Request, Depends, Form, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from .database import SessionLocal, engine
from . import models
from parsers.manager import run_all_parsers

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Абитуриент РБ")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")
security = HTTPBasic()

ALL_SUBJECTS = [
    "Математика",
    "Физика",
    "Химия",
    "Биология",
    "Иностранный язык",
    "История Беларуси",
    "Всемирная история",
    "Обществоведение",
    "География",
    "Русский язык",
    "Белорусский язык"
]

def verify_admin(credentials: HTTPBasicCredentials = Depends(security)):
    is_user_ok = secrets.compare_digest(credentials.username, "admin")
    is_pass_ok = secrets.compare_digest(credentials.password, "admin123")
    if not (is_user_ok and is_pass_ok):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль администратора",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_base_context(db: Session):
    cities = db.query(models.University.city).distinct().all()
    cities_list = sorted([c[0] for c in cities if c[0]])
    universities = db.query(models.University).order_by(models.University.city, models.University.name).all()
    total_specs = db.query(models.Specialty).count()
    return {
        "subjects": ALL_SUBJECTS,
        "cities": cities_list,
        "universities": universities,
        "total_specs": total_specs
    }

@app.get("/")
def landing_page(request: Request, db: Session = Depends(get_db)):
    ctx = get_base_context(db)
    return templates.TemplateResponse(request=request, name="home.html", context=ctx)

@app.get("/calculator")
def calculator_page(request: Request, db: Session = Depends(get_db)):
    ctx = get_base_context(db)
    ctx.update({
        "user_score": None,
        "subject_1": "Математика",
        "subject_2": "Физика",
        "selected_city": "Все",
        "selected_form": "Все",
        "selected_status": "Все"
    })
    return templates.TemplateResponse(request=request, name="index.html", context=ctx)
@app.post("/check")
def check_scores(
    request: Request,
    score: int = Form(...),
    subject_1: str = Form(...),
    subject_2: str = Form(...),
    city: str = Form("Все"),
    study_form: str = Form("Все"),
    status_filter: str = Form("Все"),
    db: Session = Depends(get_db)
):
    selected_subjects = {subject_1, subject_2}
    all_specialties = db.query(models.Specialty).all()

    matched_by_subjects = []
    has_failed = False

    for spec in all_specialties:
        spec_subjects = {spec.subject_1, spec.subject_2}
        if spec_subjects != selected_subjects:
            continue

        diff = score - spec.passing_score
        if diff >= 10:
            status = "Проходишь"
            badge = "success"
        elif -10 <= diff < 10:
            status = "На грани"
            badge = "warning"
        else:
            status = "Не проходишь"
            badge = "danger"
            has_failed = True

        matched_by_subjects.append({
            "spec": spec,
            "status": status,
            "badge": badge,
            "diff": diff
        })

    matched_by_subjects.sort(key=lambda x: x["spec"].passing_score, reverse=True)

    recommendations = []
    if has_failed:
        recommendations = [
            item for item in matched_by_subjects if item["status"] in ("Проходишь", "На грани")
        ]

    analytics = None
    if matched_by_subjects:
        scores_list = [item["spec"].passing_score for item in matched_by_subjects]
        accessible = [item for item in matched_by_subjects if item["status"] in ("Проходишь", "На грани")]
        analytics = {
            "total": len(matched_by_subjects),
            "accessible": len(accessible),
            "min_score": min(scores_list),
            "max_score": max(scores_list),
            "avg_score": round(sum(scores_list) / len(scores_list), 1)
        }

    filtered_results = []
    for item in matched_by_subjects:
        if city != "Все" and item["spec"].university.city != city:
            continue
        if study_form != "Все" and item["spec"].study_form != study_form:
            continue
        if status_filter != "Все" and item["status"] != status_filter:
            continue
        filtered_results.append(item)

    ctx = get_base_context(db)
    ctx.update({
        "results": filtered_results,
        "recommendations": recommendations,
        "has_failed": has_failed,
        "analytics": analytics,
        "user_score": score,
        "subject_1": subject_1,
        "subject_2": subject_2,
        "selected_city": city,
        "selected_form": study_form,
        "selected_status": status_filter
    })
    return templates.TemplateResponse(request=request, name="index.html", context=ctx)

@app.get("/universities")
def universities_catalog(request: Request, db: Session = Depends(get_db)):
    ctx = get_base_context(db)
    return templates.TemplateResponse(request=request, name="universities.html", context=ctx)

@app.get("/admin")
def admin_page(request: Request, username: str = Depends(verify_admin)):
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={"message": None, "subjects": ALL_SUBJECTS}
    )

@app.post("/admin/parse")
def admin_run_parse(request: Request, db: Session = Depends(get_db), username: str = Depends(verify_admin)):
    count = run_all_parsers(db)
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={
            "message": f"Парсинг завершён! Обработано и обновлено специальностей: {count}.",
            "subjects": ALL_SUBJECTS
        }
    )

@app.post("/admin/add")
def admin_add_specialty(
    request: Request,
    university_name: str = Form(...),
    city: str = Form(...),
    faculty: str = Form(...),
    specialty_name: str = Form(...),
    study_form: str = Form(...),
    subject_1: str = Form(...),
    subject_2: str = Form(...),
    passing_score: int = Form(...),
    db: Session = Depends(get_db),
    username: str = Depends(verify_admin)
):
    uni = db.query(models.University).filter_by(name=university_name.strip()).first()
    if not uni:
        uni = models.University(name=university_name.strip(), city=city.strip())
        db.add(uni)
        db.commit()
        db.refresh(uni)

    new_spec = models.Specialty(
        name=specialty_name.strip(),
        faculty=faculty.strip(),
        study_form=study_form,
        subject_1=subject_1,
        subject_2=subject_2,
        passing_score=passing_score,
        university_id=uni.id
    )
    db.add(new_spec)
    db.commit()

    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={
            "message": f"Специальность «{specialty_name}» ({university_name}, {study_form}) успешно добавлена!",
            "subjects": ALL_SUBJECTS
        }
    )
