
from datetime import datetime
from decimal import Decimal
from flask_login import UserMixin
from vaspsn import db

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin, finance, ops
    name = db.Column(db.String(100))
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Job(db.Model):
    __tablename__ = 'jobs'
    __table_args__ = (
        db.Index('idx_job_date', 'date'),
        db.Index('idx_job_code', 'job_code'),
        db.Index('idx_client', 'client'),
        db.Index('idx_approved_by', 'approved_by'),
        db.Index('idx_requester', 'requester'),
        db.Index('idx_reference_number', 'reference_number'),
        db.Index('idx_job_status', 'job_status'),
        db.Index('idx_month_bucket', 'month_bucket'),
    )

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    job_code = db.Column(db.String(500), nullable=False)
    client = db.Column(db.String(100), default='PSN')
    requester = db.Column(db.String(100))
    approved_by = db.Column(db.String(100))
    tracking_no = db.Column(db.String(100))

    # Job Type
    job_type = db.Column(db.String(20), default='Delivery')  # Delivery or Storage
    storage_description = db.Column(db.Text)

    # Manpower - Helper
    helper_qty = db.Column(db.Integer, default=0)
    helper_unit_cost = db.Column(db.Numeric(10, 2), default=100)
    helper_unit_selling = db.Column(db.Numeric(10, 2), default=250)
    helper_is_public_holiday = db.Column(db.Boolean, default=False)

    # Manpower - Technician
    technician_qty = db.Column(db.Integer, default=0)
    technician_unit_cost = db.Column(db.Numeric(10, 2), default=300)
    technician_unit_selling = db.Column(db.Numeric(10, 2), default=500)
    technician_is_public_holiday = db.Column(db.Boolean, default=False)
    technician_total_cost = db.Column(db.Numeric(10, 2), default=0)
    technician_total_selling = db.Column(db.Numeric(10, 2), default=0)

    # Legacy fields for backward compatibility
    manpower_qty = db.Column(db.Integer, default=0)
    manpower_type = db.Column(db.String(20), default='Helper')
    is_public_holiday = db.Column(db.Boolean, default=False)
    fte_unit_cost = db.Column(db.Numeric(10, 2), default=0)
    fte_total_cost = db.Column(db.Numeric(10, 2), default=0)
    fte_selling = db.Column(db.Numeric(10, 2), default=0)
    fte_total_selling = db.Column(db.Numeric(10, 2), default=0)

    # Transport/Equipment
    truck_qty = db.Column(db.Integer, default=0)
    truck_type = db.Column(db.String(100))
    truck_unit_cost = db.Column(db.Numeric(10, 2), default=0)
    truck_total_cost = db.Column(db.Numeric(10, 2), default=0)
    truck_unit_selling = db.Column(db.Numeric(10, 2), default=0)
    truck_total_selling = db.Column(db.Numeric(10, 2), default=0)

    # Packing Material
    packing_qty = db.Column(db.Integer, default=0)
    packing_unit_cost = db.Column(db.Numeric(10, 2), default=0)
    packing_unit_selling = db.Column(db.Numeric(10, 2), default=0)
    packing_total_cost = db.Column(db.Numeric(10, 2), default=0)
    packing_total_selling = db.Column(db.Numeric(10, 2), default=0)

    # Other costs/revenues
    other_cost = db.Column(db.Numeric(10, 2), default=0)
    other_revenue = db.Column(db.Numeric(10, 2), default=0)
    detention_hours = db.Column(db.Numeric(10, 2), default=0)
    detention_cost = db.Column(db.Numeric(10, 2), default=0)
    detention_charges = db.Column(db.Numeric(10, 2), default=0)
    entry_qty = db.Column(db.Integer, default=0)
    entry_charges = db.Column(db.Numeric(10, 2), default=0)
    entry_cost = db.Column(db.Numeric(10, 2), default=0)
    entry_revenue = db.Column(db.Numeric(10, 2), default=0)

    # Reference and return trip tracking
    reference_number = db.Column(db.String(50))
    return_of_job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'), nullable=True)
    supporting_document = db.Column(db.Text)  # JSON array of file paths for attached documents (unlimited length)

    # Commercial
    pi_no = db.Column(db.String(100))
    pi_approval = db.Column(db.String(20), default='Pending')  # Pending/Approved/Rejected
    pi_retention_5pct = db.Column(db.Numeric(10, 2), default=0)
    po_no = db.Column(db.String(100))
    invoice_no = db.Column(db.String(100))
    job_status = db.Column(db.String(20), default='Planned')  # Planned/In Progress/Done/Billed/Paid
    
    # Resource Assignments
    assigned_manpower = db.Column(db.Text)  # JSON array of manpower names
    assigned_trucks = db.Column(db.Text)  # JSON array of truck numbers
    route_from = db.Column(db.String(200))
    route_to = db.Column(db.String(200))

    # Derived fields
    cost_total = db.Column(db.Numeric(10, 2), default=0)
    selling_total = db.Column(db.Numeric(10, 2), default=0)
    gross_margin = db.Column(db.Numeric(10, 2), default=0)
    margin_pct = db.Column(db.Numeric(5, 2), default=0)
    month_bucket = db.Column(db.String(7))  # YYYY-MM

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    payments = db.relationship('Payment', backref='job', lazy=True)

class Payment(db.Model):
    __tablename__ = 'payments'
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    invoice_no = db.Column(db.String(100))
    pi_no = db.Column(db.String(100))
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    currency = db.Column(db.String(10), default='AED')
    method = db.Column(db.String(50))
    reference = db.Column(db.String(100))
    notes = db.Column(db.Text)
    status = db.Column(db.String(30), default='Not Received')  # Not Received/Partially Received/Received
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    entity = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer)
    action = db.Column(db.String(50), nullable=False)
    diff_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Manpower(db.Model):
    __tablename__ = 'manpower'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    status = db.Column(db.String(20), default='available')  # available, assigned, off-duty
    photo_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Truck(db.Model):
    __tablename__ = 'trucks'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    truck_number = db.Column(db.String(50))
    truck_type = db.Column(db.String(50))
    status = db.Column(db.String(20), default='available')  # available, assigned, maintenance
    photo_path = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Location(db.Model):
    __tablename__ = 'locations'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)