"""Request/response shapes for student, teacher, admin and public endpoints."""
import re
from datetime import date

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.catalog import APPLICATION_STATUSES, PROGRAM_NAMES


# ---------- student ----------
class StudentProfile(BaseModel):
    full_name: str
    email: EmailStr
    roll_no: str
    program: str
    semester: int


class CourseOut(BaseModel):
    id: int
    code: str
    title: str
    credit_hours: int


class GradeItem(BaseModel):
    component: str
    marks: float
    max_marks: float


class CourseGrades(BaseModel):
    course_code: str
    course_title: str
    term: str
    items: list[GradeItem]
    total_marks: float
    total_max: float
    percentage: float | None


class CourseAttendance(BaseModel):
    course_code: str
    course_title: str
    classes_held: int
    present: int
    percentage: float | None


class FeeOut(BaseModel):
    term: str
    amount_due: float
    amount_paid: float
    outstanding: float
    due_date: date
    overdue: bool


# ---------- teacher ----------
class StudentInCourse(BaseModel):
    student_id: int
    roll_no: str
    full_name: str


class AttendanceRecord(BaseModel):
    student_id: int
    present: bool


class AttendanceMark(BaseModel):
    day: date
    records: list[AttendanceRecord] = Field(min_length=1, max_length=500)


class GradeUpsert(BaseModel):
    student_id: int
    component: str = Field(min_length=1, max_length=40)
    marks: float = Field(ge=0)
    max_marks: float = Field(gt=0)

    @field_validator("component")
    @classmethod
    def clean_component(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{1,40}", v):
            raise ValueError("component may only contain letters, digits and underscore")
        return v

    @field_validator("max_marks")
    @classmethod
    def marks_not_above_max(cls, v: float, info) -> float:
        if "marks" in info.data and info.data["marks"] > v:
            raise ValueError("marks cannot exceed max_marks")
        return v


class AtRiskStudent(BaseModel):
    student_id: int
    full_name: str
    roll_no: str
    grade_percentage: float | None
    attendance_percentage: float | None
    reasons: list[str]


class ClassSummary(BaseModel):
    course_code: str
    course_title: str
    students: int
    average_grade_percentage: float | None
    average_attendance_percentage: float | None
    at_risk: list[AtRiskStudent]


class WriteResult(BaseModel):
    ok: bool = True
    detail: str


# ---------- admin ----------
class DefaulterOut(BaseModel):
    student_id: int
    full_name: str
    roll_no: str
    term: str
    amount_due: float
    amount_paid: float
    outstanding: float
    due_date: date


class StatsOut(BaseModel):
    admins: int
    teachers: int
    students: int
    courses: int
    applications_pending: int
    total_fees_outstanding: float


class ActiveToggle(BaseModel):
    is_active: bool


class ApplicationOut(BaseModel):
    id: int
    applicant_name: str
    email: EmailStr
    program: str
    status: str

    model_config = {"from_attributes": True}


class ApplicationStatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        if v not in APPLICATION_STATUSES:
            raise ValueError(f"status must be one of {APPLICATION_STATUSES}")
        return v


# ---------- public ----------
class ApplicationCreate(BaseModel):
    applicant_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    program: str

    @field_validator("program")
    @classmethod
    def known_program(cls, v: str) -> str:
        if v not in PROGRAM_NAMES:
            raise ValueError("unknown program")
        return v

    @field_validator("applicant_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return " ".join(v.split())


class ProgramOut(BaseModel):
    name: str
    duration_years: int
    fee_per_semester: int
    min_marks_percent: int
    deadline: str
