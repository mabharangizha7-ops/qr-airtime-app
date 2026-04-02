from flask import Flask, render_template_string, request, redirect, flash, session, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import re

app = Flask(__name__)
app.secret_key = "secret123"

# Session config
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=1)
app.config['SESSION_COOKIE_SAMESITE'] = "Lax"
app.config['SESSION_COOKIE_SECURE'] = False

# Database
app.config['SQLALCHEMY_DATABASE_URI'] = "sqlite:///database.db"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Login Manager
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.session_protection = "strong"

# ================= MODELS =================
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(20), unique=True)
    id_number = db.Column(db.String(20))
    password = db.Column(db.String(200))
    balance = db.Column(db.Float, default=0.0)

class QRCode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(200), unique=True)
    amount = db.Column(db.Float)
    used = db.Column(db.Boolean, default=False)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    amount = db.Column(db.Float)
    type = db.Column(db.String(50))
    recipient = db.Column(db.String(20))
    status = db.Column(db.String(20))
    date = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ================= STYLE =================
STYLE = """
<style>
body{margin:0;font-family:sans-serif;background:#0a1f44;color:white}
.container{padding:15px;text-align:center}
.card{background:white;color:black;padding:20px;border-radius:20px;margin-top:20px}
input{width:100%;padding:18px;margin:10px 0;border-radius:15px;border:none;font-size:16px}
button{width:100%;padding:20px;margin:12px 0;border-radius:30px;border:none;font-size:18px;font-weight:bold;background:#0044cc;color:white}
.balance{font-size:26px;margin:15px}
.scanner-box{border:6px solid red;border-radius:20px;padding:10px;margin-top:10px}
.bundle{background:#eee;color:black;padding:14px;margin:5px;border-radius:12px}
.dropdown{display:none}
.link{color:blue;font-weight:bold}
</style>
"""

# ================= SPLASH =================
@app.route('/')
def splash():
    return render_template_string("""
    <div style="background:#0044cc;height:100vh;color:white;display:flex;align-items:center;justify-content:center;">
        <h1>SCAN YOUR AIRTIME</h1>
    </div>
    <script>setTimeout(()=>{window.location='/login'},2000)</script>
    """)

# ================= LOGIN =================
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(phone=phone).first()

        if not user or not user.password:
            flash("User not found or password not set")
            return redirect('/login')

        if check_password_hash(user.password, password):
            login_user(user, remember=True)
            session.permanent = True
            return redirect('/dashboard')
        else:
            flash("Wrong password")
            return redirect('/login')

    return render_template_string(STYLE + """ 
    <div class="container">
        <div class="card">
            <h2>Login</h2>
            <form method="POST">
                <input name="phone" placeholder="Phone Number" required>
                <input name="password" type="password" placeholder="Password" required>
                <button>Login</button>
            </form>
            <a class="link" href="/register">Register</a>
            {% for m in get_flashed_messages() %}
                <p>{{m}}</p>
            {% endfor %}
        </div>
    </div>
    """)

# ================= REGISTER =================
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        phone = request.form['phone'].strip()
        id_number = request.form['id'].strip()
        password_raw = request.form['password']

        if not password_raw:
            flash("Password cannot be empty")
            return redirect('/register')

        if User.query.filter_by(phone=phone).first():
            flash("Already registered, please login")
            return redirect('/login')

        password_hashed = generate_password_hash(password_raw)
        user = User(phone=phone, id_number=id_number, password=password_hashed)
        db.session.add(user)
        db.session.commit()

        # Auto login after registration
        login_user(user, remember=True)
        session.permanent = True

        return redirect('/dashboard')

    return render_template_string(STYLE + """
    <div class="container">
        <div class="card">
            <h2>Register</h2>
            <form method="POST">
                <input name="phone" required placeholder="Phone Number">
                <input name="id" required placeholder="ID Number">
                <input name="password" type="password" required placeholder="Password">
                <button>Register</button>
            </form>
        </div>
    </div>
    """)

# ================= DASHBOARD =================
@app.route('/dashboard')
@login_required
def dashboard():
    return render_template_string(STYLE + """
    <div class="container">
        <h2>QR CODE AIRTIME SYSTEM</h2>
        <div class="balance">Balance: ${{current_user.balance}}</div>
        <button onclick="location.href='/scan'">Load Airtime</button>
        <button onclick="location.href='/send'">Buy For Someone</button>
        <button onclick="location.href='/history'">History</button>

        <h3>Bundles</h3>
        <button onclick="toggle('fb')">Facebook</button>
        <div id="fb" class="dropdown">
            <div class="bundle">$1 Daily</div>
            <div class="bundle">$5 Weekly</div>
            <div class="bundle">$10 Monthly</div>
        </div>

        <button onclick="toggle('wa')">WhatsApp</button>
        <div id="wa" class="dropdown">
            <div class="bundle">$1 Daily</div>
            <div class="bundle">$5 Weekly</div>
            <div class="bundle">$10 Monthly</div>
        </div>

        <button onclick="location.href='/logout'">Logout</button>
    </div>

    <script>
    function toggle(id){
        let e=document.getElementById(id);
        e.style.display = e.style.display=='block' ? 'none' : 'block';
    }
    </script>
    """)

# ================= LOAD AIRTIME =================
@app.route('/scan', methods=['GET','POST'])
@login_required
def scan():
    if request.method == 'POST':
        data = request.form.get('qr_data')
        if not data or '|' not in data:
            flash("INVALID QR")
            return redirect('/scan')

        code, amount = data.split('|')
        existing = QRCode.query.filter_by(code=code).first()
        if existing and existing.used:
            flash("USED VOUCHER")
            return redirect('/scan')

        if not existing:
            db.session.add(QRCode(code=code, amount=amount, used=True))
        else:
            existing.used = True

        current_user.balance += float(amount)
        db.session.add(Transaction(
            user_id=current_user.id,
            amount=amount,
            type="LOAD",
            status="SUCCESS"
        ))
        db.session.commit()
        flash("Airtime Loaded")
        return redirect('/dashboard')

    return render_template_string(STYLE + """
    <div class="container">
        <div class="card">
            <h2>Scan Airtime</h2>
            <div class="scanner-box"><div id="reader"></div></div>
            <form method="POST" id="f">
                <input type="hidden" name="qr_data" id="qr">
            </form>
        </div>
    </div>
    <script src="https://unpkg.com/html5-qrcode"></script>
    <script>
    function onScanSuccess(t){
        document.getElementById("qr").value=t;
        document.getElementById("f").submit();
    }
    new Html5QrcodeScanner("reader",{fps:10,qrbox:250}).render(onScanSuccess);
    </script>
    """)

# ================= BUY FOR SOMEONE =================
@app.route('/send', methods=['GET','POST'])
@login_required
def send():
    if request.method == 'POST':
        phone = request.form['phone'].strip()
        data = request.form.get('qr_data')
        if not data or '|' not in data:
            flash("INVALID QR")
            return redirect('/send')

        code, amount = data.split('|')
        if current_user.balance < float(amount):
            flash("Insufficient balance")
            return redirect('/send')

        current_user.balance -= float(amount)
        db.session.add(Transaction(
            user_id=current_user.id,
            amount=amount,
            type="SEND",
            recipient=phone,
            status="SUCCESS"
        ))
        db.session.commit()
        flash("Sent successfully")
        return redirect('/dashboard')

    return render_template_string(STYLE + """
    <div class="container">
        <div class="card">
            <h2>Buy For Someone</h2>
            <form method="POST" id="f">
                <input name="phone" placeholder="Recipient Phone" required>
                <input type="hidden" name="qr_data" id="qr">
            </form>
            <div class="scanner-box"><div id="reader"></div></div>
        </div>
    </div>
    <script src="https://unpkg.com/html5-qrcode"></script>
    <script>
    function onScanSuccess(t){
        document.getElementById("qr").value=t;
        document.getElementById("f").submit();
    }
    new Html5QrcodeScanner("reader",{fps:10,qrbox:250}).render(onScanSuccess);
    </script>
    """)

# ================= HISTORY =================
@app.route('/history')
@login_required
def history():
    txns = Transaction.query.filter_by(user_id=current_user.id).all()
    return render_template_string(STYLE + """
    <div class="container">
        <h2>Transaction History</h2>
        {% for t in txns %}
            <div class="card">
                {{t.type}} - ${{t.amount}} - {{t.status}}
            </div>
        {% endfor %}
    </div>
    """, txns=txns)

# ================= LOGOUT =================
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect('/login')

# ================= INIT =================
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)