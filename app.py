import os
import hashlib
import json
import time
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from blockchain_logic import LandBlockchain, EnhancedBlock
from biometric_processor import BiometricProcessor

app = Flask(__name__)
bio_processor = BiometricProcessor()
app.secret_key = 'super_secret_land_key'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['ALLOWED_EXTENSIONS'] = {'pdf', 'png', 'jpg', 'jpeg'}
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///lchain_v2.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- DATABASE MODELS ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(80), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    aadhaar = db.Column(db.String(20), unique=True)
    pan = db.Column(db.String(20), unique=True)
    phone = db.Column(db.String(20), unique=True)
    id_number = db.Column(db.String(100)) # Formatted for display
    bio_enrolled = db.Column(db.Boolean, default=False)
    face_enrolled = db.Column(db.Boolean, default=False)
    bio_template = db.Column(db.Text, nullable=True)
    face_template = db.Column(db.Text, nullable=True)

class PropertyRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.String(50), nullable=False)
    survey_number = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    area = db.Column(db.String(50), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    owner_email = db.Column(db.String(120), nullable=False)
    owner_name = db.Column(db.String(100))
    owner_id = db.Column(db.String(100))
    rtc_status = db.Column(db.String(50), default='Unverified')
    ec_status = db.Column(db.String(50), default='Unverified')
    legal_status = db.Column(db.String(50), default='Clear')
    risk_score = db.Column(db.Integer, default=0)
    is_legacy = db.Column(db.Boolean, default=False)
    doc_hash = db.Column(db.String(256))
    deed_hash = db.Column(db.String(256))
    timestamp = db.Column(db.Float, default=time.time)
    status = db.Column(db.String(50), default='Pending Verification')
    admin_notes = db.Column(db.Text)
    hold_reason = db.Column(db.Text)
    rejection_reason = db.Column(db.Text)
    requested_docs = db.Column(db.String(300))
    deadline = db.Column(db.String(50))
    is_frozen = db.Column(db.Boolean, default=False)
    encumbrance_status = db.Column(db.String(50), default='Clear') # Clear, Loan, Disputed
    document_filename = db.Column(db.String(255))

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.String(120))
    property_id = db.Column(db.String(50))
    action = db.Column(db.String(100))
    comment = db.Column(db.Text)
    timestamp = db.Column(db.Float, default=time.time)

class PurchaseRequestRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.String(50), nullable=False)
    buyer_email = db.Column(db.String(120), nullable=False)
    buyer_name = db.Column(db.String(100))
    seller_email = db.Column(db.String(120))
    status = db.Column(db.String(50), default='Requested')
    mutation_type = db.Column(db.String(50), default='Transfer of Ownership')
    timestamp = db.Column(db.Float, default=time.time)

class MissingRecordReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_email = db.Column(db.String(120), nullable=False)
    property_desc = db.Column(db.Text, nullable=False)
    approx_location = db.Column(db.String(200))
    status = db.Column(db.String(50), default='Under Investigation')
    timestamp = db.Column(db.Float, default=time.time)

class RiskAlert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    property_id = db.Column(db.String(50))
    alert_type = db.Column(db.String(100))
    severity = db.Column(db.String(20))
    is_resolved = db.Column(db.Boolean, default=False)
    timestamp = db.Column(db.Float, default=time.time)

# Initialize Blockchain
blockchain = LandBlockchain()
pending_registrations = {}

import random
def generate_otp():
    return str(random.randint(100000, 999999))

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def calculate_document_hash(file_path):
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def detect_risk(property_id, survey_number, owner_id):
    score = 5  # Base forensic entropy
    reasons = []
    
    # 1. Historical Duplication (High Friction Check)
    for block in blockchain.chain:
        for tx in block.transactions:
            if tx.get('survey_number') == survey_number and tx.get('property_id') != property_id:
                score += 47
                reasons.append(f"Geospatial overlap detected with historical Block #{block.index}")

    # 2. Ownership Velocity (Transfer frequency over 60 days)
    mutation_count = 0
    now = time.time()
    for block in reversed(blockchain.chain):
        if now - block.timestamp < (60 * 24 * 3600):
            for tx in block.transactions:
                if tx.get('property_id') == property_id:
                    mutation_count += 1
    if mutation_count > 1:
        vel_penalty = 13 * mutation_count
        score += vel_penalty
        reasons.append(f"Abnormal Transfer Velocity: {mutation_count} mutations in 60-day window.")

    # 3. Identity Integrity Check
    user = User.query.filter_by(email=owner_id).first()
    if user:
        if not user.bio_enrolled:
            score += 15
            reasons.append("Subject ID missing Biometric Cryptographic Signature.")
        if not user.face_enrolled:
            score += 8
            reasons.append("Subject ID missing Face-ID Verified Hash.")

    # 4. Property Complexity (Index Analysis)
    if not survey_number or len(survey_number) < 5:
        score += 10
        reasons.append("Non-standard survey index format (Potential forgery window).")

    score = min(score, 100)
    severity = "Low"
    if score >= 70: severity = "High"
    elif score >= 40: severity = "Medium"
    elif score >= 15: severity = "Low-Mod"
    
    return score, reasons, severity

def send_sms(phone, message):
    timestamp = datetime.now().strftime("[%H:%M:%S]")
    with open('CODE_LOG.txt', 'a') as f:
        f.write(f"{timestamp} TO: {phone} | CODE: {message}\n")

# --- AUTH ROUTES ---
@app.route('/')
def index():
    recent_transactions = []
    for block in reversed(blockchain.chain[-5:]):
        for tx in block.transactions:
            tx_data = tx.copy()
            tx_data['block_index'] = block.index
            tx_data['hash'] = block.hash
            recent_transactions.append(tx_data)
    return render_template('index.html', recent=recent_transactions[:5])

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and user.password == password:
            session['user'] = user.email
            session['name'] = user.name
            session['role'] = user.role
            
            # Generate session OTP for 2FA
            otp = ''.join([str(random.randint(0, 9)) for _ in range(6)])
            session['otp'] = otp
            send_sms(user.phone, otp)
            flash(f"SECURITY ALERT: 2FA Code {otp} transmitted to registered device.", "info")
            
            return redirect(url_for('login_2fa'))
        flash('Invalid identity credentials.', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        name = request.form['name']
        role = request.form['role']
        phone = request.form['phone']
        aadhaar = request.form['aadhaar']
        pan = request.form['pan']
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('register'))
            
        id_display = f"AADH-{aadhaar[:4]}... | PAN-{pan[:5]}..."
        new_user = User(
            email=email, password=password, name=name, role=role,
            phone=phone, aadhaar=aadhaar, pan=pan, id_number=id_display
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Account created! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

# Combined 2FA Portal (OTP + Biometric)
@app.route('/login_2fa', methods=['GET', 'POST'])
def login_2fa():
    if 'user' not in session: return redirect(url_for('login'))
    user = User.query.filter_by(email=session['user']).first()
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'otp':
            if request.form.get('otp_code') == session.get('otp'):
                session['biometric_auth'] = True
                session.pop('otp', None)
                flash('MFA Identity Confirmed.', 'success')
                return redirect(url_for('dashboard'))
            flash('Invalid cryptographic code.', 'danger')
    is_first_login = not (user.bio_enrolled or user.face_enrolled)
    return render_template('login_2fa.html', user=user, is_first_login=is_first_login)

@app.route('/biometric_auth_status', methods=['POST'])
def biometric_auth_status():
    if 'user' not in session: return jsonify({"status": "fail", "message": "No active session"})
    
    user = User.query.filter_by(email=session['user']).first()
    data = request.json
    img_data = data.get('image')
    bio_type = data.get('type') # 'face' or 'fingerprint'
    
    if not img_data or not user:
        return jsonify({"status": "fail", "message": "Invalid input or user not found"})
        
    img = bio_processor.decode_image(img_data)
    
    if bio_type == 'face':
        stored = json.loads(user.face_template) if user.face_template else None
        if bio_processor.match_face(stored, img):
            session['biometric_auth'] = True
            return jsonify({"status": "success", "message": "Face Identity Authenticated"})
    else:
        # Fingerprint match
        stored = json.loads(user.bio_template) if user.bio_template else None
        if bio_processor.match_fingerprint(stored, img):
            session['biometric_auth'] = True
            return jsonify({"status": "success", "message": "Biometric Identity Authenticated"})
            
    return jsonify({"status": "fail", "message": "Biometric match failed"})

@app.route('/enroll_biometric', methods=['POST'])
def enroll_biometric():
    if 'user' not in session: return jsonify({"status": "fail", "message": "No session"})
    
    user = User.query.filter_by(email=session['user']).first()
    data = request.json
    img_data = data.get('image')
    bio_type = data.get('type')
    
    img = bio_processor.decode_image(img_data)
    
    if bio_type == 'face':
        sig = bio_processor.get_face_encoding(img)
        if sig:
            user.face_template = json.dumps(sig)
            user.face_enrolled = True
            db.session.commit()
            return jsonify({"status": "success", "message": "Face Signature Enrolled"})
    else:
        # Fingerprint
        sig = bio_processor.get_fingerprint_template(img)
        if sig:
            user.bio_template = json.dumps(sig)
            user.bio_enrolled = True
            db.session.commit()
            return jsonify({"status": "success", "message": "Biometric Template Enrolled"})
            
    return jsonify({"status": "fail", "message": "Could not extract biometric signature"})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# --- CORE PLATFORM ROUTES ---
@app.route('/dashboard')
def dashboard():
    if 'user' not in session: return redirect(url_for('login'))
    user = User.query.filter_by(email=session['user']).first()
    # Advanced Jurisdictional Filtering & System View Toggle
    is_admin = session['role'] == 'admin'
    district = "Bangalore" if "blr" in session['user'] else "Chikkamagaluru" if "ckm" in session['user'] else "Unknown"
    is_global_view = request.args.get('view') == 'global' if is_admin else False
    
    view_district = None if is_global_view else district
    
    if is_admin:
        # Queue is always district-specific for operational efficiency, 
        # but Inventory (properties) will follow the global toggle.
        pending = PropertyRequest.query.filter(
            PropertyRequest.location.contains(district),
            PropertyRequest.status.in_(['Pending Verification', 'Under Investigation', 'Action Required', 'Re-Submitted', 'Rejected'])
        ).all()
    else:
        pending = PropertyRequest.query.filter_by(owner_email=session['user']).all()
    
    # District vs Global Assets (Committed to Blockchain)
    properties = []
    for block in blockchain.chain:
        for tx in block.transactions:
            if is_admin:
                if is_global_view or (district in tx.get('location', '')):
                    properties.append(tx)
            else:
                if tx.get('owner_email') == session['user']:
                    properties.append(tx)
    
    # Marketplace Discovery (For Buyers)
    all_properties = []
    if session['role'] == 'buyer':
        for block in blockchain.chain:
            for tx in block.transactions:
                all_properties.append(tx)
                
    missing_reports = MissingRecordReport.query.all() if is_admin else []
    risk_alerts = RiskAlert.query.all() if is_admin else []
    purchase_requests = PurchaseRequestRecord.query.all()
    
    # --- ADMIN STATS (Context Aware) ---
    admin_stats = {}
    if is_admin:
        if is_global_view:
            # System-Wide Stats
            total_db = PropertyRequest.query.count()
            total_chain = sum(len(b.transactions) for b in blockchain.chain)
            frozen_db = PropertyRequest.query.filter_by(is_frozen=True).count()
            frozen_chain = sum(1 for b in blockchain.chain for t in b.transactions if t.get('status') == 'Frozen')
            risk_db = PropertyRequest.query.filter(PropertyRequest.risk_score > 40).count()
            risk_chain = sum(1 for b in blockchain.chain for t in b.transactions if t.get('risk_score', 0) > 40)
            
            admin_stats = {
                "total_assets": total_chain + total_db,
                "pending_count": PropertyRequest.query.filter_by(status='Pending Verification').count(),
                "active_alerts": risk_db + risk_chain,
                "frozen_count": frozen_db + frozen_chain
            }
        else:
            # District-Specific Stats
            pending_in_dist = PropertyRequest.query.filter(PropertyRequest.location.contains(district)).count()
            chain_in_dist = len(properties)
            frozen_db = PropertyRequest.query.filter(PropertyRequest.location.contains(district), PropertyRequest.is_frozen == True).count()
            frozen_chain = sum(1 for p in properties if p.get('status') == 'Frozen')
            risk_db = PropertyRequest.query.filter(PropertyRequest.location.contains(district), PropertyRequest.risk_score > 40).count()
            risk_chain = sum(1 for p in properties if p.get('risk_score', 0) > 40)

            admin_stats = {
                "total_assets": pending_in_dist + chain_in_dist,
                "pending_count": PropertyRequest.query.filter(PropertyRequest.location.contains(district), PropertyRequest.status == 'Pending Verification').count(),
                "active_alerts": risk_db + risk_chain,
                "frozen_count": frozen_db + frozen_chain
            }

    recent_audits = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(10).all()

    return render_template('dashboard.html', 
        user=user, properties=properties, pending=pending, chain=blockchain.chain,
        all_properties=all_properties, missing_reports=missing_reports,
        risk_alerts=risk_alerts, purchase_requests=purchase_requests,
        stats=admin_stats, district=district, is_global=is_global_view,
        recent_audits=recent_audits)

@app.route('/register_property', methods=['GET', 'POST'])
def register_property():
    if 'user' not in session or session['role'] not in ['admin', 'seller']: return redirect(url_for('login'))
    if request.method == 'POST':
        p_id = request.form['property_id']
        survey = request.form['survey_number']
        loc = request.form['location']
        area = request.form['area']
        p_type = request.form['p_type']
        is_legacy = 'is_legacy' in request.form
        
        # Document Hashing
        doc_hash = ""
        doc_filename = ""
        if 'document' in request.files:
            file = request.files['document']
            if file and allowed_file(file.filename):
                ext = file.filename.rsplit('.', 1)[1].lower()
                doc_filename = f"doc_{p_id}_{int(time.time())}.{ext}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], doc_filename)
                file.save(filepath)
                doc_hash = calculate_document_hash(filepath)

        # Risk detection
        risk_score, reasons, severity = detect_risk(p_id, survey, session['user'])
        
        new_req = PropertyRequest(
            property_id=p_id, survey_number=survey, location=loc, area=area,
            type=p_type, owner_email=session['user'], owner_name=session['name'],
            is_legacy=is_legacy, risk_score=risk_score, doc_hash=doc_hash,
            document_filename=doc_filename,
            admin_notes=", ".join(reasons)
        )
        db.session.add(new_req)
        db.session.commit()
        
        if risk_score > 50:
            db.session.add(RiskAlert(property_id=p_id, alert_type="High Risk Registration", severity=severity))
            db.session.commit()
            
        flash(f'Registration request submitted. Doc Hash: {doc_hash[:16]}...', 'success')
        return redirect(url_for('dashboard'))
    return render_template('register_property.html')

@app.route('/approve_property/<property_id>', methods=['POST'])
def approve_property(property_id):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    req = PropertyRequest.query.filter_by(property_id=property_id).first()
    if req:
        # Finalization & Log
        req.status = "Approved"
        db.session.add(AuditLog(admin_id=session['user'], property_id=property_id, action="APPROVE", comment="Asset verified & mined to blockchain."))
        
        # Recalculate live risk for final commit
        live_risk, reasons, severity = detect_risk(req.property_id, req.survey_number, req.owner_email)
        
        tx = {
            "property_id": req.property_id,
            "survey_number": req.survey_number,
            "location": req.location,
            "area": req.area,
            "type": req.type,
            "owner_email": req.owner_email,
            "owner_name": req.owner_name,
            "doc_hash": req.doc_hash,
            "is_legacy": req.is_legacy,
            "rtc_status": "Verified",
            "timestamp": time.time(),
            "status": "Verified",
            "risk_score": live_risk,
            "mutation_type": "Original Registration"
        }
        blockchain.add_transaction(tx)
        blockchain.mine_pending_transactions()
        db.session.delete(req)
        db.session.commit()
        flash(f'Identity {property_id} approved. Block committed!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/reject_property/<property_id>', methods=['POST'])
def reject_property(property_id):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    reason = request.form.get('reason', 'Non-compliant document hash.')
    req = PropertyRequest.query.filter_by(property_id=property_id).first()
    if req:
        db.session.add(AuditLog(admin_id=session['user'], property_id=property_id, action="REJECT", comment=reason))
        db.session.delete(req)
        db.session.commit()
        flash(f'Registration request for {property_id} rejected: {reason}', 'warning')
    return redirect(url_for('dashboard'))

@app.route('/hold_property/<property_id>', methods=['POST'])
def hold_property(property_id):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    reason = request.form.get('reason', 'Administrative Review Needed')
    req = PropertyRequest.query.filter_by(property_id=property_id).first()
    if req:
        req.status = 'Under Investigation'
        req.hold_reason = reason
        db.session.add(AuditLog(admin_id=session['user'], property_id=property_id, action="HOLD", comment=reason))
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/freeze_property/<property_id>', methods=['POST'])
def freeze_property(property_id):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    req = PropertyRequest.query.filter_by(property_id=property_id).first()
    if req:
        req.is_frozen = not req.is_frozen
        action = "FREEZE" if req.is_frozen else "UNFREEZE"
        if req.is_frozen:
            req.status = "UNDER INVESTIGATION (FROZEN)"
        else:
            req.status = "Pending Verification"
        db.session.add(AuditLog(admin_id=session['user'], property_id=property_id, action=action, comment=f"Asset state toggled to {action}."))
        db.session.commit()
        flash(f'Asset {property_id} is now {action.lower()}ed.', 'warning')
    else:
        # Blockchain asset freeze (Audit Log only for now as chain is immutable)
        db.session.add(AuditLog(admin_id=session['user'], property_id=property_id, action="FREEZE_BLOCK", comment="Blockchain asset flagged as Frozen in Audit Log."))
        db.session.commit()
        flash(f'Blockchain Asset {property_id} flagged as Frozen in security logs.', 'danger')
    return redirect(url_for('dashboard'))

@app.route('/request_more_info/<property_id>', methods=['POST'])
def request_more_info(property_id):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    docs = request.form.getlist('docs')
    comment = request.form.get('comment', 'Missing parent deed or RTC link.')
    deadline = request.form.get('deadline', '7 Days')
    
    req = PropertyRequest.query.filter_by(property_id=property_id).first()
    if req:
        req.status = 'Action Required'
        req.requested_docs = ", ".join(docs)
        req.deadline = deadline
        req.admin_notes = comment
        db.session.add(AuditLog(admin_id=session['user'], property_id=property_id, action="REQUEST_DOCS", comment=f"Requested: {req.requested_docs}. Instruction: {comment}"))
        db.session.commit()
        flash(f'Official request sent for {property_id}. Awaiting user-side update.', 'info')
    return redirect(url_for('dashboard'))

@app.route('/get_property_detail/<property_id>')
def get_property_detail(property_id):
    if 'user' not in session: return jsonify({})
    req = PropertyRequest.query.filter_by(property_id=property_id).first()
    
    # Try finding in blockchain if not in pending
    blockchain_tx = None
    for block in blockchain.chain:
        for tx in block.transactions:
            if tx.get('property_id') == property_id:
                blockchain_tx = tx
                break
    
    user_email = req.owner_email if req else (blockchain_tx.get('owner_email') if blockchain_tx else None)
    user_info = User.query.filter_by(email=user_email).first() if user_email else None
    
    audit = AuditLog.query.filter_by(property_id=property_id).order_by(AuditLog.timestamp.desc()).all()
    audit_data = [{"action": a.action, "comment": a.comment, "time": time.ctime(a.timestamp)} for a in audit]
    
    res = {
        "property_id": property_id,
        "exists": True if req or blockchain_tx else False,
        "owner_name": req.owner_name if req else (blockchain_tx.get('owner_name') if blockchain_tx else "N/A"),
        "owner_email": user_email,
        "status": req.status if req else (blockchain_tx.get('status') if blockchain_tx else "N/A"),
        "audit": audit_data,
        "kyc": {
            "aadhaar": f"XXXX-XXXX-{user_info.aadhaar[-4:]}" if user_info else "NO DATA",
            "pan": f"{user_info.pan[:5]}XXXX" if user_info else "NO DATA",
            "bio": "VERIFIED" if user_info and user_info.bio_enrolled else "PENDING",
            "face": "VERIFIED" if user_info and user_info.face_enrolled else "PENDING"
        },
        "legal": {
            "status": req.encumbrance_status if req else "Verified Clear",
            "is_frozen": req.is_frozen if req else (blockchain_tx.get('status') == 'Frozen')
        }
    }
    
    # Finalizing risk on-the-fly to ensure sync with latest ledger
    s_num = req.survey_number if req else (blockchain_tx.get('survey_number') if blockchain_tx else "")
    live_risk, reasons, severity = detect_risk(property_id, s_num, user_email)
    
    if req:
        res.update({
            "survey_number": req.survey_number,
            "location": req.location,
            "area": req.area,
            "type": req.type,
            "doc_hash": req.doc_hash,
            "document_filename": req.document_filename,
            "risk": live_risk
        })
    elif blockchain_tx:
        res.update({
            "survey_number": blockchain_tx.get('survey_number', 'N/A'),
            "location": blockchain_tx.get('location', 'N/A'),
            "area": blockchain_tx.get('area', 'N/A'),
            "type": blockchain_tx.get('type', 'N/A'),
            "doc_hash": blockchain_tx.get('doc_hash', 'BLOCKCHAIN_HASHED'),
            "document_filename": None,
            "risk": live_risk
        })
        
    return jsonify(res)


@app.route('/export_blockchain')
def export_blockchain():
    if session.get('role') != 'admin': return redirect(url_for('login'))
    import json
    data = [block.__dict__ for block in blockchain.chain]
    # Clean up non-serializable for simple export
    for d in data: 
        if 'transactions' in d: d['transactions'] = [t for t in d['transactions']]
    return jsonify(data)

@app.route('/buy_property/<property_id>', methods=['POST'])
def buy_property(property_id):
    if session.get('role') != 'buyer': return redirect(url_for('login'))
    seller_email = None
    for block in blockchain.chain:
        for tx in block.transactions:
            if tx.get('property_id') == property_id:
                seller_email = tx['owner_email']
    if seller_email:
        # Mutation tracking initiated
        new_req = PurchaseRequestRecord(
            property_id=property_id, buyer_email=session['user'], 
            buyer_name=session['name'], seller_email=seller_email,
            mutation_type="Purchase Offer"
        )
        db.session.add(new_req)
        db.session.commit()
        flash('Purchase request (Mutation Link) sent to seller.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/reverify_request/<int:request_id>', methods=['POST'])
def reverify_request(request_id):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    report = MissingRecordReport.query.get(request_id)
    if report:
        report.status = "Re-verification Requested"
        db.session.commit()
        flash('Government Re-verification process initiated.', 'info')
    return redirect(url_for('dashboard'))

@app.route('/dismiss_alert/<int:alert_id>', methods=['POST'])
def dismiss_alert(alert_id):
    if session.get('role') != 'admin': return redirect(url_for('login'))
    alert = RiskAlert.query.get(alert_id)
    if alert:
        alert.is_resolved = True
        db.session.commit()
        flash('Fraud Risk Alert dismissed from Audit Dashboard.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/process_purchase/<property_id>', methods=['POST'])
def process_purchase(property_id):
    if 'user' not in session: return redirect(url_for('login'))
    action = request.form.get('action')
    buyer_email = request.form.get('buyer_email')
    req = PurchaseRequestRecord.query.filter_by(property_id=property_id, buyer_email=buyer_email).first()
    if req:
        if action == 'approve':
            buyer = User.query.filter_by(email=buyer_email).first()
            tx = {
                "property_id": property_id,
                "owner_email": buyer_email,
                "owner_name": buyer.name if buyer else "Unknown Buyer",
                "timestamp": time.time(),
                "status": "Transferred"
            }
            blockchain.add_transaction(tx)
            blockchain.mine_pending_transactions()
            flash('Title successfully transferred via Smart Contract.', 'success')
        db.session.delete(req)
        db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/report_missing', methods=['POST'])
def report_missing():
    if 'user' not in session: return redirect(url_for('login'))
    desc = request.form['description']
    loc = request.form['location']
    new_report = MissingRecordReport(user_email=session['user'], property_desc=desc, approx_location=loc)
    db.session.add(new_report)
    db.session.commit()
    flash('Missing record report submitted for Admin review.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user' not in session: return redirect(url_for('login'))
    user = User.query.filter_by(email=session['user']).first()
    return render_template('settings.html', user=user)

@app.route('/verify_property', methods=['GET', 'POST'])
def verify_property():
    result = None
    history = []
    if request.method == 'POST':
        p_id = request.form.get('property_id')
        search_type = request.form.get('search_type', 'id')
        min_risk = int(request.form.get('min_risk', 0))
        
        for block in blockchain.chain:
            for tx in block.transactions:
                match = False
                if search_type == 'id' and tx.get('property_id') == p_id: match = True
                if search_type == 'survey' and tx.get('survey_number') == p_id: match = True
                if search_type == 'location' and p_id.lower() in tx.get('location', '').lower(): match = True
                
                if match:
                    if tx.get('risk_score', 0) >= min_risk:
                        history.append({
                            'property_id': tx['property_id'],
                            'owner': tx['owner_name'],
                            'email': tx['owner_email'],
                            'date': datetime.fromtimestamp(tx['timestamp']).strftime('%Y-%m-%d %H:%M'),
                            'hash': block.hash[:16] + "...",
                            'risk': tx.get('risk_score', 0),
                            'mutation': tx.get('mutation_type', 'Transfer'),
                            'survey': tx.get('survey_number', 'N/A'),
                            'rtc': tx.get('rtc_status', 'Verified'),
                            'ec': tx.get('ec_status', 'Clear'),
                            'status': tx.get('status', 'Committed')
                        })
        if history: result = history[-1]
    return render_template('verify.html', result=result, history=history)

@app.route('/certificate/<property_id>')
def view_certificate(property_id):
    property_data = None
    for block in reversed(blockchain.chain):
        for tx in block.transactions:
            if tx.get('property_id') == property_id:
                property_data = tx.copy()
                property_data['date'] = datetime.fromtimestamp(tx['timestamp']).strftime('%Y-%m-%d')
                property_data['block_hash'] = block.hash
                break
        if property_data: break
    if not property_data:
        flash('Property not found.', 'danger')
        return redirect(url_for('dashboard'))
    return render_template('certificate.html', data=property_data)

def seed_users():
    """Seed default credentials safely, skipping any that already exist."""
    defaults = [
        dict(email='admin@gov.in',           password='admin123',  role='admin',
             name='Gov Official',    phone='9999900001', aadhaar='100000000001', pan='ADMIN0001P',
             bio_enrolled=True, face_enrolled=True),
        dict(email='seller@realestate.com',  password='seller123', role='seller',
             name='L-Chain Seller',  phone='9999900002', aadhaar='100000000002', pan='SELLR0002F',
             bio_enrolled=True, face_enrolled=False),
        dict(email='buyer@investor.in',      password='buyer123',  role='buyer',
             name='L-Chain Investor', phone='9999900003', aadhaar='100000000003', pan='BUYER0003P',
             bio_enrolled=False, face_enrolled=False),
    ]
    for d in defaults:
        try:
            if not User.query.filter_by(email=d['email']).first():
                db.session.add(User(**d))
                db.session.commit()
        except Exception:
            db.session.rollback()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_users()

    if not os.path.exists(app.config['UPLOAD_FOLDER']): os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True)
