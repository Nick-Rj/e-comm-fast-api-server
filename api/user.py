from fastapi import Depends, HTTPException, status, APIRouter
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.exc import IntegrityError
from core.db import get_session
from crud import crud_user
from schema import UserCreate, UserPublic, APIResponse, UserRoleUpdate
from core.security import verify_password, hash_password
from core.auth import create_access_token, get_current_user, is_admin
from fastapi.security import OAuth2PasswordRequestForm
from models.models import User

# For adding Dependency Injection
from typing import Annotated, Any

router = APIRouter()

# Common dependency for database session injection.
SessionDep = Annotated[AsyncSession, Depends(get_session)]

# ---------------------------------------------
# Create User (Signup)
# ---------------------------------------------

@router.post(
    "/create-user", 
    status_code = status.HTTP_201_CREATED, 
    response_model=APIResponse[UserPublic]
)
async def create_new_user(
    user_data: UserCreate,
    session: SessionDep
):
    """
    Creates a new user account.

    Checks username availability, hashes the password, and persists the user in the database.
    """

    # Checks whether the username is already registered.
    user = await crud_user.fetch_user_by_username(user_data.username, session)

    if user:
        raise HTTPException(
            status_code = status.HTTP_409_CONFLICT, 
            detail="User with same username already exists!"
        )

    hashed_password = hash_password(user_data.password)

    created_user = await crud_user.create_user(user_data, hashed_password, session)

    return APIResponse(
        message= "User signed up sucessfully!", 
        data= created_user
        )

# -------------------------------------
# Fetch User by ID
# -------------------------------------

@router.get("/id/{user_id}", response_model = APIResponse[UserPublic])
async def get_user_by_id(
    user_id: int, 
    session: SessionDep
):
    """
    Fetches user details using the user's primary key, i.e., user_id.
    """
    user_data = await crud_user.fetch_user_by_id(user_id, session)

    if not user_data:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND, 
            detail=f"User with user ID {user_id} not found!"
        )

    return APIResponse(
        message = "User data fetched sucessfully!", 
        data = user_data
    )

# -------------------------------------
# Fetch User by Username
# -------------------------------------

@router.get("/username/{username}", response_model = APIResponse[UserPublic])
async def get_user_by_username(
    username: str, 
    session: SessionDep
):
    """
    Fetches user details using their username.
    """
    
    user_data = await crud_user.fetch_user_by_username(username, session)

    if not user_data:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND, 
            detail = f"User with username {username} not found!"
        )

    return APIResponse(
        message = "User data fetched sucessfully!", 
        data = user_data
    )

# ---------------------------------------
# Update User Role
# ---------------------------------------

@router.put("/update-role", response_model = APIResponse[UserPublic])
async def update_user_role(
    # Ensures the user must be authenticated and have the admin role.
    _: Annotated[User, Depends(is_admin)],
    user_data: UserRoleUpdate,
    session: SessionDep
):
    """
    Updates an existing user's role.
    Only authenticated administrators can perform this operation.
    """

    # Define the roles supported by the application.
    allowed_roles = {"admin", "customer"}

    if user_data.role not in allowed_roles:
        raise HTTPException(
            status_code = status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail = f"Invalid role. Allowed roles: {', '.join(sorted(allowed_roles))}" 
        )

    # Update the existing user directly through the CRUD layer.
    updated_user = await crud_user.update_user_role(user_data, session)

    if updated_user is None:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail = f"User with username {user_data.username} not found!"
        )

    return APIResponse(
        message = "User role updated successfully!",
        data = updated_user
    )

# -------------------------------------
# User Login
# -------------------------------------

@router.post("/login", response_model = dict[str, Any])
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep
):
    """
    Authenticates the user and generates a JWT access token.
    """

    # Retrieves user using the supplied username.
    user = await crud_user.fetch_user_by_username(form_data.username, session)

    # Validating existing user and verifying password.
    if not user or not verify_password(form_data.password, user.password):
        raise HTTPException(
            status_code = status.HTTP_401_UNAUTHORIZED,
            detail = "Incorrect Username or Password entered!",
            headers= {"WWW-Authenticate": "Bearer"}
        )
    
    # Generate JWT using the authenticated user's identity.
    access_token = create_access_token(data = {"sub": user.username})

    return {"access_token": access_token, "token_type": "bearer", "data" : user.model_dump(exclude="password")}

# -----------------------------------------
# Get Current Authenticated User
# -----------------------------------------

@router.get("/current_session", response_model = UserPublic)
async def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)]
):
    """
    Retrieves details of the currently authenticated user.
    """
    return current_user