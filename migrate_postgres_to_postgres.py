
"""
Migration script to move data from old PostgreSQL to new PostgreSQL
"""
from vaspsn import create_app, db
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import os

app = create_app()

# Old PostgreSQL database URL
OLD_DATABASE_URL = "postgresql+psycopg2://neondb_owner:npg_aOqybnQ8tA0W@ep-polished-union-addbvo2w-pooler.c-2.us-east-1.aws.neon.tech:5432/neondb?sslmode=require"

def migrate_data():
    """Migrate all data from old PostgreSQL to new PostgreSQL"""
    
    # Create old database engine
    old_engine = create_engine(OLD_DATABASE_URL)
    OldSession = sessionmaker(bind=old_engine)
    old_session = OldSession()
    
    with app.app_context():
        try:
            print("Starting migration from old PostgreSQL to new PostgreSQL...")
            
            # Get counts from old database
            old_jobs = old_session.execute(text("SELECT COUNT(*) FROM jobs")).scalar()
            old_users = old_session.execute(text("SELECT COUNT(*) FROM users")).scalar()
            
            print(f"\nFound in old database:")
            print(f"  - {old_jobs} jobs")
            print(f"  - {old_users} users")
            
            # Migrate Users
            print("\n1. Migrating users...")
            users_data = old_session.execute(text("""
                SELECT email, password_hash, role, name, active, created_at 
                FROM users
            """)).fetchall()
            
            for user_row in users_data:
                existing = db.session.execute(text(
                    "SELECT id FROM users WHERE email = :email"
                ), {"email": user_row[0]}).fetchone()
                
                if not existing:
                    db.session.execute(text("""
                        INSERT INTO users (email, password_hash, role, name, active, created_at)
                        VALUES (:email, :password_hash, :role, :name, :active, :created_at)
                    """), {
                        "email": user_row[0],
                        "password_hash": user_row[1],
                        "role": user_row[2],
                        "name": user_row[3],
                        "active": user_row[4],
                        "created_at": user_row[5]
                    })
            print(f"  ✓ Migrated {len(users_data)} users")
            
            # Migrate Jobs
            print("\n2. Migrating jobs...")
            jobs_data = old_session.execute(text("""
                SELECT * FROM jobs ORDER BY id
            """)).fetchall()
            
            # Get column names from old database
            jobs_columns_result = old_session.execute(text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'jobs'
                ORDER BY ordinal_position
            """)).fetchall()
            column_names = [col[0] for col in jobs_columns_result]
            
            migrated_count = 0
            for job_row in jobs_data:
                job_dict = dict(zip(column_names, job_row))
                
                # Build INSERT statement dynamically (exclude id to let it auto-generate)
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
                    print(f"  ... migrated {migrated_count}/{old_jobs} jobs")
            
            print(f"  ✓ Migrated {migrated_count} jobs")
            
            # Migrate Payments
            try:
                print("\n3. Migrating payments...")
                payments_count = old_session.execute(text("SELECT COUNT(*) FROM payments")).scalar()
                
                if payments_count > 0:
                    payments_data = old_session.execute(text("SELECT * FROM payments ORDER BY id")).fetchall()
                    payments_columns_result = old_session.execute(text("""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = 'payments'
                        ORDER BY ordinal_position
                    """)).fetchall()
                    payment_column_names = [col[0] for col in payments_columns_result]
                    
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
                    
                    print(f"  ✓ Migrated {payments_count} payments")
                else:
                    print(f"  ⚠ No payments to migrate")
            except Exception as e:
                print(f"  ⚠ Payments migration skipped: {e}")
            
            # Migrate Manpower
            try:
                print("\n4. Migrating manpower...")
                manpower_count = old_session.execute(text("SELECT COUNT(*) FROM manpower")).scalar()
                
                if manpower_count > 0:
                    manpower_data = old_session.execute(text("SELECT * FROM manpower ORDER BY id")).fetchall()
                    manpower_columns_result = old_session.execute(text("""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = 'manpower'
                        ORDER BY ordinal_position
                    """)).fetchall()
                    manpower_column_names = [col[0] for col in manpower_columns_result]
                    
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
                    
                    print(f"  ✓ Migrated {manpower_count} manpower records")
                else:
                    print(f"  ⚠ No manpower to migrate")
            except Exception as e:
                print(f"  ⚠ Manpower migration skipped: {e}")
            
            # Migrate Trucks
            try:
                print("\n5. Migrating trucks...")
                trucks_count = old_session.execute(text("SELECT COUNT(*) FROM trucks")).scalar()
                
                if trucks_count > 0:
                    trucks_data = old_session.execute(text("SELECT * FROM trucks ORDER BY id")).fetchall()
                    trucks_columns_result = old_session.execute(text("""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = 'trucks'
                        ORDER BY ordinal_position
                    """)).fetchall()
                    truck_column_names = [col[0] for col in trucks_columns_result]
                    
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
                    
                    print(f"  ✓ Migrated {trucks_count} trucks")
                else:
                    print(f"  ⚠ No trucks to migrate")
            except Exception as e:
                print(f"  ⚠ Trucks migration skipped: {e}")
            
            # Migrate Locations
            try:
                print("\n6. Migrating locations...")
                locations_count = old_session.execute(text("SELECT COUNT(*) FROM locations")).scalar()
                
                if locations_count > 0:
                    locations_data = old_session.execute(text("SELECT * FROM locations ORDER BY id")).fetchall()
                    locations_columns_result = old_session.execute(text("""
                        SELECT column_name 
                        FROM information_schema.columns 
                        WHERE table_name = 'locations'
                        ORDER BY ordinal_position
                    """)).fetchall()
                    location_column_names = [col[0] for col in locations_columns_result]
                    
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
                    
                    print(f"  ✓ Migrated {locations_count} locations")
                else:
                    print(f"  ⚠ No locations to migrate")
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
            
            print(f"\nNew PostgreSQL database now has:")
            print(f"  - {final_jobs} jobs")
            print(f"  - {final_users} users")
            
        except Exception as e:
            db.session.rollback()
            print(f"\n❌ Migration failed: {e}")
            import traceback
            traceback.print_exc()
        finally:
            old_session.close()

if __name__ == '__main__':
    migrate_data()
