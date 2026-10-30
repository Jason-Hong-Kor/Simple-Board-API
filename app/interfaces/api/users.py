from fastapi import APIRouter, Depends, status

from app.application.user.sign_up import SignUp
from app.interfaces.api.deps import get_sign_up
from app.interfaces.schemas.user import SignUpRequest, UserResponse

router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="signUp",
    response_model=UserResponse,
)
def sign_up(body: SignUpRequest, use_case: SignUp = Depends(get_sign_up)) -> UserResponse:
    user = use_case.execute(body.email, body.password, body.fullname)
    return UserResponse.from_entity(user)
