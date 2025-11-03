#!/usr/bin/env python3
"""Quick diagnostic script to test API endpoints."""

import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(__file__))

def test_imports():
    """Test if all modules can be imported."""
    print("Testing imports...")
    try:
        from app import main, crud, schemas, models, authorize, database
        print("✅ All modules imported successfully")
        return True
    except Exception as e:
        print(f"❌ Import error: {e}")
        return False

def test_schemas():
    """Test schema validation."""
    print("\nTesting schemas...")
    try:
        from app.schemas import OrderItemCreate, ReviewCreate, ProductCreate
        
        # Test OrderItemCreate (should not have unit_price/subtotal)
        try:
            item = OrderItemCreate(order_id=1, product_id=1, quantity=1)
            print("✅ OrderItemCreate schema OK")
        except Exception as e:
            print(f"❌ OrderItemCreate error: {e}")
        
        # Test ReviewCreate rating validation
        try:
            review = ReviewCreate(user_id=1, product_id=1, rating=3, comment="Test")
            print("✅ ReviewCreate schema OK")
        except Exception as e:
            print(f"❌ ReviewCreate error: {e}")
            
        # Test invalid rating
        try:
            review = ReviewCreate(user_id=1, product_id=1, rating=6)
            print("❌ Rating validation failed (should reject rating > 5)")
        except Exception:
            print("✅ Rating validation working (correctly rejected rating=6)")
        
        return True
    except Exception as e:
        print(f"❌ Schema test error: {e}")
        return False

def test_crud_functions():
    """Test CRUD function signatures."""
    print("\nTesting CRUD functions...")
    try:
        from app import crud
        
        # Check if delete_user_hard exists (should, since we renamed it)
        if hasattr(crud, 'delete_user_hard'):
            print("✅ delete_user_hard function exists")
        else:
            print("❌ delete_user_hard function missing")
        
        # Check if delete_user exists (should exist for soft delete)
        if hasattr(crud, 'delete_user'):
            print("✅ delete_user function exists (soft delete)")
        else:
            print("❌ delete_user function missing")
            
        return True
    except Exception as e:
        print(f"❌ CRUD test error: {e}")
        return False

def test_environment():
    """Check environment variables."""
    print("\nChecking environment variables...")
    jwt_key = os.environ.get("JWT_SECRET_KEY")
    admin_secret = os.environ.get("ADMIN_CREATION_SECRET")
    db_url = os.environ.get("DATABASE_URL")
    
    if jwt_key:
        print("✅ JWT_SECRET_KEY is set")
    else:
        print("⚠️  JWT_SECRET_KEY not set (using default)")
    
    if admin_secret:
        print("✅ ADMIN_CREATION_SECRET is set")
    else:
        print("⚠️  ADMIN_CREATION_SECRET not set (using default fallback)")
    
    if db_url:
        print("✅ DATABASE_URL is set")
    else:
        print("⚠️  DATABASE_URL not set (using default)")
    
    return True

def main():
    print("=" * 50)
    print("API Diagnostic Test")
    print("=" * 50)
    
    results = []
    results.append(("Imports", test_imports()))
    results.append(("Schemas", test_schemas()))
    results.append(("CRUD Functions", test_crud_functions()))
    results.append(("Environment", test_environment()))
    
    print("\n" + "=" * 50)
    print("Summary:")
    print("=" * 50)
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{name}: {status}")
    
    print("\nIf all tests pass, try starting the server:")
    print("  uvicorn app.main:app --reload")
    print("\nFor admin creation, use:")
    print('  secret_key: "default-admin-secret-change-me" (or set ADMIN_CREATION_SECRET)')

if __name__ == "__main__":
    main()



