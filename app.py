
import os
from vaspsn import create_app, db
from vaspsn.models import User
from werkzeug.security import generate_password_hash
import click

app = create_app()

def init_database():
    """Initialize database with tables and admin user"""
    with app.app_context():
        try:
            # Create all tables
            db.create_all()

            # Create admin user if not exists
            admin = User.query.filter_by(email='admin@vaspsn.com').first()
            if not admin:
                admin = User(
                    email='admin@vaspsn.com',
                    password_hash=generate_password_hash('admin123'),
                    role='admin',
                    name='System Admin',
                    active=True
                )
                db.session.add(admin)
                db.session.commit()
                print('✅ Database initialized with admin user')
        except Exception as e:
            print(f"Database initialization error: {e}")
            import traceback
            traceback.print_exc()

# Initialize database on startup (both dev and production)
init_database()

@app.cli.command('seed-admin')
def seed_admin():
    """Create initial admin user"""
    admin = User.query.filter_by(email='admin@vaspsn.com').first()
    if not admin:
        admin = User(
            email='admin@vaspsn.com',
            password_hash=generate_password_hash('admin123'),
            role='admin',
            name='System Admin',
            active=True
        )
        db.session.add(admin)
        db.session.commit()
        print('Admin user created: admin@vaspsn.com / admin123')
    else:
        print('Admin user already exists')

@app.route('/')
def index():
    from flask import redirect, url_for
    return redirect(url_for('auth.login'))

if __name__ == '__main__':
    # Use debug=False in production
    debug_mode = os.environ.get('FLASK_ENV') != 'production'
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
