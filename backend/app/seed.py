"""Create demo data for all roles. Safe to run twice (skips if data exists).

Run:  docker compose exec backend python -m app.seed
Demo accounts share one password (SEED_PASSWORD env var). Demo data only!
"""
import os
import random
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import (
    Attendance, Course, Enrollment, Fee, Grade, Role, Student, Teacher, User,
)

TERM = "Fall-2026"


def seed_db(db: Session, password: str) -> bool:
    """Fill the database with demo data. Returns False if users already exist."""
    pw_hash = hash_password(password)  # hash once; fine for demo accounts
    random.seed(42)  # reproducible data

    if db.scalar(select(User.id).limit(1)):
        return False

    # Admin
    db.add(User(email="admin@campus.edu", password_hash=pw_hash,
                full_name="Ayesha Admin", role=Role.admin))

    # Teachers
    teachers = []
    for i, (name, dept) in enumerate(
        [("Dr. Hassan Raza", "Computer Science"), ("Dr. Sara Khan", "Mathematics")], 1
    ):
        u = User(email=f"teacher{i}@campus.edu", password_hash=pw_hash,
                 full_name=name, role=Role.teacher)
        t = Teacher(user=u, department=dept)
        db.add(t)
        teachers.append(t)
    db.flush()

    # Courses
    courses = [
        Course(code="CS301", title="Artificial Intelligence", credit_hours=3, teacher_id=teachers[0].id),
        Course(code="CS205", title="Database Systems", credit_hours=3, teacher_id=teachers[0].id),
        Course(code="MT201", title="Linear Algebra", credit_hours=3, teacher_id=teachers[1].id),
        Course(code="MT305", title="Probability and Statistics", credit_hours=3, teacher_id=teachers[1].id),
    ]
    db.add_all(courses)
    db.flush()

    # Students (with enrollments, grades, attendance, fees)
    names = ["Ali Ahmed", "Fatima Noor", "Usman Tariq", "Zainab Malik", "Bilal Hussain",
             "Hira Saeed", "Omar Farooq", "Maryam Iqbal"]
    for i, name in enumerate(names, 1):
        u = User(email=f"student{i}@campus.edu", password_hash=pw_hash,
                 full_name=name, role=Role.student)
        s = Student(user=u, roll_no=f"2024-CS-{i:03d}", program="BS Computer Science", semester=5)
        db.add(s)
        db.flush()

        paid_ratio = random.choice([1.0, 1.0, 0.5, 0.0])  # some defaulters for admin demo
        db.add(Fee(student_id=s.id, term=TERM, amount_due=85000,
                   amount_paid=85000 * paid_ratio, due_date=date(2026, 10, 15)))

        for c in courses:
            e = Enrollment(student_id=s.id, course_id=c.id, term=TERM)
            db.add(e)
            db.flush()
            for comp, mx in [("quiz1", 10), ("midterm", 30)]:
                db.add(Grade(enrollment_id=e.id, component=comp,
                             marks=round(random.uniform(0.4, 0.98) * mx, 1), max_marks=mx))
            attend_rate = random.choice([0.95, 0.85, 0.7])
            for d in range(20):
                db.add(Attendance(enrollment_id=e.id, day=date(2026, 9, 1) + timedelta(days=d),
                                  present=random.random() < attend_rate))

    db.commit()
    return True


def seed() -> None:
    password = os.getenv("SEED_PASSWORD", "Demo@12345")
    with SessionLocal() as db:
        if seed_db(db, password):
            print("Seeded: 1 admin, 2 teachers, 8 students, 4 courses.")
            print(f"Demo login password for all accounts: {password}")
        else:
            print("Database already has users, skipping seed.")


if __name__ == "__main__":
    seed()
