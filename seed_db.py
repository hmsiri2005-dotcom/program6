from app import app, db, User, PropertyRequest, AuditLog
import os
import time
import random

def seed():
    print("Purging and Re-Seeding High-Density Dataset...")
    with app.app_context():
        # Clear existing data
        db.drop_all()
        db.create_all()
        
        # 1. Create Admins
        admin_ckm = User(email='admin_ckm@gov.in', password='admin123', role='admin', name='Chikkamagaluru District Registrar')
        admin_blr = User(email='admin_blr@gov.in', password='admin123', role='admin', name='Bangalore City Registrar')
        
        # 2. Create Sample Users
        seller = User(email='seller@lchain.in', password='seller123', role='seller', name='Ramesh Kumar', aadhaar='9876 5432 1010', pan='ABCDE1234F')
        buyer = User(email='buyer@lchain.in', password='buyer123', role='buyer', name='Suresh Prabhu', aadhaar='1010 2020 3030', pan='WXYZS9876G')
        
        db.session.add_all([admin_ckm, admin_blr, seller, buyer])
        db.session.commit()
        
        # Helper for random hash
        def gen_hash():
            return "hash_" + "".join(random.choices("0123456789abcdef", k=32))

        # 3. Seed Chikkamagaluru (10 Records)
        ckm_locs = ["Koppa Estates", "Mudigere Plantation", "Tarikere Rural", "Sringeri Valley", "Chikkamagaluru Town", "Kadur Road", "Birur Junction"]
        for i in range(10):
            status = "Pending Verification"
            rej_reason = None
            risk = random.randint(5, 25)
            
            if i >= 7: # 3 Rejected records
                status = "Rejected"
                rej_reason = random.choice([
                    "Encroachment on Forest Department buffer zone.",
                    "Disputed inheritance claim identified in legacy scrolls.",
                    "Non-compliant survey boundary overlaps with neighboring plantation."
                ])
                risk = random.randint(70, 95)
            elif i == 0:
                status = "Approved" # 1 already approved
                risk = 5

            p = PropertyRequest(
                property_id=f'PID_CKM_{100 + i}',
                survey_number=f'{random.randint(10, 99)}/{random.randint(1, 5)}-{random.choice("ABC")}',
                location=f'{random.choice(ckm_locs)}, Chikkamagaluru',
                area=str(random.randint(1500, 8000)),
                type='Land' if random.random() > 0.3 else 'Building',
                owner_email='seller@lchain.in',
                owner_name='Ramesh Kumar',
                status=status,
                rejection_reason=rej_reason,
                doc_hash=gen_hash(),
                risk_score=risk
            )
            db.session.add(p)

        # 4. Seed Bangalore (10 Records)
        blr_locs = ["Indiranagar 80ft Rd", "HSR Layout Sector 2", "Whitefield IT Hub", "Electronic City Phase 1", "Koramangala 4th Block", "Jayanagar 9th Block"]
        for i in range(10):
            status = "Pending Verification"
            hold_reason = None
            risk = random.randint(10, 35)
            
            if i == 0:
                status = "Approved"
                risk = 8
            elif i == 5:
                status = "Under Investigation"
                hold_reason = "Sub-registrar flagged abnormal mutation frequency (3 hits in 10 days)."
                risk = 65
            elif i == 9:
                status = "Action Required" # Request more docs
                risk = 25

            p = PropertyRequest(
                property_id=f'PID_BLR_{200 + i}',
                survey_number=f'SY-{random.randint(100, 999)}',
                location=f'{random.choice(blr_locs)}, Bangalore City',
                area=str(random.randint(800, 4000)),
                type='Commercial' if i % 4 == 0 else ('Building' if i % 2 == 0 else 'Land'),
                owner_email='seller@lchain.in',
                owner_name='Ramesh Kumar',
                status=status,
                hold_reason=hold_reason,
                doc_hash=gen_hash(),
                risk_score=risk
            )
            db.session.add(p)

        db.session.commit()
    print("Success: 20 Forensic Property Records Mapped to L-Chain (Bangalore & CKM).")

if __name__ == "__main__":
    seed()
