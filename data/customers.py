"""
Simulated customer pool for anomaly detection.
Each customer has a home region, account type, and spending profile.
"""

CUSTOMERS = [
    # US-West
    {"id": "CUST-1001", "name": "Alice Johnson", "region": "US-West", "city": "San Francisco, CA", "account_type": "Prime", "avg_monthly_spend": 150.0},
    {"id": "CUST-1002", "name": "Bob Martinez", "region": "US-West", "city": "Seattle, WA", "account_type": "Regular", "avg_monthly_spend": 80.0},
    {"id": "CUST-1003", "name": "Carol Chen", "region": "US-West", "city": "Los Angeles, CA", "account_type": "Business", "avg_monthly_spend": 500.0},

    # US-East
    {"id": "CUST-2001", "name": "David Williams", "region": "US-East", "city": "New York, NY", "account_type": "Prime", "avg_monthly_spend": 200.0},
    {"id": "CUST-2002", "name": "Emma Davis", "region": "US-East", "city": "Boston, MA", "account_type": "Regular", "avg_monthly_spend": 65.0},
    {"id": "CUST-2003", "name": "Frank Thompson", "region": "US-East", "city": "Miami, FL", "account_type": "Prime", "avg_monthly_spend": 180.0},
    {"id": "CUST-2004", "name": "Grace Lee", "region": "US-East", "city": "Washington, DC", "account_type": "Business", "avg_monthly_spend": 450.0},

    # EU
    {"id": "CUST-3001", "name": "Hans Mueller", "region": "EU-West", "city": "Berlin, Germany", "account_type": "Prime", "avg_monthly_spend": 120.0},
    {"id": "CUST-3002", "name": "Isabella Rossi", "region": "EU-West", "city": "Milan, Italy", "account_type": "Regular", "avg_monthly_spend": 90.0},
    {"id": "CUST-3003", "name": "James O'Brien", "region": "EU-West", "city": "Dublin, Ireland", "account_type": "Prime", "avg_monthly_spend": 110.0},
    {"id": "CUST-3004", "name": "Sophie Laurent", "region": "EU-West", "city": "Paris, France", "account_type": "Business", "avg_monthly_spend": 380.0},

    # India
    {"id": "CUST-4001", "name": "Rahul Sharma", "region": "India", "city": "Mumbai, India", "account_type": "Prime", "avg_monthly_spend": 100.0},
    {"id": "CUST-4002", "name": "Priya Patel", "region": "India", "city": "Bangalore, India", "account_type": "Regular", "avg_monthly_spend": 55.0},
    {"id": "CUST-4003", "name": "Amit Gupta", "region": "India", "city": "Delhi, India", "account_type": "Business", "avg_monthly_spend": 320.0},
    {"id": "CUST-4004", "name": "Sneha Reddy", "region": "India", "city": "Hyderabad, India", "account_type": "Prime", "avg_monthly_spend": 85.0},

    # Asia-Pacific
    {"id": "CUST-5001", "name": "Yuki Tanaka", "region": "Asia-Pacific", "city": "Tokyo, Japan", "account_type": "Prime", "avg_monthly_spend": 170.0},
    {"id": "CUST-5002", "name": "Wei Zhang", "region": "Asia-Pacific", "city": "Shanghai, China", "account_type": "Business", "avg_monthly_spend": 600.0},
    {"id": "CUST-5003", "name": "Min-Jun Park", "region": "Asia-Pacific", "city": "Seoul, South Korea", "account_type": "Regular", "avg_monthly_spend": 95.0},

    # South America
    {"id": "CUST-6001", "name": "Lucas Silva", "region": "South America", "city": "São Paulo, Brazil", "account_type": "Prime", "avg_monthly_spend": 130.0},
    {"id": "CUST-6002", "name": "Maria Garcia", "region": "South America", "city": "Buenos Aires, Argentina", "account_type": "Regular", "avg_monthly_spend": 70.0},
]


def get_customer_by_id(customer_id):
    """Find a customer by ID."""
    for customer in CUSTOMERS:
        if customer["id"] == customer_id:
            return customer
    return None


def get_customers_by_region(region):
    """Get all customers in a region."""
    return [c for c in CUSTOMERS if c["region"] == region]


def get_all_regions():
    """Get unique customer regions."""
    return list(set(c["region"] for c in CUSTOMERS))
