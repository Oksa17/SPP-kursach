from sqlalchemy.orm import Session
from app.models import University, Specialty
from .bsu_parser import BSUParser
from .brgtu_parser import BrGTUParser

def run_all_parsers(db: Session) -> int:
    parsers = [BSUParser(), BrGTUParser()]
    processed_count = 0

    for parser in parsers:
        items = parser.parse()
        for item in items:
            uni = db.query(University).filter_by(name=item["university"]).first()
            if not uni:
                uni = University(name=item["university"], city=item["city"])
                db.add(uni)
                db.commit()
                db.refresh(uni)

            existing_spec = db.query(Specialty).filter_by(
                name=item["name"],
                university_id=uni.id,
                study_form=item["study_form"]
            ).first()

            if existing_spec:
                existing_spec.passing_score = item["passing_score"]
                existing_spec.faculty = item["faculty"]
                existing_spec.subject_1 = item["subject_1"]
                existing_spec.subject_2 = item["subject_2"]
            else:
                new_spec = Specialty(
                    name=item["name"],
                    faculty=item["faculty"],
                    study_form=item["study_form"],
                    subject_1=item["subject_1"],
                    subject_2=item["subject_2"],
                    passing_score=item["passing_score"],
                    university_id=uni.id
                )
                db.add(new_spec)

            processed_count += 1

    db.commit()
    return processed_count
