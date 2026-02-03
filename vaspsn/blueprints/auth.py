
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from vaspsn import db, login_manager
from vaspsn.models import User

auth_bp = Blueprint('auth', __name__)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        # Check if it's a DSV email and password is 112233
        if email and email.lower().endswith('@dsv.com') and password == '112233':
            # Check if user exists
            user = User.query.filter_by(email=email).first()

            # If user doesn't exist, create them as an ops user
            if not user:
                user = User(
                    email=email,
                    password_hash=generate_password_hash('112233'),
                    role='ops',
                    name=email.split('@')[0].replace('.', ' ').title(),
                    active=True
                )
                db.session.add(user)
                db.session.commit()

            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('jobs.list_jobs'))

        flash('Invalid email or password. Use a DSV email (@dsv.com) and password 112233', 'error')

    return render_template('auth/login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))