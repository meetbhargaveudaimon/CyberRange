from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.auth import UserResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.get("/learner-area")
def learner_area(
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
):
    return {
        "message": "Welcome to the learner area",
        "user": current_user.full_name,
        "role": current_user.role.value,
    }


@router.get("/instructor-area")
def instructor_area(
    current_user: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
):
    return {
        "message": "Welcome to the instructor area",
        "user": current_user.full_name,
        "role": current_user.role.value,
    }


@router.get("/admin-area")
def admin_area(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    return {
        "message": "Welcome to the admin area",
        "user": current_user.full_name,
        "role": current_user.role.value,
    }
