from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base

class University(Base):
    __tablename__ = "universities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    city = Column(String)
    description = Column(String, default="Ведущее высшее учебное заведение Республики Беларусь.")
    website = Column(String, default="https://abit.by")

    specialties = relationship("Specialty", back_populates="university")
class Specialty(Base):
    __tablename__ = "specialties"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    faculty = Column(String)
    study_form = Column(String)
    subject_1 = Column(String)
    subject_2 = Column(String)
    passing_score = Column(Integer)
    year = Column(Integer, default=2025)

    university_id = Column(Integer, ForeignKey("universities.id"))
    university = relationship("University", back_populates="specialties")
