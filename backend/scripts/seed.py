"""Seed script for the FleetParts Operations Demo.

Safely rerunnable: it only inserts data when the relevant table is empty, and
it always ensures the demo user exists. All records are synthetic and
fictional. This is a demonstration project, not a production system.
"""

import os
import sys

# Allow running as `python scripts/seed.py` from the backend folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date, datetime, timedelta, timezone

from app.core.security import hash_password
from app.database import Base, SessionLocal, engine
from app.models import (
    Activity,
    AutomationWorkflow,
    Customer,
    FollowUp,
    InventoryMovement,
    Notification,
    Product,
    PurchaseOrder,
    PurchaseOrderItem,
    SalesOrder,
    SalesOrderItem,
    Supplier,
    User,
)

# ---------------------------------------------------------------------------
# Fictional data
# ---------------------------------------------------------------------------

DEMO_USER = {
    "username": "admin",
    "full_name": "FleetParts Demo Admin",
    "email": "admin@fleetparts.demo",
    "password": "demo123",
}

CUSTOMERS = [
    {"name": "Ramesh Kumar", "phone": "+91 90000 00001", "email": "ramesh.kumar@example.in",
     "company": "Quick Fleet Services", "city": "New Delhi", "state": "DL", "follow_up_status": "new"},
    {"name": "Sunita Sharma", "phone": "+91 90000 00002", "email": "sunita.sharma@example.in",
     "company": "Express Cargo Co.", "city": "Mumbai", "state": "MH", "follow_up_status": "contacted"},
    {"name": "Arjun Patel", "phone": "+91 90000 00003", "email": "arjun.patel@example.in",
     "company": "Gujarat Haulage", "city": "Ahmedabad", "state": "GJ", "follow_up_status": "follow_up"},
    {"name": "Priya Nair", "phone": "+91 90000 00004", "email": "priya.nair@example.in",
     "company": "Malabar Transport", "city": "Kochi", "state": "KL", "follow_up_status": "closed"},
    {"name": "Vikram Singh", "phone": "+91 90000 00005", "email": "vikram.singh@example.in",
     "company": "Rajasthan Roadways", "city": "Jaipur", "state": "RJ", "follow_up_status": "new"},
    {"name": "Kavitha Reddy", "phone": "+91 90000 00006", "email": "kavitha.reddy@example.in",
     "company": "Deccan Fleet Pvt Ltd", "city": "Hyderabad", "state": "TS", "follow_up_status": "contacted"},
    {"name": "Manoj Joshi", "phone": "+91 90000 00007", "email": "manoj.joshi@example.in",
     "company": "Ghat Vahan Services", "city": "Pune", "state": "MH", "follow_up_status": "follow_up"},
    {"name": "Anita Desai", "phone": "+91 90000 00008", "email": "anita.desai@example.in",
     "company": "Silicon Valley Logistics", "city": "Bengaluru", "state": "KA", "follow_up_status": "new"},
    {"name": "Sandeep Verma", "phone": "+91 90000 00009", "email": "sandeep.verma@example.in",
     "company": "Awadh Transport Co.", "city": "Lucknow", "state": "UP", "follow_up_status": "closed"},
    {"name": "Neha Gupta", "phone": "+91 90000 00010", "email": "neha.gupta@example.in",
     "company": "North Line Movers", "city": "Chandigarh", "state": "CH", "follow_up_status": "contacted"},
    {"name": "Rajesh Iyer", "phone": "+91 90000 00011", "email": "rajesh.iyer@example.in",
     "company": "Madras Carriers", "city": "Chennai", "state": "TN", "follow_up_status": "new"},
    {"name": "Deepak Malhotra", "phone": "+91 90000 00012", "email": "deepak.malhotra@example.in",
     "company": "Gurugram Freight Hub", "city": "Gurugram", "state": "HR", "follow_up_status": "follow_up"},
    {"name": "Pooja Kulkarni", "phone": "+91 90000 00013", "email": "pooja.kulkarni@example.in",
     "company": "Vidarbha Transporth", "city": "Nagpur", "state": "MH", "follow_up_status": "new"},
    {"name": "Sanjay Rao", "phone": "+91 90000 00014", "email": "sanjay.rao@example.in",
     "company": "East Coast Logistics", "city": "Visakhapatnam", "state": "AP", "follow_up_status": "closed"},
    {"name": "Meena Krishnan", "phone": "+91 90000 00015", "email": "meena.krishnan@example.in",
     "company": "Kongu Transport", "city": "Coimbatore", "state": "TN", "follow_up_status": "contacted"},
]

# (name, category, vehicle_type, unit_price, quantity, reorder_threshold)
PRODUCTS = [
    ("Oil Filter OF-601", "Oil Filters", "Truck", 450, 24, 8),
    ("Oil Filter OF-402", "Oil Filters", "Bus", 380, 5, 8),
    ("Oil Filter OF-355", "Oil Filters", "LCV", 260, 40, 10),
    ("Oil Filter OF-720", "Oil Filters", "Trailer", 520, 2, 6),
    ("Oil Filter OF-288", "Oil Filters", "Truck", 300, 18, 8),
    ("Brake Liner BL-110", "Brake Liners", "Truck", 1200, 3, 6),
    ("Brake Liner BL-112", "Brake Liners", "Bus", 1350, 15, 6),
    ("Brake Liner BL-95", "Brake Liners", "LCV", 850, 32, 8),
    ("Brake Liner BL-150", "Brake Liners", "Trailer", 1600, 1, 4),
    ("Brake Liner BL-70", "Brake Liners", "Truck", 780, 22, 8),
    ("Clutch Plate CP-205", "Clutch Plates", "Truck", 3200, 4, 5),
    ("Clutch Plate CP-210", "Clutch Plates", "Bus", 3600, 12, 5),
    ("Clutch Plate CP-180", "Clutch Plates", "LCV", 2400, 26, 6),
    ("Clutch Plate CP-250", "Clutch Plates", "Trailer", 4200, 2, 4),
    ("Clutch Plate CP-160", "Clutch Plates", "Truck", 2100, 19, 6),
    ("Air Filter AF-501", "Air Filters", "Truck", 980, 9, 6),
    ("Air Filter AF-502", "Air Filters", "Bus", 1050, 3, 6),
    ("Air Filter AF-480", "Air Filters", "LCV", 720, 35, 8),
    ("Air Filter AF-610", "Air Filters", "Trailer", 1250, 6, 5),
    ("Air Filter AF-440", "Air Filters", "Truck", 650, 50, 8),
    ("Suspension Bushing SB-301", "Suspension", "Truck", 540, 14, 6),
    ("Suspension Air Spring AS-220", "Suspension", "Bus", 6800, 4, 3),
    ("Suspension Shock Absorber SA-115", "Suspension", "LCV", 2200, 7, 4),
    ("Suspension Leaf Spring LS-90", "Suspension", "Trailer", 5400, 1, 3),
    ("Suspension Stabilizer Link SL-55", "Suspension", "Truck", 890, 16, 6),
    ("Bearing Set BR-401", "Bearings", "Truck", 1500, 8, 5),
    ("Bearing Set BR-402", "Bearings", "Bus", 1650, 2, 5),
    ("Bearing Set BR-380", "Bearings", "LCV", 1100, 28, 6),
    ("Bearing Set BR-450", "Bearings", "Trailer", 1950, 5, 4),
    ("Bearing Set BR-350", "Bearings", "Truck", 980, 21, 6),
]

SALES = [
    {"customer": 0, "items": [(0, 4), (5, 2)], "status": "completed"},
    {"customer": 3, "items": [(1, 3)], "status": "completed"},
    {"customer": 1, "items": [(7, 6), (15, 2)], "status": "completed"},
    {"customer": 6, "items": [(10, 2), (25, 3)], "status": "completed"},
    {"customer": 8, "items": [(2, 8)], "status": "pending"},
    {"customer": 4, "items": [(17, 5), (20, 4)], "status": "completed"},
    {"customer": 10, "items": [(11, 2), (6, 3)], "status": "completed"},
    {"customer": 2, "items": [(5, 4), (27, 6)], "status": "completed"},
    {"customer": 12, "items": [(19, 6)], "status": "pending"},
    {"customer": 7, "items": [(12, 3), (23, 1)], "status": "completed"},
]

ACTIVITIES = [
    ("customer", "created", "Customer 'Ramesh Kumar' registered in the CRM"),
    ("product", "updated", "Restocked Oil Filter OF-601 (+24 units)"),
    ("inventory", "low_stock", "Brake Liner BL-95 is below reorder threshold"),
    ("sales_order", "created", "Order FP-00001 created for Quick Fleet Services"),
    ("customer", "contacted", "Follow-up call completed with Priya Nair"),
    ("product", "created", "New product 'Air Filter AF-440' added"),
    ("inventory", "restocked", "Clutch Plate CP-160 restocked (+19 units)"),
    ("sales_order", "created", "Order FP-00006 created for Rajasthan Roadways"),
    ("customer", "follow_up", "Follow-up scheduled for Deepak Malhotra"),
    ("product", "updated", "Price updated for Suspension Air Spring AS-220"),
]

# (name, contact_person, phone, email, address, city, state, gstin)
SUPPLIERS = [
    ("Westline Auto Parts", "Rohit Mehta", "+91 91000 00001", "sales@westline.example.in",
     "Plot 42, MIDC Industrial Area", "Pune", "MH", "27AABCT1234F1Z2"),
    ("Kaveri Components", "Lakshmi S", "+91 91000 00002", "orders@kaveri.example.in",
     "12, Industrial Estate", "Coimbatore", "TN", "33AAACK5678K1Z9"),
    ("Northern Lubes & Filters", "Harpreet Singh", "+91 91000 00003", "info@northernlubes.example.in",
     "Sector 17, Industrial Zone", "Ludhiana", "PB", "03AANL9012Q1Z5"),
    ("Himalaya Bearings Ltd", "Naveen Tamang", "+91 91000 00004", "cs@himalayabearings.example.in",
     "8, Growth Corridor", "Dehradun", "UK", "05AAAH3456L1Z7"),
    ("Delta Suspension Works", "Fatima Sheikh", "+91 91000 00005", "support@delta-suspension.example.in",
     "GIDC Phase II", "Vadodara", "GJ", "24AAD7890M1Z3"),
    ("Maritime Brake Systems", "Joseph Varghese", "+91 91000 00006", "sales@maritimebrake.example.in",
     "Industrial Park, Kalamassery", "Ernakulam", "KL", "32AAM2345B1Z8"),
]

# {"supplier": idx, "status": ..., "items": [(product_idx, qty, unit_price)]}
PURCHASE_ORDERS = [
    {"supplier": 0, "status": "received", "items": [(0, 20, 450), (5, 10, 1200)]},
    {"supplier": 2, "status": "partially_received", "items": [(2, 30, 260), (15, 8, 980)]},
    {"supplier": 1, "status": "ordered", "items": [(10, 6, 3200)]},
    {"supplier": 4, "status": "cancelled", "items": [(7, 12, 850)]},
    {"supplier": 3, "status": "draft", "items": [(25, 10, 1500)]},
]

# (product_idx, movement_type, delta, previous, new, ref_type, ref_id, description)
STANDALONE_MOVEMENTS = [
    (0, "manual_adjustment", 4, 20, 24, None, None, "Manual stock correction (+4 units)"),
    (6, "purchase_received", 6, 9, 15, "purchase_order", 2, "PO-00002 receipt: +6 units"),
    (10, "sale_confirmed", -2, 6, 4, "sales_order", 4, "Sales FP-00004 confirmation: -2 units"),
    (17, "sale_cancelled", 5, 30, 35, "sales_order", 9, "Sales FP-00009 cancelled: +5 units"),
    (21, "manual_adjustment", -1, 5, 4, None, None, "Damaged unit written off (-1)"),
]

# Predefined automation workflows (Milestone 3). Each maps a trigger event type
# to an ordered list of safe, validated steps.
WORKFLOWS = [
    {
        "name": "New sales order notification",
        "description": "Notify the sales team and log an activity when a new sales order is created.",
        "trigger_event_type": "sales.order_created",
        "config": [
            {
                "step_type": "create_notification",
                "step_name": "Notify sales team",
                "params": {
                    "title": "New sales order {order_number} created",
                    "message": "A new sales order {order_number} was created for customer #{customer_id} totalling ₹{total_amount}.",
                    "category": "sales",
                },
            },
            {
                "step_type": "log_activity",
                "step_name": "Log order activity",
                "params": {"entity_type": "sales_order", "action": "automation", "description": "Workflow ran for order {order_number}"},
            },
        ],
    },
    {
        "name": "Sales order confirmed follow-up",
        "description": "Generate a customer follow-up and notify sales when an order is confirmed.",
        "trigger_event_type": "sales.order_confirmed",
        "config": [
            {
                "step_type": "create_followup",
                "step_name": "Create customer follow-up",
                "params": {
                    "title": "Follow up on confirmed order {order_number}",
                    "description": "Order confirmed — check delivery readiness with the customer.",
                    "scheduled_days": 3,
                    "customer_id_ref": "customer_id",
                },
            },
            {
                "step_type": "create_notification",
                "step_name": "Notify sales team",
                "params": {
                    "title": "Sales order {order_number} confirmed",
                    "message": "Order {order_number} was confirmed by the customer.",
                    "category": "sales",
                },
            },
            {
                "step_type": "log_activity",
                "step_name": "Log confirmation activity",
                "params": {"entity_type": "sales_order", "action": "automation", "description": "Confirmation workflow ran for order {order_number}"},
            },
        ],
    },
    {
        "name": "Low stock alert",
        "description": "Alert the inventory team when stock falls at or below its reorder threshold.",
        "trigger_event_type": "inventory.low_stock_detected",
        "config": [
            {
                "step_type": "create_notification",
                "step_name": "Notify inventory team",
                "params": {
                    "title": "Low stock: {product_name}",
                    "message": "{product_name} is at {current_stock} units (threshold {threshold}). Please reorder.",
                    "category": "inventory",
                    "entity_type_ref": "aggregate_type",
                    "entity_id_ref": "aggregate_id",
                    "low_stock_product": "product_id",
                },
            },
            {
                "step_type": "log_activity",
                "step_name": "Log low-stock activity",
                "params": {"entity_type": "inventory", "action": "low_stock", "description": "Low stock detected for {product_name} ({current_stock}/{threshold})"},
            },
        ],
    },
    {
        "name": "Purchase order received notification",
        "description": "Notify the inventory team and log successful stock receipt when a PO is fully received.",
        "trigger_event_type": "procurement.purchase_order_received",
        "config": [
            {
                "step_type": "create_notification",
                "step_name": "Notify inventory team",
                "params": {
                    "title": "Purchase order {po_number} received",
                    "message": "Purchase order {po_number} has been fully received and stock added.",
                    "category": "inventory",
                },
            },
            {
                "step_type": "log_activity",
                "step_name": "Log receipt activity",
                "params": {"entity_type": "purchase_order", "action": "automation", "description": "Receipt workflow ran for PO {po_number}"},
            },
        ],
    },
]

# Sample system notifications shown in the notification center on first seed.
SAMPLE_NOTIFICATIONS = [
    {
        "title": "Welcome to FleetParts automation",
        "message": "Milestone 3 automation is active. Events, workflows, notifications and webhooks are ready.",
        "category": "system",
    },
    {
        "title": "Demo workflows seeded",
        "message": "Four predefined automation workflows were installed. Disable any of them in the Workflows page.",
        "category": "system",
    },
]

# (customer_idx, title, description, scheduled_date, status)
FOLLOW_UPS = [
    (2, "Follow-up on brake liner quote", "Discuss volume discount for BL-112.",
     date.today() - timedelta(days=3), "pending"),
    (0, "Renew annual service contract", "Call to renew AMC for the fleet.",
     date.today() + timedelta(days=5), "pending"),
    (5, "Check clutch plate stock needs", "Confirm upcoming clutch plate requirement.",
     date.today() + timedelta(days=2), "pending"),
    (7, "Confirm delivery address", "Verify delivery address before dispatch.",
     date.today() - timedelta(days=1), "completed"),
    (11, "Outreach for suspension parts", "Introduce new suspension range.",
     date.today() - timedelta(days=2), "cancelled"),
    (3, "Quarterly relationship review", "Review service levels and pricing.",
     date.today() + timedelta(days=10), "pending"),
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Demo user — always ensure it exists (idempotent update).
        user = db.query(User).filter(User.username == DEMO_USER["username"]).first()
        if user is None:
            db.add(
                User(
                    username=DEMO_USER["username"],
                    full_name=DEMO_USER["full_name"],
                    email=DEMO_USER["email"],
                    hashed_password=hash_password(DEMO_USER["password"]),
                )
            )
            print("Seeded demo user: admin")

        # Skip bulk data if the tables are already populated.
        if db.query(Customer).count() == 0 and db.query(Product).count() == 0:
            for c in CUSTOMERS:
                db.add(Customer(**{k: v for k, v in c.items() if k != "follow_up_status"}))
            db.flush()
            customers = db.query(Customer).order_by(Customer.id.asc()).all()

            products = []
            for name, category, vehicle, price, qty, threshold in PRODUCTS:
                sku_base = "".join(ch for ch in category if ch.isalnum()).upper()[:3]
                sku = f"FP-{sku_base}-{len(products) + 1:03d}"
                products.append(
                    Product(
                        sku=sku,
                        name=name,
                        category=category,
                        vehicle_type=vehicle,
                        unit_price=price,
                        quantity=qty,
                        reorder_threshold=threshold,
                    )
                )
            db.add_all(products)
            db.flush()

            for s in SALES:
                customer = customers[s["customer"]]
                order = SalesOrder(
                    order_number=f"FP-{len(db.query(SalesOrder).all()) + 1:05d}",
                    customer_id=customer.id,
                    status=s["status"],
                    total_amount=0.0,
                )
                db.add(order)
                db.flush()
                total = 0.0
                for idx, qty in s["items"]:
                    product = products[idx]
                    line_total = product.unit_price * qty
                    total += line_total
                    db.add(
                        SalesOrderItem(
                            order_id=order.id,
                            product_id=product.id,
                            quantity=qty,
                            unit_price=product.unit_price,
                            line_total=line_total,
                        )
                    )
                order.total_amount = total

            for entity_type, action, description in ACTIVITIES:
                db.add(Activity(entity_type=entity_type, action=action, description=description))

            db.commit()
            print(f"Seeded {len(customers)} customers, {len(products)} products, "
                  f"{len(SALES)} sales orders, {len(ACTIVITIES)} activities.")
        else:
            print("Database already seeded — skipping (rerun-safe).")

        # ---- Milestone 2: suppliers ----
        if db.query(Supplier).count() == 0:
            for name, contact, phone, email, address, city, state, gstin in SUPPLIERS:
                db.add(
                    Supplier(
                        name=name,
                        contact_person=contact,
                        phone=phone,
                        email=email,
                        address=address,
                        city=city,
                        state=state,
                        gstin=gstin,
                    )
                )
            db.flush()
            print("Seeded suppliers.")

        # ---- Milestone 2: purchase orders + related movements ----
        suppliers = db.query(Supplier).order_by(Supplier.id.asc()).all()
        products = db.query(Product).order_by(Product.id.asc()).all()
        if db.query(PurchaseOrder).count() == 0 and suppliers and products:
            for spec in PURCHASE_ORDERS:
                supplier = suppliers[spec["supplier"]]
                status = spec["status"]
                po = PurchaseOrder(
                    po_number=f"PO-{len(db.query(PurchaseOrder).all()) + 1:05d}",
                    supplier_id=supplier.id,
                    status=status,
                    total_amount=0.0,
                )
                db.add(po)
                db.flush()
                total = 0.0
                for idx, qty, price in spec["items"]:
                    product = products[idx]
                    line_total = price * qty
                    total += line_total
                    received = 0
                    if status == "received":
                        received = qty
                    elif status == "partially_received":
                        # First line fully received, second line partial.
                        received = qty if spec["items"].index((idx, qty, price)) == 0 else qty // 2
                    db.add(
                        PurchaseOrderItem(
                            purchase_order_id=po.id,
                            product_id=product.id,
                            quantity=qty,
                            unit_price=price,
                            line_total=line_total,
                            received_quantity=received,
                        )
                    )
                    if received > 0:
                        db.add(
                            InventoryMovement(
                                product_id=product.id,
                                movement_type="purchase_received",
                                quantity_change=received,
                                previous_quantity=max(0, product.quantity - received),
                                new_quantity=product.quantity,
                                ref_type="purchase_order",
                                ref_id=po.id,
                                description=f"PO {po.po_number} receipt: +{received} units",
                            )
                        )
                po.total_amount = total
            db.flush()
            print("Seeded purchase orders and receipt movements.")

        # ---- Milestone 2: standalone inventory movements ----
        STANDALONE_TYPES = ("manual_adjustment", "sale_confirmed", "sale_cancelled")
        has_standalone = (
            db.query(InventoryMovement)
            .filter(InventoryMovement.movement_type.in_(STANDALONE_TYPES))
            .first()
        )
        if not has_standalone and products:
            for idx, mtype, delta, prev, new_, ref_type, ref_id, desc in STANDALONE_MOVEMENTS:
                product = products[idx]
                db.add(
                    InventoryMovement(
                        product_id=product.id,
                        movement_type=mtype,
                        quantity_change=delta,
                        previous_quantity=prev,
                        new_quantity=new_,
                        ref_type=ref_type,
                        ref_id=ref_id,
                        description=desc,
                    )
                )
            db.flush()
            print("Seeded standalone inventory movements.")

        # ---- Milestone 2: follow-ups ----
        customers = db.query(Customer).order_by(Customer.id.asc()).all()
        if db.query(FollowUp).count() == 0 and customers:
            for idx, title, desc, sched, status in FOLLOW_UPS:
                customer = customers[idx]
                completed = datetime.now(timezone.utc) if status == "completed" else None
                db.add(
                    FollowUp(
                        customer_id=customer.id,
                        title=title,
                        description=desc,
                        scheduled_date=sched,
                        status=status,
                        completed_at=completed,
                    )
                )
            db.flush()
            print("Seeded follow-ups.")

        # ---- Milestone 3: automation workflows ----
        if db.query(AutomationWorkflow).count() == 0:
            for wf in WORKFLOWS:
                db.add(
                    AutomationWorkflow(
                        name=wf["name"],
                        description=wf["description"],
                        trigger_event_type=wf["trigger_event_type"],
                        enabled=True,
                        config=wf["config"],
                    )
                )
            db.flush()
            print(f"Seeded {len(WORKFLOWS)} automation workflows.")

        # ---- Milestone 3: sample notifications ----
        if db.query(Notification).count() == 0:
            for n in SAMPLE_NOTIFICATIONS:
                db.add(
                    Notification(
                        title=n["title"],
                        message=n["message"],
                        category=n["category"],
                        is_read=False,
                        dedupe_key="seed:sample:" + n["title"][:40],
                    )
                )
            db.flush()
            print(f"Seeded {len(SAMPLE_NOTIFICATIONS)} sample notifications.")

        if any([
            db.query(Supplier).count() > 0,
            db.query(PurchaseOrder).count() > 0,
            db.query(FollowUp).count() > 0,
            db.query(AutomationWorkflow).count() > 0,
            db.query(Notification).count() > 0,
        ]):
            db.commit()
            print("Milestone 2 data committed.")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
