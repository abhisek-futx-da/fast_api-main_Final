"""FastAPI E-Commerce Platform Application."""

from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.responses import JSONResponse
from .authorize import (
    get_current_user,
    get_current_admin,
    create_access_token,
    get_current_user_id,
    get_current_user_or_admin,
)
from typing import List, Optional, Tuple
import logging
from datetime import datetime, timedelta
from pydantic import BaseModel, EmailStr
from fastapi.security import OAuth2PasswordRequestForm

# Pagination validation helper
def validate_pagination(skip: int = 0, limit: int = 100) -> Tuple[int, int]:
    """Validate and normalize pagination parameters."""
    if skip < 0:
        skip = 0
    if limit > 1000:
        limit = 1000
    if limit < 1:
        limit = 1
    return skip, limit


from . import crud, models, schemas
from sqlalchemy.orm import Session
from .database import get_db
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# outh2=Outh2PasswordBearer

app = FastAPI(
    title="E-Commerce Platform API",
    description="A comprehensive e-commerce platform built with FastAPI, SQLAlchemy, and PostgreSQL",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Custom OpenAPI schema to ensure both OAuth2 schemes are properly registered
from fastapi.openapi.utils import get_openapi


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    # Ensure components and securitySchemes exist
    if "components" not in openapi_schema:
        openapi_schema["components"] = {}
    if "securitySchemes" not in openapi_schema["components"]:
        openapi_schema["components"]["securitySchemes"] = {}

    # Clear and set both schemes explicitly with unique names
    security_schemes = {}

    # User OAuth2 scheme
    security_schemes["OAuth2PasswordBearer"] = {
        "type": "oauth2",
        "flows": {"password": {"tokenUrl": "/auth/login", "scopes": {}}},
        "description": "User authentication - use your email as username",
    }

    # Admin OAuth2 scheme with unique name
    security_schemes["OAuth2PasswordBearerAdmin"] = {
        "type": "oauth2",
        "flows": {"password": {"tokenUrl": "/auth/admin-login", "scopes": {}}},
        "description": "Admin authentication - use your admin email/username",
    }

    openapi_schema["components"]["securitySchemes"] = security_schemes
    
    # Explicitly mark security schemes for endpoints in Swagger UI
    if "paths" in openapi_schema:
        for path, path_item in openapi_schema["paths"].items():
            if path_item:
                # Identify admin endpoints (excluding POST /admins/ which is for creating admins)
                is_admin_endpoint = False
                
                # GET /admins/ - list admins (requires admin auth)
                if path == "/admins/" and "get" in path_item:
                    is_admin_endpoint = True
                # Other /admins/ endpoints (PUT, DELETE, GET by ID)
                elif path.startswith("/admins/") and path != "/admins/":
                    is_admin_endpoint = True
                # All /admin/* endpoints
                elif path.startswith("/admin/"):
                    is_admin_endpoint = True
                # Statistics endpoints
                elif path.startswith("/statistics/"):
                    is_admin_endpoint = True
                
                if is_admin_endpoint:
                    for method in ["get", "post", "put", "delete", "patch"]:
                        if method in path_item:
                            # Explicitly set admin security scheme for Swagger UI
                            path_item[method]["security"] = [{"OAuth2PasswordBearerAdmin": []}]
                
                # Mark /users/ endpoint to accept both user and admin authentication
                if path == "/users/" and "get" in path_item:
                    # Allow both user and admin schemes
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark other user endpoints with user security scheme (if they require auth and aren't already marked)
                user_endpoints_requiring_auth = [
                    "/users/{user_id}",
                    "/orders/",
                    "/orders/{order_id}",
                    "/cart/",
                    "/cart/items/",
                    "/reviews/",
                    "/payments/",
                    "/shipping/",
                ]
                
                # Check if this is a user endpoint (but not an admin endpoint)
                # Exclude /users/{user_id}/cart as it's handled separately
                is_user_endpoint = False
                if path != "/users/{user_id}/cart":  # Skip cart endpoint - handled separately
                    for user_ep in user_endpoints_requiring_auth:
                        # Exact match
                        if path == user_ep:
                            is_user_endpoint = True
                            break
                        # Path parameter matching (e.g., /users/{user_id} matches /users/123)
                        if "{user_id}" in user_ep:
                            base_path = user_ep.replace("{user_id}", "")
                            if path.startswith(base_path) and path != base_path and path != "/users/":
                                is_user_endpoint = True
                                break
                        if "{order_id}" in user_ep:
                            base_path = user_ep.replace("{order_id}", "")
                            if path.startswith(base_path) and path != base_path:
                                is_user_endpoint = True
                                break
                
                if is_user_endpoint and not is_admin_endpoint:
                    for method in ["get", "post", "put", "delete", "patch"]:
                        if method in path_item:
                            # Explicitly set user security scheme for Swagger UI
                            path_item[method]["security"] = [{"OAuth2PasswordBearer": []}]
                
                # Mark /users/{user_id}/cart endpoint to accept both user and admin authentication
                # This must come AFTER the user_endpoints_requiring_auth loop to avoid being overwritten
                if path == "/users/{user_id}/cart" and "get" in path_item:
                    # Allow both user and admin schemes (admins can view any user's cart)
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark cart endpoints to accept both user and admin authentication
                if path == "/cart/items/" and "post" in path_item:
                    # Allow both user and admin schemes
                    path_item["post"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                if path == "/cart/{cart_id}/items/" and "get" in path_item:
                    # Allow both user and admin schemes
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                if path == "/cart/{cart_id}/items/{product_id}" and "delete" in path_item:
                    # Allow both user and admin schemes
                    path_item["delete"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                if path == "/cart/items/{cart_item_id}" and "delete" in path_item:
                    # Allow both user and admin schemes
                    path_item["delete"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark POST /orders/ to accept both user and admin authentication
                if path == "/orders/" and "post" in path_item:
                    # Allow both user and admin schemes (admins can create orders for any user)
                    path_item["post"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark GET /orders/{order_id} to accept both user and admin authentication
                if path == "/orders/{order_id}" and "get" in path_item:
                    # Allow both user and admin schemes (admins can view any order)
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark GET /users/{user_id}/orders/ to accept both user and admin authentication
                if path == "/users/{user_id}/orders/" and "get" in path_item:
                    # Allow both user and admin schemes (admins can view any user's orders)
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark GET /orders/{order_id}/items/ to accept both user and admin authentication
                if path == "/orders/{order_id}/items/" and "get" in path_item:
                    # Allow both user and admin schemes (admins can view items from any order)
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark POST /payments/ to accept both user and admin authentication
                if path == "/payments/" and "post" in path_item:
                    # Allow both user and admin schemes (admins can create payments for any order)
                    path_item["post"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark GET /payments/{payment_id} to accept both user and admin authentication
                if path == "/payments/{payment_id}" and "get" in path_item:
                    # Allow both user and admin schemes (admins can view any payment)
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark POST /reviews/ to accept both user and admin authentication
                if path == "/reviews/" and "post" in path_item:
                    # Allow both user and admin schemes (admins can create reviews for any user)
                    path_item["post"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark POST /shipping/ to accept both user and admin authentication
                if path == "/shipping/" and "post" in path_item:
                    # Allow both user and admin schemes (admins can create shipping for any order)
                    path_item["post"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
                
                # Mark GET /shipping/{shipment_id} to accept both user and admin authentication
                if path == "/shipping/{shipment_id}" and "get" in path_item:
                    # Allow both user and admin schemes (admins can view any shipping record)
                    path_item["get"]["security"] = [
                        {"OAuth2PasswordBearer": []},
                        {"OAuth2PasswordBearerAdmin": []}
                    ]
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


# Root endpoint
@app.get("/", response_model=dict)
def read_root():
    """Welcome message."""
    return {
        "message": "Welcome to E-Commerce Platform API",
        "description": "A comprehensive e-commerce platform built with FastAPI, SQLAlchemy, and PostgreSQL",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
    }


# Health check endpoint
@app.get("/health", response_model=dict)
def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "message": "E-Commerce API is running"}


@app.get("/test-auth")
def test_auth_endpoint():
    """Test authentication endpoint."""
    try:
        # Test JWT creation (now from authorize.py)
        test_token = create_access_token(data={"sub": "1"})
        return {"message": "Auth system working", "test_token": test_token}
    except Exception as e:
        return {"error": str(e)}


@app.get("/admin-creation-info")
def admin_creation_info():
    """Get information about admin creation requirements."""
    admin_secret_set = os.environ.get("ADMIN_CREATION_SECRET") is not None
    default_secret = "default-admin-secret-change-me"
    expected_secret = os.environ.get("ADMIN_CREATION_SECRET", default_secret)
    
    return {
        "message": "Admin creation - secret_key is optional",
        "secret_configured": admin_secret_set,
        "expected_secret": expected_secret,
        "note": "If you provide 'secret_key', it must match the value above. Otherwise, you can omit it entirely.",
        "request_format": {
            "username": "string (required)",
            "email": "valid email (required)",
            "password": "string (required)",
            "secret_key": f"string (optional) - if provided, use: '{expected_secret}'",
            "role": "string (optional, default: 'admin')",
    f        "is_active": "boolean (optional, default: true)"
        },
        "example_with_secret": {
            "username": "admin_user",
            "email": "admin@example.com",
            "password": "your_password",
            "secret_key": expected_secret,
            "role": "admin",
            "is_active": True
        },
        "example_without_secret": {
            "username": "admin_user",
            "email": "admin@example.com",
            "password": "your_password",
            "role": "admin",
            "is_active": True
        }
    }


# ==================== ADMIN ENDPOINTS ====================


# Special model for admin creation
class AdminCreateWithKey(BaseModel):
    username: str
    email: EmailStr
    role: str = "admin"
    is_active: bool = True
    password: str
    secret_key: Optional[str] = None  # Optional: if provided, must match ADMIN_CREATION_SECRET environment variable


@app.post("/admins/", response_model=schemas.Admin, status_code=status.HTTP_201_CREATED)
def create_admin(admin: AdminCreateWithKey, db: Session = Depends(get_db)):
    """Create a new admin. Secret key is optional - if provided, it must match ADMIN_CREATION_SECRET.
    
    If ADMIN_CREATION_SECRET environment variable is not set, secret_key is optional and admin can be created without it.
    If ADMIN_CREATION_SECRET is set, you can provide secret_key with that value, or omit it entirely.
    """
    # Get the expected secret from environment or use default
    env_secret = os.environ.get("ADMIN_CREATION_SECRET")
    ADMIN_CREATION_SECRET = (env_secret if env_secret else "default-admin-secret-change-me").strip()
    
    # If secret_key is provided, validate it; otherwise allow creation (for development ease)
    if admin.secret_key is not None and admin.secret_key != "":
        provided_secret = str(admin.secret_key).strip()
        
        # Validate secret key matches
        if provided_secret != ADMIN_CREATION_SECRET:
            logger.warning(
                f"Admin creation failed - Secret mismatch for username: {admin.username}. "
                f"Provided: '{provided_secret[:10]}...' (length: {len(provided_secret)}), "
                f"Expected: '{ADMIN_CREATION_SECRET[:10]}...' (length: {len(ADMIN_CREATION_SECRET)})"
            )
            error_msg = (
                f"Invalid secret key for admin creation. "
                f"Expected secret key length: {len(ADMIN_CREATION_SECRET)}, "
                f"Provided secret key length: {len(provided_secret)}. "
                f"Visit GET /admin-creation-info to see the exact secret_key value you need to use."
            )
            raise HTTPException(status_code=403, detail=error_msg)
        else:
            logger.info(f"Admin creation with valid secret key for username: {admin.username}")
    else:
        # No secret key provided - allow creation (for development)
        logger.info(f"Admin creation without secret key for username: {admin.username}")

    # Check for existing username
    existing_username = crud.get_admin_by_username(db, admin.username)
    if existing_username:
        raise HTTPException(status_code=400, detail="Username already exists")

    # Check for existing email
    existing_email = (
        db.query(models.Admin).filter(models.Admin.email == admin.email).first()
    )
    if existing_email:
        raise HTTPException(status_code=400, detail="Email already exists")

    # Construct schemas.AdminCreate and pass to crud layer
    admin_data = schemas.AdminCreate(
        username=admin.username,
        email=admin.email,
        role=admin.role,
        is_active=admin.is_active,
        password=admin.password,
    )
    try:
        return crud.create_admin(db=db, admin=admin_data)
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to create admin: {str(e)}")


@app.get("/admins/", response_model=List[schemas.Admin])
def list_admins(
    skip: int = 0,
    limit: int = 100,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """List all admins. Admin only."""
    skip, limit = validate_pagination(skip, limit)
    return crud.get_admins(db, skip=skip, limit=limit)


@app.get("/admins/{admin_id}", response_model=schemas.Admin)
def get_admin(
    admin_id: int,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get admin by ID. Admin only."""
    target_admin = crud.get_admin(db, admin_id)
    if not target_admin:
        raise HTTPException(status_code=404, detail="Admin not found")
    return target_admin


@app.put("/admins/{admin_id}", response_model=schemas.Admin)
def update_admin(
    admin_id: int,
    payload: schemas.AdminUpdate,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update admin. Admin only."""
    target_admin = crud.update_admin(db, admin_id, payload)
    if not target_admin:
        raise HTTPException(status_code=404, detail="Admin not found")
    return target_admin


@app.delete("/admins/{admin_id}", response_model=schemas.Admin)
def delete_admin(
    admin_id: int,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Delete admin. Admin only."""
    target_admin = crud.delete_admin(db, admin_id)
    if not target_admin:
        raise HTTPException(status_code=404, detail="Admin not found")
    return target_admin


# ==================== USER ENDPOINTS ====================


@app.post("/users/", response_model=schemas.User, status_code=status.HTTP_201_CREATED)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """Create a new user with proper password hashing."""
    try:
        db_user = crud.get_user_by_email(db, email=user.email)
        if db_user:
            raise HTTPException(status_code=400, detail="Email already registered")
        return crud.create_user(db=db, user=user)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating user: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create user: {str(e)}")


# LoginRequest is no longer needed for /auth/login


@app.post("/auth/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
):
    """Login user using OAuth2PasswordRequestForm (expects x-www-form-urlencoded, not JSON). The 'username' field must be the user's email."""
    user = crud.get_user_by_email(db, email=form_data.username)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not crud.verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid password")
    access_token = create_access_token(data={"sub": str(user.user_id)})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.user_id,
    }


class LoginJSON(BaseModel):
    username: str
    password: str


@app.post("/auth/login-json")
def login_user_json(payload: LoginJSON, db: Session = Depends(get_db)):
    """Login user using application/json body (username=email)."""
    user = crud.get_user_by_email(db, email=payload.username)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not crud.verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid password")
    access_token = create_access_token(data={"sub": str(user.user_id)})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.user_id,
    }


@app.post("/auth/admin-login")
def login_admin(
    form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
):
    """Login admin using form data (username=email)."""
    admin = crud.get_admin_by_username(db, username=form_data.username)
    if not admin:
        raise HTTPException(status_code=401, detail="Admin not found")
    if not crud.verify_password(form_data.password, admin.password_hash):
        raise HTTPException(status_code=401, detail="Invalid password")
    access_token = create_access_token(data={"sub": str(admin.admin_id)})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "admin_id": admin.admin_id,
        "role": admin.role,
    }


@app.post("/auth/admin-login-json")
def login_admin_json(payload: LoginJSON, db: Session = Depends(get_db)):
    """Login admin using JSON (username=email)."""
    admin = crud.get_admin_by_username(db, username=payload.username)
    if not admin:
        raise HTTPException(status_code=401, detail="Admin not found")
    if not crud.verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=401, detail="Invalid password")
    access_token = create_access_token(data={"sub": str(admin.admin_id)})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "admin_id": admin.admin_id,
        "role": admin.role,
    }


@app.get("/users/", response_model=List[schemas.User])
def read_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get all users with pagination (auth required - accepts user or admin)."""
    current_user, current_admin = auth
    
    # Both user and admin can access this endpoint
    skip, limit = validate_pagination(skip, limit)
    users = crud.get_users(db, skip=skip, limit=limit)
    return users


@app.get("/users/{user_id}", response_model=schemas.User)
def read_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Get a specific user by ID."""
    if current_user.user_id != user_id:
        raise HTTPException(
            status_code=403, detail="Not authorized to access this user"
        )
    db_user = crud.get_user(db, user_id=user_id)
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


@app.put("/users/{user_id}", response_model=schemas.User)
def update_user(
    user_id: int,
    user: schemas.UserUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.user_id != user_id:
        raise HTTPException(
            status_code=403, detail="Not authorized to update this user"
        )
    db_user = crud.update_user(db, user_id=user_id, user_update=user)
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


@app.delete("/users/{user_id}", response_model=schemas.User)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Delete a user (soft delete)."""
    if current_user.user_id != user_id:
        raise HTTPException(
            status_code=403, detail="Not authorized to delete this user"
        )
    db_user = crud.delete_user(db, user_id=user_id)
    if db_user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user


# ==================== CATEGORY ENDPOINTS ====================


@app.post(
    "/categories/", response_model=schemas.Category, status_code=status.HTTP_201_CREATED
)
def create_category(category: schemas.CategoryCreate, db: Session = Depends(get_db)):
    """Create a new category."""
    return crud.create_category(db=db, category=category)


@app.get("/categories/", response_model=List[schemas.Category])
def read_categories(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all categories."""
    skip, limit = validate_pagination(skip, limit)
    return crud.get_categories(db, skip=skip, limit=limit)


@app.get("/categories/{category_id}", response_model=schemas.Category)
def read_category(category_id: int, db: Session = Depends(get_db)):
    """Get a specific category by ID."""
    db_category = crud.get_category(db, category_id=category_id)
    if db_category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return db_category


# ==================== PRODUCT ENDPOINTS ====================


@app.post(
    "/products/", response_model=schemas.Product, status_code=status.HTTP_201_CREATED
)
def create_product(
    product: schemas.ProductCreate,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Create a new product. (Admin required)"""
    return crud.create_product(db=db, product=product)


@app.get("/products/", response_model=List[schemas.Product])
def read_products(
    skip: int = 0,
    limit: Optional[int] = None,
    category_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """Get all products with optional category filter. Returns all products by default if limit is not specified."""
    # Validate skip parameter
    if skip < 0:
        skip = 0
    
    # If limit is provided, validate it
    if limit is not None:
        if limit < 1:
            limit = None  # Invalid limit means return all
        elif limit > 10000:
            limit = 10000  # Cap at reasonable maximum
    
    return crud.get_products(db, skip=skip, limit=limit, category_id=category_id)


@app.get("/products/search/", response_model=List[schemas.Product])
def search_products(
    q: str, skip: int = 0, limit: int = 100, db: Session = Depends(get_db)
):
    """Search products by name or description."""
    skip, limit = validate_pagination(skip, limit)
    return crud.search_products(db, search_term=q, skip=skip, limit=limit)


@app.get("/products/{product_id}", response_model=schemas.Product)
def read_product(product_id: int, db: Session = Depends(get_db)):
    """Get a specific product by ID."""
    db_product = crud.get_product(db, product_id=product_id)
    if db_product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return db_product


# ==================== INVENTORY ENDPOINTS ====================


# Admin Product Management
@app.get("/admin/products/", response_model=List[schemas.Product])
def admin_get_products(
    skip: int = 0,
    limit: int = 100,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get all products. Admin only."""
    skip, limit = validate_pagination(skip, limit)
    return crud.get_products(db, skip=skip, limit=limit)


@app.post(
    "/admin/products/",
    response_model=schemas.Product,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_product(
    product: schemas.ProductCreate,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Create a new product. Admin only."""
    return crud.create_product(db=db, product=product)


@app.get("/admin/products/{product_id}", response_model=schemas.Product)
def admin_get_product(
    product_id: int,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get a specific product by ID. Admin only."""
    db_product = crud.get_product(db, product_id=product_id)
    if db_product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return db_product


@app.put("/admin/products/{product_id}", response_model=schemas.Product)
def admin_update_product(
    product_id: int,
    product_update: schemas.ProductUpdate,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update a product. Admin only."""
    db_product = crud.update_product(db, product_id, product_update)
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")
    return db_product


@app.delete("/admin/products/{product_id}")
def admin_delete_product(
    product_id: int,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Delete a product. Admin only."""
    success = crud.delete_product(db, product_id)
    if not success:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"message": "Product deleted successfully"}


# Admin Inventory Management
@app.post("/admin/inventory/{product_id}/set", response_model=schemas.Product)
def admin_set_inventory(
    product_id: int,
    new_stock: int = 0,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Set product stock. Admin only."""
    product = crud.set_product_stock(db, product_id, new_stock)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.post("/admin/inventory/{product_id}/increment", response_model=schemas.Product)
def admin_increment_inventory(
    product_id: int,
    delta: int = 0,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Increment product stock. Admin only."""
    product = crud.increment_product_stock(db, product_id, delta)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


# Admin User Management
@app.get("/admin/users/", response_model=List[schemas.User])
def admin_get_users(
    skip: int = 0,
    limit: int = 100,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get all users. Admin only."""
    skip, limit = validate_pagination(skip, limit)
    return crud.get_users(db, skip=skip, limit=limit)


@app.delete("/admin/users/{user_id}")
def admin_delete_user(
    user_id: int,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Delete a user. Admin only."""
    success = crud.delete_user_hard(db, user_id)
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User deleted successfully"}


@app.put("/admin/users/{user_id}/status")
def admin_update_user_status(
    user_id: int,
    is_active: bool,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update user active status. Admin only."""
    user = crud.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = is_active
    db.commit()
    db.refresh(user)
    return {
        "message": f"User {'activated' if is_active else 'deactivated'} successfully"
    }


# Admin Review Management
@app.get("/admin/reviews/", response_model=List[schemas.Review])
def admin_get_reviews(
    skip: int = 0,
    limit: int = 100,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get all reviews. Admin only."""
    skip, limit = validate_pagination(skip, limit)
    return crud.get_reviews(db, skip=skip, limit=limit)


@app.delete("/admin/reviews/{review_id}")
def admin_delete_review(
    review_id: int,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Delete a review. Admin only."""
    success = crud.delete_review(db, review_id)
    if not success:
        raise HTTPException(status_code=404, detail="Review not found")
    return {"message": "Review deleted successfully"}


# Admin Pricing Management
@app.put("/admin/pricing/{product_id}")
def admin_update_product_price(
    product_id: int,
    new_price: float,
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Update product price. Admin only."""
    product = crud.get_product(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    product.price = new_price
    db.commit()
    db.refresh(product)
    return {"message": f"Product price updated to ${new_price}", "product": product}


# ==================== CART ENDPOINTS ====================


@app.get("/users/{user_id}/cart", response_model=schemas.Cart)
def get_user_cart(
    user_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get user's cart. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # If admin is accessing, allow it (admins can view any user's cart)
    # If user is accessing, verify they can only access their own cart
    if current_user is not None:
        if current_user.user_id != user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to access this cart"
            )
    # Admin can access any user's cart, so no check needed
    
    try:
        cart = crud.get_or_create_cart(db, user_id=user_id)
        return cart
    except ValueError as e:
        # User doesn't exist or is inactive
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.error(f"Error getting/creating cart: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get/create cart: {str(e)}")


@app.post(
    "/cart/items/", response_model=schemas.CartItem, status_code=status.HTTP_201_CREATED
)
def add_to_cart(
    cart_item: schemas.CartItemCreate,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Add a product to cart. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    cart = crud.get_cart(db, cart_item.cart_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    # If user is accessing, verify ownership
    # Admins can add items to any cart
    if current_user is not None:
        if cart.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to add items to this cart"
            )
    # Admin can add items to any cart, so no check needed
    
    try:
        return crud.add_to_cart(db=db, cart_item=cart_item)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/cart/{cart_id}/items/", response_model=List[schemas.CartItem])
def get_cart_items(
    cart_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get all items in a cart. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    cart = crud.get_cart(db, cart_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    # If user is accessing, verify ownership
    # Admins can view items in any cart
    if current_user is not None:
        if cart.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to access this cart"
            )
    # Admin can view any cart, so no check needed
    
    return crud.get_cart_items(db, cart_id=cart_id)


@app.delete("/cart/{cart_id}/items/{product_id}")
def delete_cart_item(
    cart_id: int,
    product_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Delete a cart item by cart_id and product_id. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    cart = crud.get_cart(db, cart_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    # If user is accessing, verify ownership
    # Admins can delete items from any cart
    if current_user is not None:
        if cart.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to delete items from this cart"
            )
    # Admin can delete items from any cart, so no check needed
    
    success = crud.delete_cart_item(db, cart_id=cart_id, product_id=product_id)
    if not success:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return {"message": "Cart item deleted successfully"}


@app.delete("/cart/items/{cart_item_id}")
def delete_cart_item_by_id(
    cart_item_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Delete a cart item by cart_item_id. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # Get the cart item to verify ownership
    cart_item = (
        db.query(models.CartItem)
        .filter(models.CartItem.cart_item_id == cart_item_id)
        .first()
    )
    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    
    cart = crud.get_cart(db, cart_item.cart_id)
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    # If user is accessing, verify ownership
    # Admins can delete items from any cart
    if current_user is not None:
        if cart.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to delete this cart item"
            )
    # Admin can delete items from any cart, so no check needed
    
    success = crud.delete_cart_item_by_id(db, cart_item_id=cart_item_id)
    if not success:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return {"message": "Cart item deleted successfully"}


# ==================== ORDER ENDPOINTS ====================


@app.post("/orders/", response_model=schemas.Order, status_code=status.HTTP_201_CREATED)
def create_order(
    order: schemas.OrderCreate,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Create a new order. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # If user is creating order, verify they can only create orders for themselves
    # Admins can create orders for any user
    if current_user is not None:
        if order.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to create order for this user"
            )
    # Admin can create orders for any user, so no check needed
    
    # Order amount validation is handled by schema (Field gt=0)
    try:
        return crud.create_order(db=db, order=order)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating order: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create order: {str(e)}")


@app.get("/orders/", response_model=List[schemas.Order])
def read_orders(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Get all orders. (Authenticated users only)"""
    skip, limit = validate_pagination(skip, limit)
    return crud.get_orders(db, skip=skip, limit=limit)


@app.get("/orders/{order_id}", response_model=schemas.Order)
def read_order(
    order_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get a specific order by ID. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    db_order = crud.get_order(db, order_id=order_id)
    if db_order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # If user is accessing, verify they can only access their own orders
    # Admins can access any order
    if current_user is not None:
        if db_order.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to access this order"
            )
    # Admin can access any order, so no check needed
    
    return db_order


@app.get("/users/{user_id}/orders/", response_model=List[schemas.Order])
def read_user_orders(
    user_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get orders by user ID. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # If user is accessing, verify they can only access their own orders
    # Admins can access any user's orders
    if current_user is not None:
        if user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to access this user's orders"
            )
    # Admin can access any user's orders, so no check needed
    
    skip, limit = validate_pagination(skip, limit)
    return crud.get_orders_by_user(db, user_id=user_id, skip=skip, limit=limit)


# ==================== ORDER ITEM ENDPOINTS ====================


@app.post(
    "/order-items/",
    response_model=schemas.OrderItem,
    status_code=status.HTTP_201_CREATED,
)
def create_order_item(
    order_item: schemas.OrderItemCreate,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Create a new order item. Requires authentication and order ownership. Auto-calculates prices."""
    order = crud.get_order(db, order_item.order_id)
    if not order or order.user_id != current_user_id:
        raise HTTPException(
            status_code=403, detail="Not authorized to add items to this order"
        )
    try:
        return crud.create_order_item(db=db, order_item=order_item)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating order item: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create order item: {str(e)}")


@app.get("/orders/{order_id}/items/", response_model=schemas.OrderItemsResponse)
def get_order_items(
    order_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get all items in an order with order details. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # Verify the order exists
    order = crud.get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # If user is accessing, verify they can only access their own order items
    # Admins can access items from any order
    if current_user is not None:
        if order.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to access this order's items"
            )
    # Admin can access any order's items, so no check needed
    
    # Get order items
    items = crud.get_order_items(db, order_id=order_id)
    
    # Return response with order details and items
    return schemas.OrderItemsResponse(
        order_id=order.order_id,
        order_date=order.order_date,
        status=order.status,
        total_amount=order.total_amount,
        shipping_address=order.shipping_address,
        items_count=len(items),
        items=items
    )


# ==================== PAYMENT ENDPOINTS ====================


@app.post(
    "/payments/", response_model=schemas.Payment, status_code=status.HTTP_201_CREATED
)
def create_payment(
    payment: schemas.PaymentCreate,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Create a new payment. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # Verify the order exists
    order = crud.get_order(db, payment.order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # If user is creating payment, verify they can only create payments for their own orders
    # Admins can create payments for any order
    if current_user is not None:
        if order.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to create payment for this order"
            )
    # Admin can create payments for any order, so no check needed
    
    return crud.create_payment(db=db, payment=payment)


@app.get("/payments/{payment_id}", response_model=schemas.Payment)
def read_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get a specific payment by ID. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    db_payment = crud.get_payment(db, payment_id=payment_id)
    if db_payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    
    # If user is accessing, verify they can only access payments for their own orders
    # Admins can access any payment
    if current_user is not None:
        order = crud.get_order(db, db_payment.order_id)
        if not order or order.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to access this payment"
            )
    # Admin can access any payment, so no check needed
    
    return db_payment


# ==================== REVIEW ENDPOINTS ====================


@app.post(
    "/reviews/", response_model=schemas.Review, status_code=status.HTTP_201_CREATED
)
def create_review(
    review: schemas.ReviewCreate,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Create a new review. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # If user is creating review, verify they can only create reviews for themselves
    # Admins can create reviews for any user
    if current_user is not None:
        if review.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to create review for another user"
            )
    # Admin can create reviews for any user, so no check needed
    
    # Rating validation (1-5) is handled by schema Field(ge=1, le=5)
    # Verify product exists
    product = crud.get_product(db, review.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return crud.create_review(db=db, review=review)


@app.get("/reviews/{review_id}", response_model=schemas.Review)
def read_review(review_id: int, db: Session = Depends(get_db)):
    """Get a specific review by ID."""
    db_review = crud.get_review(db, review_id=review_id)
    if db_review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return db_review


@app.get("/products/{product_id}/reviews/", response_model=List[schemas.Review])
def read_product_reviews(
    product_id: int, skip: int = 0, limit: int = 100, db: Session = Depends(get_db)
):
    """Get reviews for a specific product."""
    skip, limit = validate_pagination(skip, limit)
    return crud.get_reviews_by_product(
        db, product_id=product_id, skip=skip, limit=limit
    )


# ==================== SHIPPING ENDPOINTS ====================


@app.post(
    "/shipping/", response_model=schemas.Shipping, status_code=status.HTTP_201_CREATED
)
def create_shipping(
    shipping: schemas.ShippingCreate,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Create a new shipping record. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    # Verify the order exists
    order = crud.get_order(db, shipping.order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # If user is creating shipping, verify they can only create shipping for their own orders
    # Admins can create shipping for any order
    if current_user is not None:
        if order.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to create shipping for this order"
            )
    # Admin can create shipping for any order, so no check needed
    
    return crud.create_shipping(db=db, shipping=shipping)


@app.get("/shipping/{shipment_id}", response_model=schemas.Shipping)
def read_shipping(
    shipment_id: int,
    db: Session = Depends(get_db),
    auth: tuple[Optional[models.User], Optional[models.Admin]] = Depends(get_current_user_or_admin),
):
    """Get a specific shipping record by ID. Requires authentication (user or admin)."""
    current_user, current_admin = auth
    
    db_shipping = crud.get_shipping(db, shipment_id=shipment_id)
    if db_shipping is None:
        raise HTTPException(status_code=404, detail="Shipping record not found")
    
    # If user is accessing, verify they can only access shipping for their own orders
    # Admins can access any shipping record
    if current_user is not None:
        order = crud.get_order(db, db_shipping.order_id)
        if not order or order.user_id != current_user.user_id:
            raise HTTPException(
                status_code=403, detail="Not authorized to access this shipping record"
            )
    # Admin can access any shipping record, so no check needed
    
    return db_shipping


# ==================== STATISTICS ENDPOINTS ====================


@app.get("/stats/products")
def get_product_stats(
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get product statistics. Admin only."""
    total_products = db.query(models.Product).count()
    active_products = (
        db.query(models.Product).filter(models.Product.is_active == True).count()
    )
    low_stock_products = (
        db.query(models.Product).filter(models.Product.stock_qty < 10).count()
    )

    return {
        "total_products": total_products,
        "active_products": active_products,
        "low_stock_products": low_stock_products,
    }


@app.get("/stats/users")
def get_user_stats(
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get user statistics. Admin only."""
    total_users = db.query(models.User).count()
    active_users = db.query(models.User).filter(models.User.is_active == True).count()

    return {"total_users": total_users, "active_users": active_users}


@app.get("/stats/orders")
def get_order_stats(
    admin: models.Admin = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Get order statistics. Admin only."""
    total_orders = db.query(models.Order).count()
    pending_orders = (
        db.query(models.Order).filter(models.Order.status == "pending").count()
    )
    completed_orders = (
        db.query(models.Order).filter(models.Order.status == "completed").count()
    )

    return {
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "completed_orders": completed_orders,
    }


# Error handlers
@app.exception_handler(404)
async def not_found_handler(request, exc):
    return JSONResponse(status_code=404, content={"detail": "Resource not found"})


@app.exception_handler(500)
async def internal_error_handler(request, exc):
    logger.error(f"Internal server error: {exc}")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
