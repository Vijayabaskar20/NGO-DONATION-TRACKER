from flask import Flask, render_template, request, redirect, session, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import date
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import extract, func
from functools import wraps

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ngo.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'your_secret_key'

db = SQLAlchemy(app)

# Models
class Donor(db.Model):
    donor_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100))
    phone = db.Column(db.String(15))
    address = db.Column(db.Text)

class Purpose(db.Model):
    purpose_id = db.Column(db.Integer, primary_key=True)
    purpose_name = db.Column(db.String(100))

class Donation(db.Model):
    donation_id = db.Column(db.Integer, primary_key=True)
    donor_id = db.Column(db.Integer, db.ForeignKey('donor.donor_id'))
    amount = db.Column(db.Float)
    mode = db.Column(db.String(50))
    donation_date = db.Column(db.Date)
    purpose_id = db.Column(db.Integer, db.ForeignKey('purpose.purpose_id'))

    donor = db.relationship('Donor', backref='donations')
    purpose = db.relationship('Purpose', backref='donations')

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True)
    password_hash = db.Column(db.String(128))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please login first.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            flash("Logged in successfully!", "success")
            return redirect(url_for('index'))
        else:
            flash("Invalid username or password.", "danger")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash("Logged out.", "info")
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    return redirect(url_for('view_donations'))

@app.route('/add-donor', methods=['GET', 'POST'])
@login_required
def add_donor():
    if request.method == 'POST':
        donor = Donor(
            name=request.form['name'],
            email=request.form['email'],
            phone=request.form['phone'],
            address=request.form['address']
        )
        db.session.add(donor)
        db.session.commit()
        flash("Donor added.", "success")
        return redirect(url_for('add_donation'))
    return render_template('add_donor.html')

@app.route('/add-donation', methods=['GET', 'POST'])
@login_required
def add_donation():
    donors = Donor.query.all()
    purposes = Purpose.query.all()
    if request.method == 'POST':
        donation = Donation(
            donor_id=request.form['donor_id'],
            amount=request.form['amount'],
            mode=request.form['mode'],
            donation_date=date.today(),
            purpose_id=request.form['purpose_id']
        )
        db.session.add(donation)
        db.session.commit()
        flash("Donation recorded.", "success")
        return redirect(url_for('view_donations'))
    return render_template('add_donation.html', donors=donors, purposes=purposes)

@app.route('/view-donations')
@login_required
def view_donations():
    donations = Donation.query.all()
    return render_template('view_donations.html', donations=donations)

@app.route('/monthly-report')
@login_required
def monthly_report():
    results = (
        db.session.query(
            extract('year', Donation.donation_date).label('year'),
            extract('month', Donation.donation_date).label('month'),
            func.sum(Donation.amount).label('total_amount')
        )
        .group_by('year', 'month')
        .order_by('year', 'month')
        .all()
    )
    return render_template('monthly_report.html', results=results)

@app.route('/donors')
@login_required
def list_donors():
    donors = Donor.query.all()
    return render_template('list_donors.html', donors=donors)

@app.route('/donor/<int:donor_id>')
@login_required
def donor_detail(donor_id):
    donor = Donor.query.get_or_404(donor_id)
    donations = Donation.query.filter_by(donor_id=donor_id).all()
    return render_template('donor_detail.html', donor=donor, donations=donations)

@app.route('/delete-donor/<int:donor_id>', methods=['POST'])
@login_required
def delete_donor(donor_id):
    donor = Donor.query.get_or_404(donor_id)

    # Optional: prevent deletion if donor has donations
    if donor.donations:
        flash("Cannot delete donor with donation history.", "danger")
        return redirect(url_for('list_donors'))

    db.session.delete(donor)
    db.session.commit()
    flash("Donor deleted successfully.", "success")
    return redirect(url_for('list_donors'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if Purpose.query.count() == 0:
            db.session.add_all([
                Purpose(purpose_name="Education"),
                Purpose(purpose_name="Healthcare"),
                Purpose(purpose_name="Disaster Relief")
            ])
            db.session.commit()
        if User.query.filter_by(username='admin').first() is None:
            admin = User(username='admin')
            admin.set_password('admin123')  # Change password later!
            db.session.add(admin)
            db.session.commit()
    app.run(debug=True)
