from datetime import datetime, timezone, timedelta
from flask_sqlalchemy import SQLAlchemy

# Initialize SQLAlchemy instance without an app yet
db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    is_verified = db.Column(db.Boolean, default=False)
    role = db.Column(db.String(20), default='user') # 'user' or 'admin'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<User {self.username}>'

class OTP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    otp_code = db.Column(db.String(6), nullable=False)
    purpose = db.Column(db.String(20), nullable=False) # 'verification' or 'reset'
    expires_at = db.Column(db.DateTime, nullable=False)
    
    # Relationship to user
    user = db.relationship('User', backref=db.backref('otps', lazy=True))
    
    def is_valid(self):
        # Allow naive datetimes strictly for this lightweight local scope
        return datetime.now() < self.expires_at

    def __repr__(self):
        return f'<OTP {self.otp_code} for user_id={self.user_id}>'

class Location(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    city_name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(10), unique=True, nullable=False) # e.g. DEL, BOM

    def __repr__(self):
        return f'<Location {self.city_name} ({self.code})>'

class Route(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    origin_id = db.Column(db.Integer, db.ForeignKey('location.id'), nullable=False)
    destination_id = db.Column(db.Integer, db.ForeignKey('location.id'), nullable=False)
    mode = db.Column(db.String(20), nullable=False) # 'flight', 'bus', 'train'
    distance_km = db.Column(db.Integer, nullable=False)

    origin = db.relationship('Location', foreign_keys=[origin_id])
    destination = db.relationship('Location', foreign_keys=[destination_id])

    def __repr__(self):
        return f'<Route {self.mode}: {self.origin.code} -> {self.destination.code}>'

class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    route_id = db.Column(db.Integer, db.ForeignKey('route.id'), nullable=False)
    departure_time = db.Column(db.DateTime, nullable=False)
    arrival_time = db.Column(db.DateTime, nullable=False)
    base_price = db.Column(db.Float, nullable=False)
    vehicle_identifier = db.Column(db.String(100), nullable=False) # e.g. "Airbus A320", "Volvo Sleeper", "Rajdhani Exp"
    total_seats = db.Column(db.Integer, nullable=False)
    booked_seats = db.Column(db.Text, default="[]") # JSON string array of booked seat IDs e.g. '["1A", "2B"]'

    route = db.relationship('Route', backref=db.backref('schedules', lazy=True))

    @property
    def duration(self):
        return self.arrival_time - self.departure_time

    def get_booked_seats(self):
        import json
        try:
            return json.loads(self.booked_seats)
        except:
            return []

    def __repr__(self):
        return f'<Schedule {self.vehicle_identifier} on {self.departure_time.strftime("%Y-%m-%d")}>'

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    schedule_id = db.Column(db.Integer, db.ForeignKey('schedule.id'), nullable=False)
    booking_reference = db.Column(db.String(20), unique=True, nullable=False)
    status = db.Column(db.String(20), default='pending') # pending, confirmed, cancelled
    total_amount = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('bookings', lazy=True))
    schedule = db.relationship('Schedule', backref=db.backref('bookings', lazy=True))

    def __repr__(self):
        return f'<Booking {self.booking_reference} (Status: {self.status})>'

class Passenger(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    seat_number = db.Column(db.String(10), nullable=True) # E.g., "1A", "U12"

    booking = db.relationship('Booking', backref=db.backref('passengers', lazy=True, cascade='all, delete-orphan'))

    def __repr__(self):
        return f'<Passenger {self.first_name} {self.last_name}>'

class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=False)
    transaction_id = db.Column(db.String(100), unique=True, nullable=False)
    payment_method = db.Column(db.String(50), nullable=False) # 'credit_card', 'upi', 'net_banking'
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='success') # success, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    booking = db.relationship('Booking', backref=db.backref('payment', uselist=False))

    def __repr__(self):
        return f'<Payment {self.transaction_id} for Booking {self.booking_id}>'

