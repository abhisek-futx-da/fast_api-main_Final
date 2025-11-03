"""Pydantic schemas for request and response validation."""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field


# User Schemas
class UserBase(BaseModel):
    name: str
    email: EmailStr
    phone: Optional[str] = None
    address: Optional[str] = None


class UserCreate(UserBase):
    password: str


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class User(UserBase):
    user_id: int
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True


# Category Schemas
class CategoryBase(BaseModel):
    category_name: str
    description: Optional[str] = None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    category_name: Optional[str] = None
    description: Optional[str] = None


class Category(CategoryBase):
    category_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Product Schemas
class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    price: float = Field(gt=0, description="Price must be greater than 0")
    stock_qty: int = Field(ge=0, description="Stock quantity must be 0 or greater")
    category_id: int
    brand: Optional[str] = None


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = Field(None, gt=0, description="Price must be greater than 0")
    stock_qty: Optional[int] = Field(None, ge=0, description="Stock quantity must be 0 or greater")
    category_id: Optional[int] = None
    brand: Optional[str] = None


class Product(ProductBase):
    product_id: int
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True


# Order Schemas
class OrderBase(BaseModel):
    user_id: int
    total_amount: float = Field(gt=0, description="Total amount must be greater than 0")
    shipping_address: str


class OrderCreate(OrderBase):
    pass


class OrderUpdate(BaseModel):
    status: Optional[str] = None
    total_amount: Optional[float] = None
    shipping_address: Optional[str] = None


class Order(OrderBase):
    order_id: int
    order_date: datetime
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# OrderItem Schemas
class OrderItemBase(BaseModel):
    order_id: int
    product_id: int
    quantity: int = Field(gt=0, description="Quantity must be greater than 0")


class OrderItemCreate(OrderItemBase):
    pass


class OrderItemUpdate(BaseModel):
    quantity: Optional[int] = None
    unit_price: Optional[float] = None
    subtotal: Optional[float] = None


class OrderItem(OrderItemBase):
    order_item_id: int
    unit_price: float
    subtotal: float
    created_at: datetime

    class Config:
        from_attributes = True


class OrderItemsResponse(BaseModel):
    """Response model for order items with order information."""
    order_id: int
    order_date: datetime
    status: str
    total_amount: float
    shipping_address: str
    items_count: int
    items: List[OrderItem]

    class Config:
        from_attributes = True


# Cart Schemas
class CartBase(BaseModel):
    user_id: int


class CartCreate(CartBase):
    pass


class Cart(CartBase):
    cart_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# CartItem Schemas
class CartItemBase(BaseModel):
    cart_id: int
    product_id: int
    quantity: int = Field(gt=0, description="Quantity must be greater than 0")


class CartItemCreate(CartItemBase):
    pass


class CartItemUpdate(BaseModel):
    quantity: Optional[int] = None


class CartItem(CartItemBase):
    cart_item_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Payment Schemas
class PaymentBase(BaseModel):
    order_id: int
    payment_method: str
    amount: float = Field(gt=0, description="Payment amount must be greater than 0")
    transaction_id: Optional[str] = None


class PaymentCreate(PaymentBase):
    pass


class PaymentUpdate(BaseModel):
    payment_method: Optional[str] = None
    amount: Optional[float] = None
    status: Optional[str] = None
    transaction_id: Optional[str] = None


class Payment(PaymentBase):
    payment_id: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# Review Schemas
class ReviewBase(BaseModel):
    user_id: int
    product_id: int
    rating: int = Field(ge=1, le=5, description="Rating must be between 1 and 5")
    comment: Optional[str] = None


class ReviewCreate(ReviewBase):
    pass


class ReviewUpdate(BaseModel):
    rating: Optional[int] = None
    comment: Optional[str] = None


class Review(ReviewBase):
    review_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Shipping Schemas
class ShippingBase(BaseModel):
    order_id: int
    courier_name: str
    tracking_number: Optional[str] = None
    estimated_delivery: Optional[datetime] = None


class ShippingCreate(ShippingBase):
    pass


class ShippingUpdate(BaseModel):
    courier_name: Optional[str] = None
    tracking_number: Optional[str] = None
    status: Optional[str] = None
    estimated_delivery: Optional[datetime] = None
    delivered_at: Optional[datetime] = None


class Shipping(ShippingBase):
    shipment_id: int
    status: str
    delivered_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


# Admin Schemas
class AdminBase(BaseModel):
    username: str
    email: EmailStr
    role: str = "admin"
    is_active: bool = True


class AdminCreate(AdminBase):
    password: str


class AdminUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None


class Admin(AdminBase):
    admin_id: int
    created_at: datetime

    class Config:
        from_attributes = True
