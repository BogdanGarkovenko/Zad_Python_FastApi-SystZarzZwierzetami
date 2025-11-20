from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, validator
from sqlalchemy import create_engine, Column, Integer, String, DateTime, select
from sqlalchemy.orm import sessionmaker, declarative_base
from datetime import datetime
import re
from difflib import get_close_matches

DATABASE_URL = "sqlite:///./animals.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
Session = sessionmaker(bind=engine)
Base = declarative_base()


class Animal(Base):
    __tablename__ = "animals"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)


class AnimalCreate(BaseModel):
    name: str

    @validator("name")
    def validate_name(cls, v):
        if len(v) < 2:
            raise ValueError("Name must have at least 2 characters.")
        if len(v) > 30:
            raise ValueError("Name must not exceed 30 characters.")
        if v.endswith(" "):
            raise ValueError("Name cannot end with a space.")
        if not re.match(r"^[A-Za-z\-]+$", v):
            raise ValueError("Name must contain only letters and hyphens.")
        return v


app = FastAPI()


def error(name, message):
    return {"error": name, "message": message}


@app.get("/animals/search")
def search_animals(name: str = Query(...)):
    session = Session()
    animals = session.query(Animal).all()

    matched = [a for a in animals if name.lower() in a.name.lower()]

    if not matched:
        names = [a.name for a in animals]
        fuzzy = get_close_matches(name, names, cutoff=0.5)
        matched = [a for a in animals if a.name in fuzzy]

    session.close()

    if not matched:
        raise HTTPException(404, error("SearchNotFound", "No match found"))

    return matched


@app.get("/animals")
def get_animals(sort: str | None = None,
                from_date: str | None = None,
                to_date: str | None = None):
    session = Session()
    query = session.query(Animal)

    if from_date:
        try:
            from_d = datetime.fromisoformat(from_date)
            query = query.filter(Animal.created_at >= from_d)
        except:
            raise HTTPException(400, error("InvalidDate", "Invalid from-date format"))

    if to_date:
        try:
            to_d = datetime.fromisoformat(to_date)
            query = query.filter(Animal.created_at <= to_d)
        except:
            raise HTTPException(400, error("InvalidDate", "Invalid to-date format"))

    if sort:
        if sort == "name":
            query = query.order_by(Animal.name.asc())
        elif sort == "-name":
            query = query.order_by(Animal.name.desc())
        else:
            raise HTTPException(400, error("InvalidSortParameter", "Invalid sort parameter"))

    animals = query.all()
    session.close()
    return animals


@app.get("/animals/{animal_id}")
def get_animal(animal_id: int):
    session = Session()
    animal = session.query(Animal).filter(Animal.id == animal_id).first()
    session.close()

    if not animal:
        raise HTTPException(404, error("AnimalNotFound", "Animal not found"))
    return animal


@app.post("/animals")
def create_animal(data: AnimalCreate):
    session = Session()

    if session.query(Animal).filter(Animal.name == data.name).first():
        raise HTTPException(400, error("DuplicateName", "Name already exists"))

    new_animal = Animal(name=data.name)
    session.add(new_animal)
    session.commit()
    session.refresh(new_animal)
    session.close()
    return new_animal


@app.put("/animals/{animal_id}")
def update_animal(animal_id: int, data: AnimalCreate):
    session = Session()

    animal = session.query(Animal).filter(Animal.id == animal_id).first()
    if not animal:
        raise HTTPException(404, error("AnimalNotFound", "Animal not found"))

    if session.query(Animal).filter(Animal.name == data.name).first():
        raise HTTPException(400, error("DuplicateName", "Name already taken"))

    animal.name = data.name
    session.commit()
    session.refresh(animal)
    session.close()
    return animal


@app.delete("/animals/{animal_id}")
def delete_animal(animal_id: int):
    session = Session()
    animal = session.query(Animal).filter(Animal.id == animal_id).first()

    if not animal:
        raise HTTPException(404, error("AnimalNotFound", "Animal not found"))

    session.delete(animal)
    session.commit()
    session.close()
    return {"message": "Deleted"}