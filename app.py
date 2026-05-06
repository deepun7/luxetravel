import os
import random
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import random

from models import db, User, OTP, Location, Route, Schedule, Booking, Passenger, Payment

app = Flask(__name__)
# Secret key for secure sessions
app.secret_key = os.environ.get('SECRET_KEY', 'super-secret-development-key-change-in-prod')

# Database configuration (SQLite for development)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ticketbooking.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database mapping
db.init_app(app)

# --- Ensure DB is created before first request ---
with app.app_context():
    db.create_all()

# --- Helper Function for OTP ---
def send_otp_email(email, otp_code):
    """
    MOCK EMAIL FUNCTION
    In a real app, integrate Flask-Mail here.
    For now, we print to the console as requested by the user.
    """
    print("="*40)
    print(f"📧 MOCK EMAIL SENT TO: {email}")
    print(f"🔑 YOUR OTP IS: {otp_code}")
    print("="*40)

@app.context_processor
def inject_user():
    user = None
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if not user:
            # Clear old corrupted sessions from dropped DBs
            session.pop('user_id', None)
    return dict(user=user)

# --- Routes ---

@app.route('/')
def home():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user and user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
            
    locations = Location.query.all()
    return render_template('home.html', locations=locations)

@app.route('/results')
def search_results():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user and user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
            
    mode = request.args.get('mode')
    origin_code = request.args.get('origin')
    destination_code = request.args.get('destination')
    date_str = request.args.get('date') # Expected YYYY-MM-DD
    passengers = int(request.args.get('passengers', 1))

    # Basic Validation
    if not all([mode, origin_code, destination_code, date_str]):
        flash("Please provide all search parameters.", "error")
        return redirect(url_for('home'))

    # Parse date
    try:
        search_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        flash("Invalid date format.", "error")
        return redirect(url_for('home'))

    # Load locations
    origin = Location.query.filter_by(code=origin_code).first()
    destination = Location.query.filter_by(code=destination_code).first()

    if not origin or not destination:
        flash("Invalid origin or destination.", "error")
        return redirect(url_for('home'))

    # Find Route
    route = Route.query.filter_by(origin_id=origin.id, destination_id=destination.id, mode=mode).first()
    
    if not route:
        # Create a mock route dynamically if it doesn't exist
        import random
        dist = random.randint(300, 1500)
        route = Route(origin_id=origin.id, destination_id=destination.id, mode=mode, distance_km=dist)
        db.session.add(route)
        db.session.commit()
    
    schedules_list = []
    if route:
        # Get schedules for that route on that day
        # In a real app we'd do a better between date check, simplistic approach:
        start_of_day = datetime.combine(search_date, datetime.min.time())
        end_of_day = start_of_day + timedelta(days=1)
        
        schedules_list = Schedule.query.filter(
            Schedule.route_id == route.id,
            Schedule.departure_time >= start_of_day,
            Schedule.departure_time < end_of_day
        ).all()
        
        # --- INFINITE INVENTORY GENERATOR ---
        if not schedules_list and route:
            import json
            import random
            
            # Generate 3-5 schedules on the fly
            num_schedules = random.randint(3, 5)
            new_schedules = []
            
            for _ in range(num_schedules):
                # Randomize times
                dep_hour = random.randint(5, 22)
                dep_minute = random.choice([0, 15, 30, 45])
                dep_time = datetime.combine(search_date, datetime.min.time()) + timedelta(hours=dep_hour, minutes=dep_minute)
                
                # Duration & Price based on mode
                if route.mode == 'flight':
                    dur_hours = random.uniform(1.5, 3.5)
                    price = float(random.randint(40, 120) * 100)
                    vehicle = random.choice(["Airbus A320", "Boeing 737", "Vistara A321", "IndiGo A320neo"])
                    total_seats = 60
                elif route.mode == 'bus':
                    dur_hours = random.uniform(6, 14)
                    price = float(random.randint(80, 250) * 10)
                    vehicle = random.choice(["Volvo Multi-Axle Sleeper", "Scania Semi-Sleeper", "BharatBenz AC Sleeper"])
                    total_seats = 36
                else:
                    dur_hours = random.uniform(5, 18)
                    price = float(random.randint(100, 350) * 10)
                    vehicle = random.choice(["Rajdhani Express", "Shatabdi Express", "Vande Bharat", "Duronto Express"])
                    total_seats = 120
                    
                arr_time = dep_time + timedelta(hours=dur_hours)
                
                # Mock some booked seats
                all_seats = []
                if route.mode == 'flight':
                    all_seats = [f"{r}{s}" for r in range(1, 11) for s in ['A','B','C','D','E','F']]
                elif route.mode == 'bus':
                    all_seats = [f"{b}{n}" for n in range(1, 19) for b in ['L', 'U']]
                else:
                    all_seats = [f"S{n}" for n in range(1, total_seats + 1)]
                
                num_booked = int(total_seats * random.uniform(0.1, 0.6))
                booked_seats = random.sample(all_seats, num_booked)
                
                s = Schedule(
                    route_id=route.id,
                    departure_time=dep_time,
                    arrival_time=arr_time,
                    base_price=price,
                    vehicle_identifier=vehicle,
                    total_seats=total_seats,
                    booked_seats=json.dumps(booked_seats)
                )
                db.session.add(s)
                new_schedules.append(s)
                
            db.session.commit()
            schedules_list = new_schedules
        # ------------------------------------

        # Sort logic
        sort_by = request.args.get('sort', 'price') # default 'price'
        if sort_by == 'time':
            schedules_list.sort(key=lambda s: s.departure_time)
        elif sort_by == 'duration':
            schedules_list.sort(key=lambda s: s.duration)
        else: # price
            schedules_list.sort(key=lambda s: s.base_price)

    return render_template(
        'search_results.html', 
        schedules=schedules_list, 
        mode=mode, 
        origin=origin, 
        destination=destination, 
        date=search_date,
        passengers=passengers,
        sort_by=request.args.get('sort', 'price')
    )

@app.route('/seat-map/<int:schedule_id>')
def seat_map(schedule_id):
    if 'user_id' not in session:
        flash("Please log in to continue booking.", "error")
        # Save where they wanted to go
        session['next_url'] = url_for('seat_map', schedule_id=schedule_id, passengers=request.args.get('passengers', 1))
        return redirect(url_for('login'))

    user = User.query.get(session['user_id'])
    if user and user.role == 'admin':
        return redirect(url_for('admin_dashboard'))

    schedule = Schedule.query.get_or_404(schedule_id)
    passengers = int(request.args.get('passengers', 1))
    
    # Let's calculate demand multiplier (simple logic: >= 70% full = 1.2x price)
    booked_list = schedule.get_booked_seats()
    fill_rate = len(booked_list) / max(schedule.total_seats, 1)
    
    demand_multiplier = 1.0
    if fill_rate >= 0.7:
        demand_multiplier = 1.2
    elif fill_rate >= 0.5:
        demand_multiplier = 1.1

    return render_template(
        'seat_map.html', 
        schedule=schedule, 
        booked_seats=booked_list, 
        passengers=passengers,
        demand_multiplier=demand_multiplier
    )

@app.route('/passenger-details/<int:schedule_id>', methods=['POST'])
def passenger_details(schedule_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = User.query.get(session['user_id'])
    if user and user.role == 'admin':
        return redirect(url_for('admin_dashboard'))

    schedule = Schedule.query.get_or_404(schedule_id)
    selected_seats_json = request.form.get('selected_seats_input', '[]')
    import json
    try:
        selected_seats = json.loads(selected_seats_json)
    except:
        selected_seats = []
        
    passengers = len(selected_seats) if selected_seats else int(request.args.get('passengers', 1))

    # Calculate total fare again
    demand_multiplier = 1.0
    booked_list = schedule.get_booked_seats()
    fill_rate = len(booked_list) / max(schedule.total_seats, 1)
    if fill_rate >= 0.7:
        demand_multiplier = 1.2
    elif fill_rate >= 0.5:
        demand_multiplier = 1.1
        
    base_total = schedule.base_price * passengers * demand_multiplier
    
    # Calculate seat fees
    seat_fees = 0
    if schedule.route.mode == 'flight':
        for seat in selected_seats:
            if seat.endswith('A') or seat.endswith('F'): seat_fees += 500
            elif seat.endswith('C') or seat.endswith('D'): seat_fees += 200
    elif schedule.route.mode == 'bus':
        for seat in selected_seats:
            if seat.endswith('3'): seat_fees += 300 # premium sleeper
            
    grand_total = base_total + seat_fees
    
    # Store temporary booking data in session for the next step
    session['temp_booking'] = {
        'schedule_id': schedule.id,
        'selected_seats': selected_seats,
        'grand_total': grand_total,
        'passengers_count': passengers
    }

    return render_template(
        'passenger_details.html',
        schedule=schedule,
        selected_seats=selected_seats,
        grand_total=grand_total,
        passengers=passengers
    )

@app.route('/checkout', methods=['POST'])
def checkout():
    if 'user_id' not in session or 'temp_booking' not in session:
        return redirect(url_for('home'))

    user = User.query.get(session['user_id'])
    if user and user.role == 'admin':
        return redirect(url_for('admin_dashboard'))

    temp_booking = session['temp_booking']
    schedule = Schedule.query.get(temp_booking['schedule_id'])
    
    passengers_data = []
    for i in range(temp_booking['passengers_count']):
        passengers_data.append({
            'first_name': request.form.get(f'first_name_{i}'),
            'last_name': request.form.get(f'last_name_{i}'),
            'age': request.form.get(f'age_{i}'),
            'gender': request.form.get(f'gender_{i}'),
            'seat': temp_booking['selected_seats'][i] if temp_booking['selected_seats'] else None
        })

    session['temp_passengers'] = passengers_data
    
    return render_template(
        'checkout.html', 
        schedule=schedule,
        grand_total=temp_booking['grand_total'],
        passengers_data=passengers_data
    )

import uuid

@app.route('/process-payment', methods=['POST'])
def process_payment():
    if 'user_id' not in session or 'temp_booking' not in session or 'temp_passengers' not in session:
        return redirect(url_for('home'))

    user = User.query.get(session['user_id'])
    if user and user.role == 'admin':
        return redirect(url_for('admin_dashboard'))

    temp_booking = session['temp_booking']
    passengers_data = session['temp_passengers']
    schedule = Schedule.query.get(temp_booking['schedule_id'])
    
    payment_method = request.form.get('payment_method', 'credit_card')
    
    # 1. Create Booking
    # Generate unique 6-char alphanumeric booking reference
    import string
    import random
    ref = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    
    booking = Booking(
        user_id=session['user_id'],
        schedule_id=schedule.id,
        booking_reference=ref,
        status='confirmed',
        total_amount=temp_booking['grand_total']
    )
    db.session.add(booking)
    db.session.flush() # To get booking.id
    
    # 2. Add Passengers
    for p_data in passengers_data:
        passenger = Passenger(
            booking_id=booking.id,
            first_name=p_data['first_name'],
            last_name=p_data['last_name'],
            age=int(p_data['age']),
            gender=p_data['gender'],
            seat_number=p_data['seat']
        )
        db.session.add(passenger)
        
    # 3. Add Payment Record
    import random
    import string
    txn_id_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
    transaction_id = f"TXN-{txn_id_str}"
    payment = Payment(
        booking_id=booking.id,
        transaction_id=transaction_id,
        payment_method=payment_method,
        amount=temp_booking['grand_total'],
        status='success'
    )
    db.session.add(payment)
    
    # 4. Update Schedule Booked Seats
    if temp_booking['selected_seats']:
        current_booked = schedule.get_booked_seats()
        import json
        current_booked.extend(temp_booking['selected_seats'])
        schedule.booked_seats = json.dumps(current_booked)
        
    db.session.commit()
    
    # Clean up session
    session.pop('temp_booking', None)
    session.pop('temp_passengers', None)
    
    flash(f"Booking confirmed! Your reference is {ref}", "success")
    return redirect(url_for('booking_success', booking_ref=ref))

@app.route('/booking-success/<booking_ref>')
def booking_success(booking_ref):
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    booking = Booking.query.filter_by(booking_reference=booking_ref, user_id=session['user_id']).first_or_404()
    return render_template('booking_success.html', booking=booking)

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    user = User.query.get(session['user_id'])
    if user and user.role == 'admin':
        return redirect(url_for('admin_dashboard'))
        
    # Get all bookings for the user, ordered by created_at descending
    bookings = Booking.query.filter_by(user_id=user.id).order_by(Booking.created_at.desc()).all()
    
    return render_template('dashboard.html', user=user, bookings=bookings)

@app.route('/cancel-booking/<int:booking_id>', methods=['POST'])
def cancel_booking(booking_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    user = User.query.get(session['user_id'])
    if user and user.role == 'admin':
        return redirect(url_for('admin_dashboard'))
        
    booking = Booking.query.filter_by(id=booking_id, user_id=session['user_id']).first_or_404()
    
    if booking.status != 'cancelled':
        # 1. Update status
        booking.status = 'cancelled'
        
        # 2. Free up seats in the schedule
        schedule = booking.schedule
        booked_seats_json = schedule.get_booked_seats()
        
        for passenger in booking.passengers:
            if passenger.seat_number and passenger.seat_number in booked_seats_json:
                booked_seats_json.remove(passenger.seat_number)
                
        import json
        schedule.booked_seats = json.dumps(booked_seats_json)
        
        db.session.commit()
        flash(f"Booking {booking.booking_reference} has been successfully cancelled. Refund initiated.", "success")
    else:
        flash("This booking is already cancelled.", "info")
        
    return redirect(url_for('dashboard'))

@app.route('/admin')
def admin_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    user = User.query.get(session['user_id'])
    if not user or user.role != 'admin':
        flash('Unauthorized access detected.', 'error')
        return redirect(url_for('home'))
        
    # Get overall stats
    total_bookings = Booking.query.count()
    total_revenue = db.session.query(db.func.sum(Booking.total_amount)).filter_by(status='confirmed').scalar() or 0.0
    
    # Get recent bookings
    recent_bookings = Booking.query.order_by(Booking.created_at.desc()).limit(10).all()
    
    # Get schedules for inventory overview
    schedules = Schedule.query.filter(Schedule.departure_time >= datetime.now()).order_by(Schedule.departure_time).limit(15).all()
    
    routes = Route.query.all()
    
    return render_template('admin_dashboard.html', 
                           total_bookings=total_bookings, 
                           total_revenue=total_revenue,
                           recent_bookings=recent_bookings,
                           schedules=schedules,
                           routes=routes)

@app.route('/admin/add-schedule', methods=['POST'])
def add_schedule():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if not user or user.role != 'admin':
        return redirect(url_for('home'))
        
    route_id = request.form.get('route_id')
    dep_time_str = request.form.get('departure_time')
    arr_time_str = request.form.get('arrival_time')
    base_price = request.form.get('base_price')
    vehicle = request.form.get('vehicle_identifier')
    total_seats = request.form.get('total_seats')
    
    try:
        dep_time = datetime.strptime(dep_time_str, '%Y-%m-%dT%H:%M')
        arr_time = datetime.strptime(arr_time_str, '%Y-%m-%dT%H:%M')
        new_s = Schedule(
            route_id=int(route_id),
            departure_time=dep_time,
            arrival_time=arr_time,
            base_price=float(base_price),
            vehicle_identifier=vehicle,
            total_seats=int(total_seats)
        )
        db.session.add(new_s)
        db.session.commit()
        flash('Schedule added successfully!', 'success')
    except Exception as e:
        flash(f'Error adding schedule: {str(e)}', 'error')
        
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete-schedule/<int:schedule_id>', methods=['POST'])
def delete_schedule(schedule_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if not user or user.role != 'admin':
        return redirect(url_for('home'))
        
    schedule = Schedule.query.get_or_404(schedule_id)
    try:
        # Delete related bookings first if any
        Booking.query.filter_by(schedule_id=schedule.id).delete()
        db.session.delete(schedule)
        db.session.commit()
        flash('Schedule and its related bookings deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting schedule: {str(e)}', 'error')
        
    return redirect(url_for('admin_dashboard'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    # If already logged in, redirect to home
    if 'user_id' in session:
        return redirect(url_for('home'))

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role_input = request.form.get('role', 'user')

        # Check if user exists
        existing_user = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing_user:
            flash('Username or Email already exists.', 'error')
            return redirect(url_for('register'))

        # Hash password and create unverified user
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, email=email, password_hash=hashed_password, is_verified=False, role=role_input)
        db.session.add(new_user)
        db.session.commit()

        # Generate 6 digit OTP
        otp_code = str(random.randint(100000, 999999))
        
        # Save OTP to DB (valid for 10 minutes)
        otp_record = OTP(
            user_id=new_user.id,
            otp_code=otp_code,
            purpose='verification',
            expires_at=datetime.now() + timedelta(minutes=10)
        )
        db.session.add(otp_record)
        db.session.commit()

        # "Send" the email
        send_otp_email(email, otp_code)
        
        # Store email in session to know who is trying to verify
        session['verify_email'] = email
        session['mock_otp'] = otp_code # Store for display purposes only in this mock app
        flash('Registration successful. Please check your email for the OTP.', 'success')
        return redirect(url_for('verify_otp'))

    return render_template('auth/register.html')

@app.route('/verify', methods=['GET', 'POST'])
def verify_otp():
    email = session.get('verify_email')
    if not email:
        flash('No pending verification found. Please register or login.', 'error')
        return redirect(url_for('login'))

    if request.method == 'POST':
        otp_input = request.form.get('otp')
        user = User.query.filter_by(email=email).first()

        if user:
            # Find the latest valid OTP for this user
            otp_record = OTP.query.filter_by(user_id=user.id, purpose='verification').order_by(OTP.id.desc()).first()

            if otp_record and otp_record.otp_code == otp_input and otp_record.is_valid():
                # Success! Verify user
                user.is_verified = True
                
                # Clean up OTP
                db.session.delete(otp_record)
                db.session.commit()
                
                # Clear pending verification from session
                session.pop('verify_email', None)
                
                flash('Email verified successfully! You can now log in.', 'success')
                return redirect(url_for('login'))
            else:
                flash('Invalid or expired OTP.', 'error')
        else:
            flash('Error finding user.', 'error')

    # For display purposes only in this mock app
    mock_otp = session.get('mock_otp')
    return render_template('auth/verify_otp.html', email=email, mock_otp=mock_otp)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('home'))

    if request.method == 'POST':
        identifier = request.form.get('identifier') # Can be username or email
        password = request.form.get('password')
        role_input = request.form.get('role', 'user')

        user = User.query.filter((User.username == identifier) | (User.email == identifier)).first()

        if user and check_password_hash(user.password_hash, password):
            if user.role != role_input:
                flash(f'Account exists, but not as an {role_input.capitalize()}. Please select the correct role.', 'error')
                return redirect(url_for('login'))
                
            if not user.is_verified:
                # If they remember password but didn't verify, we can resend OTP here
                session['verify_email'] = user.email
                
                # Gen new OTP
                otp_code = str(random.randint(100000, 999999))
                otp_record = OTP(
                    user_id=user.id,
                    otp_code=otp_code,
                    purpose='verification',
                    expires_at=datetime.now() + timedelta(minutes=10)
                )
                db.session.add(otp_record)
                db.session.commit()
                send_otp_email(user.email, otp_code)
                
                session['mock_otp'] = otp_code # Store for display purposes only
                
                flash('Account not verified. A new OTP has been sent to your email.', 'error')
                return redirect(url_for('verify_otp'))
            
            # Login successful
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Logged in successfully.', 'success')
            
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
                
            return redirect(url_for('home'))
        else:
            flash('Invalid username/email or password.', 'error')

    return render_template('auth/login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('home'))

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        
        if user:
            # Generate 6 digit OTP for reset
            otp_code = str(random.randint(100000, 999999))
            
            # Save Reset OTP to DB (valid for 10 minutes)
            otp_record = OTP(
                user_id=user.id,
                otp_code=otp_code,
                purpose='reset',
                expires_at=datetime.now() + timedelta(minutes=10)
            )
            db.session.add(otp_record)
            db.session.commit()

            # "Send" the email
            send_otp_email(email, otp_code)
            
            flash('If an account exists with that email, a reset OTP has been sent.', 'success')
            return render_template('auth/forgot_password.html', step='reset', email=email)
        else:
            # For security, say the same thing even if user doesn't exist to prevent email enumeration
            flash('If an account exists with that email, a reset OTP has been sent.', 'success')
            return redirect(url_for('login'))
            
    return render_template('auth/forgot_password.html', step='request')

@app.route('/reset-password', methods=['POST'])
def reset_password():
    email = request.form.get('email')
    otp_input = request.form.get('otp')
    new_password = request.form.get('password')
    
    user = User.query.filter_by(email=email).first()
    if user:
        # Find latest valid reset OTP
        otp_record = OTP.query.filter_by(user_id=user.id, purpose='reset').order_by(OTP.id.desc()).first()
        
        if otp_record and otp_record.otp_code == otp_input and otp_record.is_valid():
            # Update password
            user.password_hash = generate_password_hash(new_password)
            
            # Clean up OTP
            db.session.delete(otp_record)
            db.session.commit()
            
            flash('Password reset successfully. You can now log in.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Invalid or expired OTP for password reset.', 'error')
            return render_template('auth/forgot_password.html', step='reset', email=email)
            
    flash('Error occurred during reset.', 'error')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(host="0.0.0.0", debug=True, port=5001)
