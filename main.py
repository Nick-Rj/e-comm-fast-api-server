from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from api import user, product, category, review
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from core.db import engine


# ----------------------------------------
# Application Lifespan
# ----------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages application startup and shutdown events.
    """

    # Application startup
    yield

    # Dispose the database connection pool during shutdown.
    await engine.dispose()

# ---------------------------------------
# FastAPI Application
# ---------------------------------------    

app = FastAPI(
    title = "E-commerce App",
    description = "Product Catalog and Inventory Management API",
    version = "1.0.0",
    lifespan = lifespan
)

# ---------------------------------------
# Custom Validation Exception Handler
# ---------------------------------------

async def validation_exception_handler(request: Request, exec: RequestValidationError):
    """
    Handles request validation errors and returns a simplified response.
    """

    custom_errors = []

    for error_details in exec.errors():
        error_loc = "->".join(str(part) for part in error_details["loc"])
        root_cause = error_details["msg"]
        custom_errors.append({"field": error_loc, "message": root_cause})

    return JSONResponse(
        status_code = status.HTTP_422_UNPROCESSABLE_CONTENT,
        content = {"validation_issues": custom_errors}
    )    

app.add_exception_handler(RequestValidationError, validation_exception_handler)

# --------------------------------------
# API Router Registration
# --------------------------------------

app.include_router(user.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(category.router, prefix="/api/v1/categories", tags=["Categories"])
app.include_router(product.router, prefix='/api/v1/products', tags=["Products"])
app.include_router(review.router, prefix="/api/v1/reviews", tags=["Reviews"])

# --------------------------------------
# CORS Configuration
# --------------------------------------

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins = origins,
    # False because Bearer token is used for authentication.
    allow_credentials = False,
    allow_methods = ["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers = ["Authorization", "Content-Type"],
)

# ---------------------------------------------
# Root Endpoint
#----------------------------------------------

@app.get('/', tags=["Root"])
def read_root():
    """
    A simple root endpoint to confirm that the API is running.
    """
    return {'message':"Welcome to the E-commerce API!"}