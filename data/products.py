"""
Amazon-style product catalog for anomaly detection simulation.
Each product has a typical price range and normal order-quantity baseline.
"""

PRODUCTS = [
    # Electronics
    {"id": "ELEC-001", "name": "Wireless Bluetooth Earbuds", "category": "Electronics", "price": 29.99, "avg_quantity": 1, "max_normal_quantity": 3},
    {"id": "ELEC-002", "name": "USB-C Fast Charger", "category": "Electronics", "price": 15.99, "avg_quantity": 2, "max_normal_quantity": 5},
    {"id": "ELEC-003", "name": "4K HDMI Cable 6ft", "category": "Electronics", "price": 9.99, "avg_quantity": 2, "max_normal_quantity": 4},
    {"id": "ELEC-004", "name": "Portable Bluetooth Speaker", "category": "Electronics", "price": 49.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "ELEC-005", "name": "Smart Watch Fitness Tracker", "category": "Electronics", "price": 89.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "ELEC-006", "name": "Noise Cancelling Headphones", "category": "Electronics", "price": 199.99, "avg_quantity": 1, "max_normal_quantity": 1},

    # Books
    {"id": "BOOK-001", "name": "Python Machine Learning Handbook", "category": "Books", "price": 34.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "BOOK-002", "name": "The Art of Data Science", "category": "Books", "price": 24.99, "avg_quantity": 1, "max_normal_quantity": 3},
    {"id": "BOOK-003", "name": "Atomic Habits", "category": "Books", "price": 16.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "BOOK-004", "name": "Clean Code", "category": "Books", "price": 39.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "BOOK-005", "name": "Designing Data-Intensive Apps", "category": "Books", "price": 42.99, "avg_quantity": 1, "max_normal_quantity": 2},

    # Home & Kitchen
    {"id": "HOME-001", "name": "Stainless Steel Water Bottle", "category": "Home & Kitchen", "price": 19.99, "avg_quantity": 1, "max_normal_quantity": 3},
    {"id": "HOME-002", "name": "Non-Stick Frying Pan Set", "category": "Home & Kitchen", "price": 35.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "HOME-003", "name": "LED Desk Lamp", "category": "Home & Kitchen", "price": 27.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "HOME-004", "name": "Air Purifier HEPA Filter", "category": "Home & Kitchen", "price": 79.99, "avg_quantity": 1, "max_normal_quantity": 1},
    {"id": "HOME-005", "name": "Memory Foam Pillow", "category": "Home & Kitchen", "price": 22.99, "avg_quantity": 2, "max_normal_quantity": 4},

    # Clothing
    {"id": "CLTH-001", "name": "Men's Running Shoes", "category": "Clothing", "price": 64.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "CLTH-002", "name": "Women's Yoga Pants", "category": "Clothing", "price": 29.99, "avg_quantity": 1, "max_normal_quantity": 3},
    {"id": "CLTH-003", "name": "Cotton T-Shirt Pack", "category": "Clothing", "price": 24.99, "avg_quantity": 2, "max_normal_quantity": 5},
    {"id": "CLTH-004", "name": "Winter Jacket Waterproof", "category": "Clothing", "price": 89.99, "avg_quantity": 1, "max_normal_quantity": 1},
    {"id": "CLTH-005", "name": "Sports Backpack 30L", "category": "Clothing", "price": 39.99, "avg_quantity": 1, "max_normal_quantity": 2},

    # Health & Personal Care
    {"id": "HLTH-001", "name": "Vitamin D3 Supplements", "category": "Health", "price": 12.99, "avg_quantity": 1, "max_normal_quantity": 3},
    {"id": "HLTH-002", "name": "Electric Toothbrush", "category": "Health", "price": 44.99, "avg_quantity": 1, "max_normal_quantity": 1},
    {"id": "HLTH-003", "name": "First Aid Kit 200-Piece", "category": "Health", "price": 18.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "HLTH-004", "name": "Protein Powder 2lb", "category": "Health", "price": 32.99, "avg_quantity": 1, "max_normal_quantity": 2},

    # Toys & Games
    {"id": "TOYS-001", "name": "LEGO Architecture Set", "category": "Toys & Games", "price": 49.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "TOYS-002", "name": "Board Game Strategy Pack", "category": "Toys & Games", "price": 29.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "TOYS-003", "name": "RC Drone with Camera", "category": "Toys & Games", "price": 119.99, "avg_quantity": 1, "max_normal_quantity": 1},

    # Office Supplies
    {"id": "OFFC-001", "name": "Mechanical Keyboard RGB", "category": "Office", "price": 69.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "OFFC-002", "name": "Ergonomic Mouse Wireless", "category": "Office", "price": 34.99, "avg_quantity": 1, "max_normal_quantity": 2},
    {"id": "OFFC-003", "name": "Monitor Stand Riser", "category": "Office", "price": 24.99, "avg_quantity": 1, "max_normal_quantity": 2},
]


def get_product_by_id(product_id):
    """Find a product by its ID."""
    for product in PRODUCTS:
        if product["id"] == product_id:
            return product
    return None


def get_products_by_category(category):
    """Get all products in a category."""
    return [p for p in PRODUCTS if p["category"] == category]


def get_all_categories():
    """Get unique product categories."""
    return list(set(p["category"] for p in PRODUCTS))
