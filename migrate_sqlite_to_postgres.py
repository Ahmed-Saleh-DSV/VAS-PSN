
"""
One-time migration script to move data from SQLite to PostgreSQL
"""
from vaspsn import create_app, db
from vaspsn.models import Job, User, Payment, Manpower, Truck, Location
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import os

app = create_app()

# SQLite database path
sqlite_path = 'sqlite:///vaspsn.db'

def migrate_data():
    """Migrate all data from SQLite to PostgreSQL"""
    
    # Create SQLite engine
    sqlite_engine = create_engine(sqlite_path)
    SqliteSession = sessionmaker(bind=sqlite_engine)
    sqlite_session = SqliteSession()
    
    with app.app_context():
        try:
            print("Starting migration from SQLite to PostgreSQL...")
            
            # Get counts from SQLite
            sqlite_jobs = sqlite_session.execute(text("SELECT COUNT(*) FROM jobs")).scalar()
            sqlite_users = sqlite_session.execute(text("SELECT COUNT(*) FROM users")).scalar()
            
            print(f"\nFound in SQLite:")
            print(f"  - {sqlite_jobs} jobs")
            print(f"  - {sqlite_users} users")
            
            # Migrate Users (skip if admin already exists)
            print("\n1. Migrating users...")
            users_data = sqlite_session.execute(text("""
                SELECT id, email, password_hash, role, name, active, created_at 
                FROM users
            """)).fetchall()
            
            for user_row in users_data:
                existing = db.session.execute(text(
                    "SELECT id FROM users WHERE email = :email"
                ), {"email": user_row[1]}).fetchone()
                
                if not existing:
                    db.session.execute(text("""
                        INSERT INTO users (email, password_hash, role, name, active, created_at)
                        VALUES (:email, :password_hash, :role, :name, :active, :created_at)
                    """), {
                        "email": user_row[1],
                        "password_hash": user_row[2],
                        "role": user_row[3],
                        "name": user_row[4],
                        "active": user_row[5],
                        "created_at": user_row[6]
                    })
            print(f"  ✓ Migrated {len(users_data)} users")
            
            # Migrate Jobs
            print("\n2. Migrating jobs...")
            jobs_data = sqlite_session.execute(text("""
                SELECT * FROM jobs ORDER BY id
            """)).fetchall()
            
            # Get column names
            jobs_columns = sqlite_session.execute(text("PRAGMA table_info(jobs)")).fetchall()
            column_names = [col[1] for col in jobs_columns]
            
            migrated_count = 0
            for job_row in jobs_data:
                job_dict = dict(zip(column_names, job_row))
                
                # Build INSERT statement dynamically
                cols = [c for c in column_names if c != 'id']
                placeholders = [f":{c}" for c in cols]
                
                insert_sql = f"""
                    INSERT INTO jobs ({', '.join(cols)})
                    VALUES ({', '.join(placeholders)})
                """
                
                # Prepare values
                values = {c: job_dict[c] for c in cols}
                
                db.session.execute(text(insert_sql), values)
                migrated_count += 1
                
                if migrated_count % 50 == 0:
                    print(f"  ... migrated {migrated_count} jobs")
            
            print(f"  ✓ Migrated {migrated_count} jobs")
            
            # Migrate Payments if they exist
            try:
                print("\n3. Migrating payments...")
                payments_data = sqlite_session.execute(text("""
                    SELECT * FROM payments ORDER BY id
                """)).fetchall()
                
                if payments_data:
                    payments_columns = sqlite_session.execute(text("PRAGMA table_info(payments)")).fetchall()
                    payment_column_names = [col[1] for col in payments_columns]
                    
                    for payment_row in payments_data:
                        payment_dict = dict(zip(payment_column_names, payment_row))
                        cols = [c for c in payment_column_names if c != 'id']
                        placeholders = [f":{c}" for c in cols]
                        
                        insert_sql = f"""
                            INSERT INTO payments ({', '.join(cols)})
                            VALUES ({', '.join(placeholders)})
                        """
                        values = {c: payment_dict[c] for c in cols}
                        db.session.execute(text(insert_sql), values)
                    
                    print(f"  ✓ Migrated {len(payments_data)} payments")
            except Exception as e:
                print(f"  ⚠ Payments migration skipped: {e}")
            
            # Migrate Manpower if exists
            try:
                print("\n4. Migrating manpower...")
                manpower_data = sqlite_session.execute(text("""
                    SELECT * FROM manpower ORDER BY id
                """)).fetchall()
                
                if manpower_data:
                    manpower_columns = sqlite_session.execute(text("PRAGMA table_info(manpower)")).fetchall()
                    manpower_column_names = [col[1] for col in manpower_columns]
                    
                    for manpower_row in manpower_data:
                        manpower_dict = dict(zip(manpower_column_names, manpower_row))
                        cols = [c for c in manpower_column_names if c != 'id']
                        placeholders = [f":{c}" for c in cols]
                        
                        insert_sql = f"""
                            INSERT INTO manpower ({', '.join(cols)})
                            VALUES ({', '.join(placeholders)})
                        """
                        values = {c: manpower_dict[c] for c in cols}
                        db.session.execute(text(insert_sql), values)
                    
                    print(f"  ✓ Migrated {len(manpower_data)} manpower records")
            except Exception as e:
                print(f"  ⚠ Manpower migration skipped: {e}")
            
            # Migrate Trucks if exists
            try:
                print("\n5. Migrating trucks...")
                trucks_data = sqlite_session.execute(text("""
                    SELECT * FROM trucks ORDER BY id
                """)).fetchall()
                
                if trucks_data:
                    trucks_columns = sqlite_session.execute(text("PRAGMA table_info(trucks)")).fetchall()
                    truck_column_names = [col[1] for col in trucks_columns]
                    
                    for truck_row in trucks_data:
                        truck_dict = dict(zip(truck_column_names, truck_row))
                        cols = [c for c in truck_column_names if c != 'id']
                        placeholders = [f":{c}" for c in cols]
                        
                        insert_sql = f"""
                            INSERT INTO trucks ({', '.join(cols)})
                            VALUES ({', '.join(placeholders)})
                        """
                        values = {c: truck_dict[c] for c in cols}
                        db.session.execute(text(insert_sql), values)
                    
                    print(f"  ✓ Migrated {len(trucks_data)} trucks")
            except Exception as e:
                print(f"  ⚠ Trucks migration skipped: {e}")
            
            # Migrate Locations if exists
            try:
                print("\n6. Migrating locations...")
                locations_data = sqlite_session.execute(text("""
                    SELECT * FROM locations ORDER BY id
                """)).fetchall()
                
                if locations_data:
                    locations_columns = sqlite_session.execute(text("PRAGMA table_info(locations)")).fetchall()
                    location_column_names = [col[1] for col in locations_columns]
                    
                    for location_row in locations_data:
                        location_dict = dict(zip(location_column_names, location_row))
                        cols = [c for c in location_column_names if c != 'id']
                        placeholders = [f":{c}" for c in cols]
                        
                        insert_sql = f"""
                            INSERT INTO locations ({', '.join(cols)})
                            VALUES ({', '.join(placeholders)})
                        """
                        values = {c: location_dict[c] for c in cols}
                        db.session.execute(text(insert_sql), values)
                    
                    print(f"  ✓ Migrated {len(locations_data)} locations")
            except Exception as e:
                print(f"  ⚠ Locations migration skipped: {e}")
            
            # Commit all changes
            db.session.commit()
            
            # Verify migration
            print("\n" + "="*60)
            print("Migration completed successfully!")
            print("="*60)
            
            final_jobs = db.session.execute(text("SELECT COUNT(*) FROM jobs")).scalar()
            final_users = db.session.execute(text("SELECT COUNT(*) FROM users")).scalar()
            
            print(f"\nPostgreSQL now has:")
            print(f"  - {final_jobs} jobs")
            print(f"  - {final_users} users")
            
        except Exception as e:
            db.session.rollback()
            print(f"\n❌ Migration failed: {e}")
            import traceback
            traceback.print_exc()
        finally:
            sqlite_session.close()

if __name__ == '__main__':
    migrate_data()
