"""Public programme catalogue (static for now; the RAG knowledge base extends it later)."""
PROGRAMS = [
    {"name": "BS Computer Science", "duration_years": 4, "fee_per_semester": 85000,
     "min_marks_percent": 60, "deadline": "2027-01-31"},
    {"name": "BS Software Engineering", "duration_years": 4, "fee_per_semester": 85000,
     "min_marks_percent": 60, "deadline": "2027-01-31"},
    {"name": "BS Data Science", "duration_years": 4, "fee_per_semester": 90000,
     "min_marks_percent": 65, "deadline": "2027-01-31"},
    {"name": "BBA", "duration_years": 4, "fee_per_semester": 70000,
     "min_marks_percent": 55, "deadline": "2027-01-31"},
]
PROGRAM_NAMES = tuple(p["name"] for p in PROGRAMS)
APPLICATION_STATUSES = ("submitted", "under_review", "accepted", "rejected")
