from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_roles
from app.models.user import User, UserRole
from app.schemas.auth import UserResponse
from app.schemas.admin import UserRoleUpdate, UserStatusUpdate

router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
)


def get_admin_user(user_id: UUID, db: Session) -> User:
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return user


def count_active_admins(db: Session) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(
                User.role == UserRole.ADMIN,
                User.is_active.is_(True),
            )
        )
        or 0
    )


def protect_last_admin(target_user: User, db: Session) -> None:
    if (
        target_user.role == UserRole.ADMIN
        and target_user.is_active
        and count_active_admins(db) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove or deactivate the last active administrator",
        )


@router.get(
    "/users",
    response_model=list[UserResponse],
)
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    return db.scalars(select(User).order_by(User.created_at.desc())).all()


@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
)
def get_user_details(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    return get_admin_user(user_id, db)


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
)
def update_user_role(
    user_id: UUID,
    role_data: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    target_user = get_admin_user(user_id, db)

    if target_user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role",
        )

    if (
        target_user.role == UserRole.ADMIN
        and target_user.is_active
        and role_data.role != UserRole.ADMIN
    ):
        protect_last_admin(target_user, db)

    target_user.role = role_data.role

    db.commit()
    db.refresh(target_user)

    return target_user


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
)
def update_user_status(
    user_id: UUID,
    status_data: UserStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    target_user = get_admin_user(user_id, db)

    if target_user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own account status",
        )

    if target_user.is_active and not status_data.is_active:
        protect_last_admin(target_user, db)

    target_user.is_active = status_data.is_active

    db.commit()
    db.refresh(target_user)

    return target_user
