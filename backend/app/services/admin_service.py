"""Admin operations: analytics, user activation, applications."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequest, NotFound
from app.models import Application, Course, Fee, Role, Student, User
from app.schemas.portal import DefaulterOut, StatsOut
from app.services import auth_service
from app.services.audit import audit
from app.services.common import ensure_role


def fee_defaulters(db: Session, actor: User, term: str | None = None) -> list[DefaulterOut]:
    ensure_role(actor, Role.admin)
    stmt = (select(Fee, Student, User)
            .join(Student, Student.id == Fee.student_id)
            .join(User, User.id == Student.user_id)
            .where(Fee.amount_paid < Fee.amount_due)
            .order_by((Fee.amount_due - Fee.amount_paid).desc()))
    if term:
        stmt = stmt.where(Fee.term == term)
    return [DefaulterOut(student_id=s.id, full_name=u.full_name, roll_no=s.roll_no, term=f.term,
                         amount_due=f.amount_due, amount_paid=f.amount_paid,
                         outstanding=f.amount_due - f.amount_paid, due_date=f.due_date)
            for f, s, u in db.execute(stmt).all()]


def stats(db: Session, actor: User) -> StatsOut:
    ensure_role(actor, Role.admin)
    count_role = lambda r: db.scalar(select(func.count()).select_from(User).where(User.role == r)) or 0  # noqa: E731
    outstanding = db.scalar(select(func.coalesce(func.sum(Fee.amount_due - Fee.amount_paid), 0))
                            .where(Fee.amount_paid < Fee.amount_due)) or 0
    pending = db.scalar(select(func.count()).select_from(Application)
                        .where(Application.status.in_(["submitted", "under_review"]))) or 0
    return StatsOut(admins=count_role(Role.admin), teachers=count_role(Role.teacher),
                    students=count_role(Role.student),
                    courses=db.scalar(select(func.count()).select_from(Course)) or 0,
                    applications_pending=pending, total_fees_outstanding=float(outstanding))


def set_user_active(db: Session, actor: User, user_id: int, active: bool) -> User:
    ensure_role(actor, Role.admin)
    if user_id == actor.id:
        raise BadRequest("you cannot change your own active status")
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("user not found")
    user.is_active = active
    db.commit()
    if not active:
        auth_service.revoke_all_for_user(db, user.id)  # kill existing sessions
    audit(db, user_id=actor.id, role=actor.role.value, action="admin:set_user_active",
          status="allowed", arguments={"target_user_id": user_id, "is_active": active})
    return user


def list_applications(db: Session, actor: User, status: str | None = None) -> list[Application]:
    ensure_role(actor, Role.admin)
    stmt = select(Application).order_by(Application.id.desc()).limit(200)
    if status:
        stmt = stmt.where(Application.status == status)
    return list(db.scalars(stmt).all())


def update_application_status(db: Session, actor: User, application_id: int, status: str) -> Application:
    ensure_role(actor, Role.admin)
    app_row = db.get(Application, application_id)
    if app_row is None:
        raise NotFound("application not found")
    old = app_row.status
    app_row.status = status
    db.commit()
    audit(db, user_id=actor.id, role=actor.role.value, action="admin:update_application",
          status="allowed", arguments={"application_id": application_id, "old": old, "new": status})
    return app_row
