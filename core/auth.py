from typing import Annotated, Optional, Any
from jose import JWTError, jwt
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
# from fastapi.security import OAuth2PasswordBearer
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel.ext.asyncio.session import AsyncSession
from .config import settings
from .db import get_session
from crud.crud_user import fetch_user_by_username
from models.models import User

# -------------------------------------
# JWT Configuration
# -------------------------------------

SECRET_KEY = settings.SECRET_KEY.get_secret_value()
ALGORITHM = settings.ALGORITHM

ACCESS_TOKEN_EXPIRE_IN_MINS = 30

# Extracts Bearer token from the Authorization header.
# HTTPBearer provides a token-only authorization popup in the Swagger UI.

bearer_schema = HTTPBearer(
    scheme_name = "JWTBearer",
    bearerFormat = "JWT",
    auto_error = False
)

# OAuth2PasswordBearer is intentionally not used here because HTTP Bearer authentication is used rather than OAyth2 password-flow form.
# tokenUrl points to the actual login endpoint in OpenAPI documentation.
# oauth2_schema = OAuth2PasswordBearer(tokenUrl = "/api/v1/users/login")

# ------------------------------------------
# Create Access Token
# ------------------------------------------

def create_access_token(data: dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Creates a signed JWT access token.
    """

    to_encode = data.copy()

    # Calculate token expiration using the supplied duration
    # or the default access-token lifetime.
    expire = datetime.now(timezone.utc) + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes = ACCESS_TOKEN_EXPIRE_IN_MINS)
    )

    # Add expiration as a Unix timestamp.    
    to_encode.update({"exp": int(expire.timestamp())})

    # Generate and sign the JWT
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm = ALGORITHM)

    return encoded_jwt

# ---------------------------------------------
# Get Current Authenticated User
# ---------------------------------------------

async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_schema)],
    session: Annotated[AsyncSession, Depends(get_session)]    
) -> User:
    """
    Decodes and validates the JWT.
    Retrieves and returns the authenticated user.
    """

    credentials_exception = HTTPException(
        status_code = status.HTTP_401_UNAUTHORIZED,
        detail = "Could not validate credentials!",
        headers = {"WWW-Authenticate": "Bearer"}
    )

    # Ensure that a Bearer token was provided.
    if not credentials or credentials.scheme.lower() != "bearer":
        raise credentials_exception

    token = credentials.credentials

    try:
        # Decode JWT and verify its signature and expiration.
        # Require exp and sub so tokens missing these claims are rejected.
        payload = jwt.decode(
            token, 
            SECRET_KEY, 
            algorithms = [ALGORITHM],
            options = {
                "require_exp": True,
                "require_sub": True
            }
        )

        # Extract username from the subject claim.
        username = payload.get("sub")

        if not isinstance(username, str) or not username:
            raise credentials_exception
        
    except JWTError as exc:
        raise credentials_exception from exc
    # Here you would typically fetch the user from the database using the user_id
    # For example:
    # user = db.query(User).filter(User.id == user_id).first()
    # if not user:
    #     raise credentials_exception
    # return user
    
    # Retrieve the user from the database after validating the token.
    # This ensures that the user still exists in the application.
    user = await fetch_user_by_username(username, session)

    if not user:
        raise credentials_exception
    
    return user

# -----------------------------------------
# Role-Based Authentication
# -----------------------------------------

# Creates a reusable dependency for checking user roles.
# Example: Depends(role_checker(["admin", "manager"]))

def role_checker(roles: set[str] | frozenset[str] | list[str]):
    allowed_roles = frozenset(roles)

    def check_role_dependency(
            current_user: Annotated[User, Depends(get_current_user)]
    ) -> User:

        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code = status.HTTP_403_FORBIDDEN,
                detail = "User not authorized for this action!"
            )

        return current_user

    return check_role_dependency


# Dedicated dependency for administrator-only operation.
is_admin = role_checker(["admin"])