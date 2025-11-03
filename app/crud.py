"""CRUD operations for the e-commerce platform."""

from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Optional
from passlib.context import CryptContext
from . import models, schemas

# Password hashing - using only pbkdf2_sha256 to avoid bcrypt issues
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def get_password_hash(password: str) -> str:
    """Hash a password using pbkdf2_sha256 (no length limitations)."""
    return pwd_context.hash(password, scheme="pbkdf2_sha256")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password using pbkdf2_sha256."""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        # If verification fails, return False
        return False


# User CRUD operations
def get_user(db: Session, user_id: int) -> Optional[models.User]:
    """Get a user by ID."""
    return db.query(models.User).filter(models.User.user_id == user_id).first()


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    """Get a user by email."""
    return db.query(models.User).filter(models.User.email == email).first()


def get_users(db: Session, skip: int = 0, limit: int = 100) -> List[models.User]:
    """Get all users with pagination."""
    return db.query(models.User).offset(skip).limit(limit).all()


def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    """Create a new user."""
    hashed_password = get_password_hash(user.password)
    db_user = models.User(
        name=user.name,
        email=user.email,
        password_hash=hashed_password,
        phone=user.phone,
        address=user.address,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


# Admin CRUD operations
def get_admin(db: Session, admin_id: int) -> Optional[models.Admin]:
    return db.query(models.Admin).filter(models.Admin.admin_id == admin_id).first()


def get_admin_by_username(db: Session, username: str) -> Optional[models.Admin]:
    """Get admin by username or email (searches both fields)."""
    admin = db.query(models.Admin).filter(models.Admin.username == username).first()
    if not admin:
        # Fallback to email if not found by username
        admin = db.query(models.Admin).filter(models.Admin.email == username).first()
    return admin


def get_admin_by_user_id(db: Session, user_id: int) -> Optional[models.Admin]:
    # For now, we'll use a simple mapping. In production, you'd have a proper user-admin relationship
    # This is a temporary solution - in real implementation, you'd have a user_id field in Admin model
    return db.query(models.Admin).filter(models.Admin.admin_id == user_id).first()


def get_admins(db: Session, skip: int = 0, limit: int = 100) -> List[models.Admin]:
    return db.query(models.Admin).offset(skip).limit(limit).all()


def create_admin(db: Session, admin: schemas.AdminCreate) -> models.Admin:
    hashed = get_password_hash(admin.password)
    db_admin = models.Admin(
        username=admin.username,
        email=admin.email,
        password_hash=hashed,
        role=admin.role,
        is_active=admin.is_active,
    )
    db.add(db_admin)
    db.commit()
    db.refresh(db_admin)
    return db_admin


def update_admin(
    db: Session, admin_id: int, admin_update: schemas.AdminUpdate
) -> Optional[models.Admin]:
    db_admin = get_admin(db, admin_id)
    if not db_admin:
        return None
    update_data = admin_update.dict(exclude_unset=True)
    if "password" in update_data:
        update_data["password_hash"] = get_password_hash(update_data.pop("password"))
    for field, value in update_data.items():
        setattr(db_admin, field, value)
    db.commit()
    db.refresh(db_admin)
    return db_admin


def delete_admin(db: Session, admin_id: int) -> Optional[models.Admin]:
    db_admin = get_admin(db, admin_id)
    if not db_admin:
        return None
    db_admin.is_active = False
    db.commit()
    db.refresh(db_admin)
    return db_admin


def update_user(
    db: Session, user_id: int, user_update: schemas.UserUpdate
) -> Optional[models.User]:
    """Update a user."""
    db_user = db.query(models.User).filter(models.User.user_id == user_id).first()
    if db_user:
        update_data = user_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_user, field, value)
        db.commit()
        db.refresh(db_user)
    return db_user


def delete_user(db: Session, user_id: int) -> Optional[models.User]:
    """Delete a user (soft delete)."""
    db_user = db.query(models.User).filter(models.User.user_id == user_id).first()
    if db_user:
        db_user.is_active = False
        db.commit()
        db.refresh(db_user)
    return db_user


# Category CRUD operations
def get_category(db: Session, category_id: int) -> Optional[models.Category]:
    """Get a category by ID."""
    return (
        db.query(models.Category)
        .filter(models.Category.category_id == category_id)
        .first()
    )


def get_categories(
    db: Session, skip: int = 0, limit: int = 100
) -> List[models.Category]:
    """Get all categories."""
    return db.query(models.Category).offset(skip).limit(limit).all()


def create_category(db: Session, category: schemas.CategoryCreate) -> models.Category:
    """Create a new category."""
    db_category = models.Category(**category.dict())
    db.add(db_category)
    db.commit()
    db.refresh(db_category)
    return db_category


# Product CRUD operations
def get_product(db: Session, product_id: int) -> Optional[models.Product]:
    """Get a product by ID."""
    return (
        db.query(models.Product).filter(models.Product.product_id == product_id).first()
    )


def get_products(
    db: Session, skip: int = 0, limit: Optional[int] = None, category_id: Optional[int] = None
) -> List[models.Product]:
    """Get all products with optional category filter."""
    query = db.query(models.Product)
    if category_id:
        query = query.filter(models.Product.category_id == category_id)
    query = query.offset(skip)
    if limit is not None and limit > 0:
        query = query.limit(limit)
    return query.all()


def search_products(
    db: Session, search_term: str, skip: int = 0, limit: int = 100
) -> List[models.Product]:
    """Search products by name or description."""
    return (
        db.query(models.Product)
        .filter(
            or_(
                models.Product.name.ilike(f"%{search_term}%"),
                models.Product.description.ilike(f"%{search_term}%"),
            )
        )
        .offset(skip)
        .limit(limit)
        .all()
    )


def create_product(db: Session, product: schemas.ProductCreate) -> models.Product:
    """Create a new product."""
    db_product = models.Product(**product.dict())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product


def update_product(
    db: Session, product_id: int, product_update: schemas.ProductUpdate
) -> Optional[models.Product]:
    """Update a product."""
    db_product = get_product(db, product_id)
    if not db_product:
        return None

    update_data = product_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_product, field, value)

    db.commit()
    db.refresh(db_product)
    return db_product


# Inventory operations
def set_product_stock(
    db: Session, product_id: int, new_stock: int
) -> Optional[models.Product]:
    product = get_product(db, product_id)
    if not product:
        return None
    product.stock_qty = max(0, new_stock)
    db.commit()
    db.refresh(product)
    return product


def increment_product_stock(
    db: Session, product_id: int, delta: int
) -> Optional[models.Product]:
    product = get_product(db, product_id)
    if not product:
        return None
    product.stock_qty = max(0, product.stock_qty + delta)
    db.commit()
    db.refresh(product)
    return product


# Additional CRUD operations for admin functionality
def delete_product(db: Session, product_id: int) -> bool:
    product = get_product(db, product_id)
    if not product:
        return False
    db.delete(product)
    db.commit()
    return True


def delete_user_hard(db: Session, user_id: int) -> bool:
    """Hard delete a user (for admin use only). Returns bool for success."""
    user = get_user(db, user_id)
    if not user:
        return False
    db.delete(user)
    db.commit()
    return True


def get_reviews(db: Session, skip: int = 0, limit: int = 100) -> List[models.Review]:
    return db.query(models.Review).offset(skip).limit(limit).all()


def delete_review(db: Session, review_id: int) -> bool:
    review = (
        db.query(models.Review).filter(models.Review.review_id == review_id).first()
    )
    if not review:
        return False
    db.delete(review)
    db.commit()
    return True


# Cart CRUD operations
def get_cart(db: Session, cart_id: int) -> Optional[models.Cart]:
    """Get a cart by ID."""
    return db.query(models.Cart).filter(models.Cart.cart_id == cart_id).first()


def get_cart_by_user(db: Session, user_id: int) -> Optional[models.Cart]:
    """Get a cart by user ID."""
    return db.query(models.Cart).filter(models.Cart.user_id == user_id).first()


def get_or_create_cart(db: Session, user_id: int) -> models.Cart:
    """Get existing cart or create new one for user. Validates user exists first."""
    # Validate user exists before creating cart
    user = get_user(db, user_id)
    if not user:
        raise ValueError(f"User with ID {user_id} not found")
    if not user.is_active:
        raise ValueError(f"User with ID {user_id} is not active")
    
    cart = get_cart_by_user(db, user_id)
    if not cart:
        cart = models.Cart(user_id=user_id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def add_to_cart(db: Session, cart_item: schemas.CartItemCreate) -> models.CartItem:
    """Add an item to cart with stock validation."""
    # Validate quantity is positive
    if cart_item.quantity <= 0:
        raise ValueError("Quantity must be greater than 0")
    
    # Check if product exists and is active
    product = get_product(db, cart_item.product_id)
    if not product:
        raise ValueError("Product not found")
    if not product.is_active:
        raise ValueError("Product is not active")
    
    # Check if item already exists in cart
    existing_item = (
        db.query(models.CartItem)
        .filter(
            models.CartItem.cart_id == cart_item.cart_id,
            models.CartItem.product_id == cart_item.product_id,
        )
        .first()
    )

    if existing_item:
        # Calculate new total quantity
        new_quantity = existing_item.quantity + cart_item.quantity
        # Check stock availability
        if new_quantity > product.stock_qty:
            raise ValueError(
                f"Insufficient stock. Available: {product.stock_qty}, Requested: {new_quantity}"
            )
        # Update quantity
        existing_item.quantity = new_quantity
        db.commit()
        db.refresh(existing_item)
        return existing_item
    else:
        # Check stock availability for new item
        if cart_item.quantity > product.stock_qty:
            raise ValueError(
                f"Insufficient stock. Available: {product.stock_qty}, Requested: {cart_item.quantity}"
            )
        # Create new cart item
        db_cart_item = models.CartItem(**cart_item.dict())
        db.add(db_cart_item)
        db.commit()
        db.refresh(db_cart_item)
        return db_cart_item


def get_cart_items(db: Session, cart_id: int) -> List[models.CartItem]:
    """Get all items in a cart."""
    return db.query(models.CartItem).filter(models.CartItem.cart_id == cart_id).all()


def delete_cart_item(db: Session, cart_id: int, product_id: int) -> bool:
    """Delete a cart item by cart_id and product_id."""
    cart_item = (
        db.query(models.CartItem)
        .filter(
            models.CartItem.cart_id == cart_id,
            models.CartItem.product_id == product_id,
        )
        .first()
    )
    if not cart_item:
        return False
    db.delete(cart_item)
    db.commit()
    return True


def delete_cart_item_by_id(db: Session, cart_item_id: int) -> bool:
    """Delete a cart item by cart_item_id."""
    cart_item = (
        db.query(models.CartItem)
        .filter(models.CartItem.cart_item_id == cart_item_id)
        .first()
    )
    if not cart_item:
        return False
    db.delete(cart_item)
    db.commit()
    return True


# Order CRUD operations
def get_order(db: Session, order_id: int) -> Optional[models.Order]:
    """Get an order by ID."""
    return db.query(models.Order).filter(models.Order.order_id == order_id).first()


def get_orders(db: Session, skip: int = 0, limit: int = 100) -> List[models.Order]:
    """Get all orders."""
    return db.query(models.Order).offset(skip).limit(limit).all()


def get_orders_by_user(
    db: Session, user_id: int, skip: int = 0, limit: int = 100
) -> List[models.Order]:
    """Get orders by user ID."""
    return (
        db.query(models.Order)
        .filter(models.Order.user_id == user_id)
        .offset(skip)
        .limit(limit)
        .all()
    )


def create_order(db: Session, order: schemas.OrderCreate) -> models.Order:
    """Create a new order. Validates user exists."""
    # Verify user exists and is active
    user = get_user(db, order.user_id)
    if not user:
        raise ValueError("User not found")
    if not user.is_active:
        raise ValueError("User is not active")
    
    db_order = models.Order(**order.dict())
    db.add(db_order)
    db.commit()
    db.refresh(db_order)
    return db_order


# OrderItem CRUD operations
def create_order_item(
    db: Session, order_item: schemas.OrderItemCreate
) -> models.OrderItem:
    """Create a new order item. Auto-calculates unit_price and subtotal from product."""
    # Validate order exists
    order = get_order(db, order_item.order_id)
    if not order:
        raise ValueError("Order not found")
    
    # Get product to calculate prices
    product = get_product(db, order_item.product_id)
    if not product:
        raise ValueError("Product not found")
    if not product.is_active:
        raise ValueError("Product is not active")
    
    # Validate stock availability
    if order_item.quantity > product.stock_qty:
        raise ValueError(
            f"Insufficient stock. Available: {product.stock_qty}, Requested: {order_item.quantity}"
        )
    
    # Auto-calculate prices from product
    unit_price = product.price
    subtotal = unit_price * order_item.quantity
    
    # Create order item with calculated prices
    db_order_item = models.OrderItem(
        order_id=order_item.order_id,
        product_id=order_item.product_id,
        quantity=order_item.quantity,
        unit_price=unit_price,
        subtotal=subtotal,
    )
    
    # Decrement stock
    product.stock_qty -= order_item.quantity
    
    db.add(db_order_item)
    db.commit()
    db.refresh(db_order_item)
    return db_order_item


def get_order_items(db: Session, order_id: int) -> List[models.OrderItem]:
    """Get all items in an order."""
    return (
        db.query(models.OrderItem).filter(models.OrderItem.order_id == order_id).all()
    )


# Payment CRUD operations
def get_payment(db: Session, payment_id: int) -> Optional[models.Payment]:
    """Get a payment by ID."""
    return (
        db.query(models.Payment).filter(models.Payment.payment_id == payment_id).first()
    )


def create_payment(db: Session, payment: schemas.PaymentCreate) -> models.Payment:
    """Create a new payment."""
    db_payment = models.Payment(**payment.dict())
    db.add(db_payment)
    db.commit()
    db.refresh(db_payment)
    return db_payment


# Review CRUD operations
def get_review(db: Session, review_id: int) -> Optional[models.Review]:
    """Get a review by ID."""
    return db.query(models.Review).filter(models.Review.review_id == review_id).first()


def get_reviews_by_product(
    db: Session, product_id: int, skip: int = 0, limit: int = 100
) -> List[models.Review]:
    """Get reviews by product ID."""
    return (
        db.query(models.Review)
        .filter(models.Review.product_id == product_id)
        .offset(skip)
        .limit(limit)
        .all()
    )


def create_review(db: Session, review: schemas.ReviewCreate) -> models.Review:
    """Create a new review."""
    db_review = models.Review(**review.dict())
    db.add(db_review)
    db.commit()
    db.refresh(db_review)
    return db_review


# Shipping CRUD operations
def get_shipping(db: Session, shipment_id: int) -> Optional[models.Shipping]:
    """Get shipping by ID."""
    return (
        db.query(models.Shipping)
        .filter(models.Shipping.shipment_id == shipment_id)
        .first()
    )


def create_shipping(db: Session, shipping: schemas.ShippingCreate) -> models.Shipping:
    """Create a new shipping record."""
    db_shipping = models.Shipping(**shipping.dict())
    db.add(db_shipping)
    db.commit()
    db.refresh(db_shipping)
    return db_shipping
