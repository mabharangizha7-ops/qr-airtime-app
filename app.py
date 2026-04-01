from flask import Flask, request, redirect, flash, render_template_string, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

db = SQLAlchemy(app)
login_manager = LoginManager(app)

# ================= MODELS =================
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(20), unique=True)
    id_number = db.Column(db.String(20))
    password = db.Column(db.String(200))
    balance = db.Column(db.Float, default=0.0)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    amount = db.Column(db.Float)
    type = db.Column(db.String(50))
    recipient = db.Column(db.String(50))
    status = db.Column(db.String(50))
    date = db.Column(db.DateTime, default=datetime.utcnow)

class QRCode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(200))
    amount = db.Column(db.Float)
    used = db.Column(db.Boolean, default=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()

# ================= STYLE =================
STYLE = """
<style>
body{margin:0;font-family:'Segoe UI';background:linear-gradient(135deg,#0d47a1,#1976d2);color:white;}
.container{max-width:420px;margin:auto;padding:20px;padding-bottom:80px;}
.card{background:rgba(255,255,255,0.12);backdrop-filter:blur(15px);padding:20px;border-radius:20px;margin-bottom:15px;}
h1,h2,h3{text-align:center;}
.balance{font-size:28px;text-align:center;font-weight:bold;}
button{width:100%;padding:16px;border:none;border-radius:14px;margin-top:10px;font-size:16px;font-weight:bold;background:linear-gradient(45deg,#ff5252,#d32f2f);color:white;}
.bundle-btn{background:linear-gradient(45deg,#42a5f5,#1e88e5);}
input{width:100%;padding:14px;border-radius:12px;border:none;margin-bottom:10px;}
.scanner-box{border:3px dashed white;border-radius:15px;padding:10px;margin-top:10px;text-align:center;}
.bottom-nav{position:fixed;bottom:0;left:0;right:0;background:#0d47a1;display:flex;justify-content:space-around;padding:10px;}
.bottom-nav a{color:white;text-decoration:none;font-size:12px;}
.msg{text-align:center;color:yellow;}
</style>
"""

# ================= SPLASH =================
@app.route('/')
def splash():
    return render_template_string(STYLE + """
<div style="height:100vh;display:flex;justify-content:center;align-items:center;">
<h1>SCAN YOUR AIRTIME</h1>
</div>
<script>setTimeout(()=>window.location='/login',2000)</script>
""")

# ================= LOGIN =================
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        user=User.query.filter_by(phone=request.form['phone']).first()
        if user and check_password_hash(user.password,request.form['password']):
            login_user(user)
            return redirect('/dashboard')
        flash("Invalid login")

    return render_template_string(STYLE + """
<div class="container"><div class="card">
<h1>QR CODE AIRTIME SYSTEM</h1>
<input id="phone" placeholder="Phone" onkeyup="checkUser()">
<input id="password" type="password" placeholder="Password">
<button onclick="loginUser()">Login</button>

<div id="registerSection">
<h3>Register</h3>
<input id="idn" placeholder="ID Number">
<input id="rp" type="password" placeholder="Password">
<button onclick="registerUser()">Register</button>
</div>

<p id="msg" class="msg"></p>
{% for m in get_flashed_messages() %}
<p class="msg">{{m}}</p>
{% endfor %}
</div></div>

<script>
function checkUser(){
fetch('/check_user',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'phone='+phone.value})
.then(r=>r.json()).then(d=>{
registerSection.style.display=d.exists?'none':'block';
msg.innerText=d.exists?'Account exists, login':'';
});
}
function loginUser(){
let f=document.createElement('form');
f.method='POST';
f.innerHTML=`<input name=phone value=${phone.value}><input name=password value=${password.value}>`;
document.body.appendChild(f);f.submit();
}
function registerUser(){
let f=document.createElement('form');
f.method='POST';f.action='/register';
f.innerHTML=`<input name=phone value=${phone.value}><input name=id_number value=${idn.value}><input name=password value=${rp.value}>`;
document.body.appendChild(f);f.submit();
}
</script>
""")

@app.route('/check_user', methods=['POST'])
def check_user():
    return jsonify({"exists": bool(User.query.filter_by(phone=request.form['phone']).first())})

@app.route('/register', methods=['POST'])
def register():
    if User.query.filter_by(phone=request.form['phone']).first():
        flash("User exists")
        return redirect('/login')
    db.session.add(User(phone=request.form['phone'],id_number=request.form['id_number'],password=generate_password_hash(request.form['password'])))
    db.session.commit()
    return redirect('/login')

# ================= DASHBOARD =================
@app.route('/dashboard')
@login_required
def dashboard():
    return render_template_string(STYLE + """
<div class="container">
<h1>QR CODE AIRTIME SYSTEM</h1>

<div class="card">
<div class="balance">${{balance}}</div>
</div>

<div class="card">
<button onclick="location.href='/scan'">📷 Load Airtime</button>
<button onclick="location.href='/send_qr'">📤 Buy for Someone</button>
<button onclick="location.href='/history'">📜 History</button>
</div>

<div class="card">
<h3 onclick="toggle('b')">📦 Bundles ▼</h3>
<div id="b" style="display:none;">
<form method="POST" action="/buy_bundle">
<button name="bundle" value="Facebook Daily" class="bundle-btn">Facebook Daily - $1</button>
<button name="bundle" value="WhatsApp Weekly" class="bundle-btn">WhatsApp Weekly - $3</button>
<button name="bundle" value="Instagram Monthly" class="bundle-btn">Instagram Monthly - $5</button>
<button name="bundle" value="TikTok Daily" class="bundle-btn">TikTok Daily - $1</button>
</form>
</div>
</div>

<button onclick="location.href='/logout'">Logout</button>
</div>

<script>
function toggle(id){
let el=document.getElementById(id);
el.style.display=el.style.display==='block'?'none':'block';
}
</script>
""", balance=current_user.balance)

# ================= SCAN =================
@app.route('/scan', methods=['GET','POST'])
@login_required
def scan():
    if request.method=='POST':
        data=request.form['qr_data']
        if '|' not in data:
            flash("INVALID QR")
            return redirect('/scan')

        code,amount=data.split('|')
        amount=float(amount)

        existing=QRCode.query.filter_by(code=code).first()
        if existing and existing.used:
            flash("USED VOUCHER")
            return redirect('/scan')

        if not existing:
            db.session.add(QRCode(code=code,amount=amount,used=True))
        else:
            existing.used=True

        current_user.balance+=amount
        db.session.commit()

        flash("AIRTIME LOADED")
        return redirect('/dashboard')

    return render_template_string(STYLE + """
<div class="container"><div class="card">
<h2>Scan Airtime</h2>
<div class="scanner-box"><div id="reader"></div></div>
<form method="POST" id="f"><input type="hidden" name="qr_data" id="qr"></form>
</div></div>

<script src="https://unpkg.com/html5-qrcode"></script>
<script>
function onScanSuccess(t){qr.value=t;f.submit();}
new Html5QrcodeScanner("reader",{fps:10,qrbox:250}).render(onScanSuccess);
</script>
""")

# ================= SEND =================
@app.route('/send_qr', methods=['GET','POST'])
@login_required
def send_qr():
    if request.method=='POST':
        recipient=request.form['phone']
        data=request.form['qr_data']

        if '|' not in data:
            flash("INVALID QR")
            return redirect('/send_qr')

        code,amount=data.split('|')
        amount=float(amount)

        user=User.query.filter_by(phone=recipient).first()
        if not user:
            flash("User not found")
            return redirect('/send_qr')

        if current_user.balance<amount:
            flash("Insufficient balance")
            return redirect('/send_qr')

        user.balance+=amount
        current_user.balance-=amount

        db.session.add(Transaction(user_id=current_user.id,amount=amount,type="transfer",recipient=recipient,status="SUCCESS"))
        db.session.commit()

        flash("Sent successfully")
        return redirect('/dashboard')

    return render_template_string(STYLE + """
<div class="container"><div class="card">
<h2>Send Airtime</h2>
<input name="phone" form="f" placeholder="Recipient Phone">
<div class="scanner-box"><div id="reader"></div></div>
<form method="POST" id="f"><input type="hidden" name="qr_data" id="qr"></form>
</div></div>

<script src="https://unpkg.com/html5-qrcode"></script>
<script>
function onScanSuccess(t){qr.value=t;f.submit();}
new Html5QrcodeScanner("reader",{fps:10,qrbox:250}).render(onScanSuccess);
</script>
""")

# ================= HISTORY =================
@app.route('/history')
@login_required
def history():
    txns=Transaction.query.filter_by(user_id=current_user.id).all()
    html="".join([f"<p>${t.amount} - {t.type} - {t.recipient} - {t.status}</p>" for t in txns])
    return render_template_string(STYLE + f"""
<div class="container"><div class="card">
<h2>History</h2>{html}
</div>
<button onclick="location.href='/dashboard'">Back</button>
</div>
""")

# ================= BUNDLES =================
@app.route('/buy_bundle', methods=['POST'])
@login_required
def buy_bundle():
    bundle=request.form['bundle']
    price=1 if "Daily" in bundle else 3 if "Weekly" in bundle else 5

    if current_user.balance<price:
        flash("Insufficient balance")
        return redirect('/dashboard')

    current_user.balance-=price
    db.session.add(Transaction(user_id=current_user.id,amount=price,type="bundle",recipient=bundle,status="SUCCESS"))
    db.session.commit()

    flash(bundle+" activated")
    return redirect('/dashboard')

# ================= LOGOUT =================
@app.route('/logout')
def logout():
    logout_user()
    return redirect('/login')

if __name__ == '__main__':
    app.run(debug=True)