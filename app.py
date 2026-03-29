# app.py
import threading, datetime, random, time, smtplib, eventlet
from email.mime.multipart import MIMEMultipart
from email.mime.text      import MIMEText
eventlet.monkey_patch()

from flask import Flask, render_template, request, session, redirect, url_for, jsonify
from flask_socketio import SocketIO, emit, join_room

import db
from train_model import CyberbullyingDetector

app = Flask(__name__)
app.secret_key = 'safechat-secret-key-2024'
socketio = SocketIO(app, async_mode='eventlet', cors_allowed_origins='*')


# ═════════════════════════════════════════════════════════════════════════════
#  GMAIL CONFIGURATION  —  fill in your Gmail credentials below
#  ─────────────────────────────────────────────────────────────────────────
#  STEP 1: Enable 2-Step Verification on your Google account
#          https://myaccount.google.com/security
#
#  STEP 2: Create an App Password (NOT your normal Gmail password)
#          https://myaccount.google.com/apppasswords
#          → Select app: Mail
#          → Select device: Other → type "SafeChat" → Generate
#          → Copy the 16-character password shown
#
#  STEP 3: Fill in below:
# ═════════════════════════════════════════════════════════════════════════════
GMAIL_ADDRESS  = 'your_gmail@gmail.com'    # your Gmail address
GMAIL_APP_PASS = 'xxxx xxxx xxxx xxxx'     # 16-char App Password from Step 2
# ═════════════════════════════════════════════════════════════════════════════


def send_otp_email(to_email, username, otp):
    """
    Sends a styled OTP email via Gmail SMTP.
    Returns (success: bool, error_message: str | None)
    """
    # Demo mode — no Gmail configured yet
    if GMAIL_ADDRESS == 'your_gmail@gmail.com' or 'xxxx' in GMAIL_APP_PASS:
        print(f"\n{'='*48}")
        print(f"  [DEMO] OTP for {to_email}: {otp}")
        print(f"  Configure GMAIL_ADDRESS + GMAIL_APP_PASS in app.py")
        print(f"{'='*48}\n")
        return True, None   # allow flow to continue in demo mode

    subject = f"SafeChat — Your OTP is {otp}"

    # ── plain text fallback ───────────────────────────────────────────────────
    plain = f"""
Hi {username},

Your SafeChat verification code is:

  {otp}

This code expires in 5 minutes.
Do not share it with anyone.

— SafeChat Team
"""

    # ── HTML email body ───────────────────────────────────────────────────────
    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="margin:0;padding:0;background:#07090c;font-family:'Helvetica Neue',Arial,sans-serif">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#07090c;padding:40px 20px">
  <tr><td align="center">
    <table width="520" cellpadding="0" cellspacing="0"
           style="background:#0d1017;border:1px solid #1e2838;border-radius:16px;overflow:hidden">

      <!-- header -->
      <tr>
        <td style="background:linear-gradient(135deg,#00d4aa,#38bdf8);padding:32px;text-align:center">
          <div style="font-size:32px;margin-bottom:8px">🛡</div>
          <div style="font-size:22px;font-weight:800;color:#07090c;letter-spacing:-0.5px">SafeChat</div>
          <div style="font-size:13px;color:rgba(7,9,12,.6);margin-top:4px">Email Verification</div>
        </td>
      </tr>

      <!-- body -->
      <tr>
        <td style="padding:36px 40px">
          <p style="margin:0 0 8px;font-size:15px;color:#c8d3e0">Hi <strong style="color:#00d4aa">{username}</strong>,</p>
          <p style="margin:0 0 28px;font-size:14px;color:#475569;line-height:1.6">
            Use the code below to verify your email and complete your SafeChat registration.
          </p>

          <!-- OTP box -->
          <div style="background:#0a0c0f;border:2px dashed #00d4aa;border-radius:12px;
                      padding:28px;text-align:center;margin-bottom:28px">
            <div style="font-size:11px;letter-spacing:2px;text-transform:uppercase;
                        color:#475569;margin-bottom:12px;font-family:monospace">
              Your Verification Code
            </div>
            <div style="font-size:46px;font-weight:800;letter-spacing:16px;color:#00d4aa;
                        font-family:'Courier New',monospace">
              {otp}
            </div>
            <div style="font-size:12px;color:#475569;margin-top:12px;font-family:monospace">
              ⏱ Expires in 5 minutes
            </div>
          </div>

          <div style="background:#161d29;border-radius:8px;padding:14px 16px;margin-bottom:24px">
            <p style="margin:0;font-size:12px;color:#475569;line-height:1.7;font-family:monospace">
              🔒 <strong style="color:#c8d3e0">Security tip:</strong> SafeChat will never ask for
              your OTP via chat or phone. Do not share this code with anyone.
            </p>
          </div>

          <p style="margin:0;font-size:13px;color:#475569;line-height:1.6">
            If you didn't request this, you can safely ignore this email.
          </p>
        </td>
      </tr>

      <!-- footer -->
      <tr>
        <td style="background:#080a0d;padding:20px 40px;border-top:1px solid #1e2838;text-align:center">
          <p style="margin:0;font-size:11px;color:#2a3040;font-family:monospace">
            SafeChat · AI-powered safe messaging · Do not reply to this email
          </p>
        </td>
      </tr>

    </table>
  </td></tr>
</table>
</body>
</html>
"""

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From']    = f'SafeChat <{GMAIL_ADDRESS}>'
        msg['To']      = to_email

        msg.attach(MIMEText(plain, 'plain'))
        msg.attach(MIMEText(html,  'html'))

        with smtplib.SMTP('smtp.gmail.com', 587) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.login(GMAIL_ADDRESS, GMAIL_APP_PASS)
            smtp.sendmail(GMAIL_ADDRESS, to_email, msg.as_string())

        print(f"[EMAIL] OTP sent to {to_email}")
        return True, None

    except smtplib.SMTPAuthenticationError:
        err = ('Gmail authentication failed. '
               'Make sure you used an App Password (not your Gmail password). '
               'Enable 2-Step Verification first at myaccount.google.com/security')
        print(f"[EMAIL] Auth error: {err}")
        return False, err

    except smtplib.SMTPException as e:
        print(f"[EMAIL] SMTP error: {e}")
        return False, f'Email sending failed: {str(e)}'

    except Exception as e:
        print(f"[EMAIL] Unexpected error: {e}")
        return False, f'Could not send email: {str(e)}'


# ── ML model ──────────────────────────────────────────────────────────────────
detector = CyberbullyingDetector()
try:
    detector.load_model()
except Exception:
    print("[APP] Training model — needs cyberbullying_dataset1.csv")
    detector.train(); detector.save_model()

# ── config ────────────────────────────────────────────────────────────────────
CONF_THRESHOLD = 0.65
MAX_WARNINGS   = 3
MUTE_SECONDS   = 30
OTP_EXPIRY     = 300   # 5 minutes

# ── server state ──────────────────────────────────────────────────────────────
connected = {}   # sid → username
sid_of    = {}   # username → sid
warnings  = {}   # username → int
muted     = {}   # username → bool
otp_store = {}   # email → {otp, expires_at, next_allowed, username, password}


# ── helpers ───────────────────────────────────────────────────────────────────
def dm_room(a, b):
    return 'dm__' + '__'.join(sorted([a, b]))

def online_list():
    seen, out = set(), []
    for u in connected.values():
        if u not in seen:
            seen.add(u)
            out.append({'username': u, 'warnings': warnings.get(u,0), 'muted': muted.get(u,False)})
    return out

def generate_otp():
    return str(random.randint(100000, 999999))

def run_check(message, username, sender_sid, alert_room, is_dm=False):
    r = detector.predict(message)
    if r['is_bully'] and r['confidence'] >= CONF_THRESHOLD:
        conf = r['confidence']
        warnings[username] = warnings.get(username, 0) + 1
        db.update_warnings(username, warnings[username])
        db.save_message(username, message, blocked=True, room='dm' if is_dm else 'group')
        db.log_warning_event(username, conf, message)
        socketio.emit('blocked', {
            'text': f'⚠ Message blocked — {conf:.0%} confidence',
            'warnings': warnings[username], 'max': MAX_WARNINGS
        }, to=sender_sid)
        socketio.emit('bully_alert', {
            'user': username, 'confidence': f'{conf:.0%}', 'online': online_list()
        }, to=alert_room, include_self=False)
        if warnings[username] >= MAX_WARNINGS:
            do_mute(username, sender_sid)
        return False
    return True

def do_mute(username, sid):
    if muted.get(username): return
    muted[username] = True
    socketio.emit('you_are_muted', {'text': f'🔇 Muted for {MUTE_SECONDS}s'}, to=sid)
    socketio.emit('system', {
        'text': f'🔇 {username} muted for {MUTE_SECONDS}s', 'online': online_list()
    }, to='main')
    def unmute():
        muted[username] = False; warnings[username] = 0
        db.update_warnings(username, 0)
        socketio.emit('system', {'text': f'✅ {username} unmuted.', 'online': online_list()}, to='main')
        t = sid_of.get(username)
        if t: socketio.emit('unmuted', {'text': '✅ You are unmuted.'}, to=t)
    th = threading.Timer(MUTE_SECONDS, unmute); th.daemon = True; th.start()


# ── HTTP ROUTES ───────────────────────────────────────────────────────────────
@app.route('/')
def index():
    if 'username' not in session: return redirect(url_for('login'))
    return render_template('index.html', username=session['username'])

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        action   = request.form.get('action', '')
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if action == 'login':
            if not username or not password:
                error = 'Username and password are required.'
            else:
                ok, w = db.login_user(username, password)
                if ok:
                    session['username'] = username
                    warnings[username]  = w or 0
                    return redirect(url_for('index'))
                error = 'Invalid username or password.'
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))


# ── API: Send OTP via Gmail ───────────────────────────────────────────────────
@app.route('/api/send-otp', methods=['POST'])
def api_send_otp():
    data     = request.get_json()
    username = (data.get('username') or '').strip()
    password = (data.get('password') or '').strip()
    email    = (data.get('email') or '').strip().lower()

    # ── validate username ─────────────────────────────────────────────────────
    if not username:
        return jsonify({'ok': False, 'error': 'Username is required.'})
    if not username.replace('_','').isalnum() or not (3 <= len(username) <= 20):
        return jsonify({'ok': False, 'error': 'Username: 3–20 chars, letters/numbers/underscore only.'})

    # ── validate password ─────────────────────────────────────────────────────
    if len(password) < 6:
        return jsonify({'ok': False, 'error': 'Password must be at least 6 characters.'})

    # ── validate email ────────────────────────────────────────────────────────
    import re
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
        return jsonify({'ok': False, 'error': 'Enter a valid email address.'})

    # ── check duplicates ──────────────────────────────────────────────────────
    all_users = {u[0] for u in db.get_all_users()}
    if username in all_users:
        return jsonify({'ok': False, 'error': 'Username already taken. Choose another.'})

    if db.email_exists(email):
        return jsonify({'ok': False, 'error': 'This email is already registered.'})

    # ── rate limit (60s cooldown per email) ───────────────────────────────────
    existing = otp_store.get(email)
    if existing and time.time() < existing.get('next_allowed', 0):
        wait = int(existing['next_allowed'] - time.time())
        return jsonify({'ok': False, 'error': f'Please wait {wait}s before requesting another OTP.'})

    # ── generate OTP ──────────────────────────────────────────────────────────
    otp     = generate_otp()
    is_demo = (GMAIL_ADDRESS == 'your_gmail@gmail.com' or 'xxxx' in GMAIL_APP_PASS)

    # Send email in background thread so it doesn't block the response
    success, err = send_otp_email(email, username, otp)

    if not success:
        return jsonify({'ok': False, 'error': err})

    # ── store OTP ─────────────────────────────────────────────────────────────
    otp_store[email] = {
        'otp':          otp,
        'expires_at':   time.time() + OTP_EXPIRY,
        'next_allowed': time.time() + 60,
        'username':     username,
        'password':     password,
    }

    resp = {'ok': True, 'message': f'OTP sent to {email}', 'is_demo': is_demo}
    if is_demo:
        resp['demo_otp'] = otp
    return jsonify(resp)


# ── API: Verify OTP ───────────────────────────────────────────────────────────
@app.route('/api/verify-otp', methods=['POST'])
def api_verify_otp():
    data  = request.get_json()
    email = (data.get('email') or '').strip().lower()
    otp   = (data.get('otp') or '').strip()

    record = otp_store.get(email)

    if not record:
        return jsonify({'ok': False, 'error': 'No OTP found. Please request a new one.'})
    if time.time() > record['expires_at']:
        del otp_store[email]
        return jsonify({'ok': False, 'error': 'OTP expired. Please request a new one.'})
    if otp != record['otp']:
        return jsonify({'ok': False, 'error': 'Incorrect OTP. Please check and try again.'})

    # ── register account ──────────────────────────────────────────────────────
    username = record['username']
    password = record['password']
    del otp_store[email]

    if not db.register_user(username, password, email=email):
        return jsonify({'ok': False, 'error': 'Username was just taken. Please choose another.'})

    session['username'] = username
    warnings[username]  = 0
    return jsonify({'ok': True, 'redirect': '/'})


# ── Other pages ───────────────────────────────────────────────────────────────
@app.route('/history')
def history():
    if 'username' not in session: return redirect(url_for('login'))
    search = request.args.get('q', '')
    rows = db.get_chat_history(limit=300, search=search or None)
    return render_template('history.html', username=session['username'],
                           messages=rows, search=search)

@app.route('/analytics')
def analytics():
    if 'username' not in session: return redirect(url_for('login'))
    return render_template('analytics.html', username=session['username'])

@app.route('/api/analytics')
def api_analytics():
    if 'username' not in session: return jsonify({'error': 'unauthorized'}), 403
    return jsonify(db.get_analytics_data())


# ── SOCKETIO ──────────────────────────────────────────────────────────────────
@socketio.on('connect')
def on_connect():
    if 'username' not in session: return False
    username = session['username']; sid = request.sid
    connected[sid] = username; sid_of[username] = sid
    muted.setdefault(username, False)
    if username not in warnings:
        all_u = {u[0]: u[2] for u in db.get_all_users()}
        warnings[username] = all_u.get(username, 0)
    join_room('main')
    hist = db.get_recent_messages(50, room='group')
    emit('history', {'room': 'group', 'messages': [
        {'sender': r[0], 'message': r[1], 'time': r[2][:16]} for r in hist]})
    emit('my_warnings', {'count': warnings[username], 'max': MAX_WARNINGS})
    emit('system', {'text': f'{username} joined', 'online': online_list()}, to='main')

@socketio.on('disconnect')
def on_disconnect():
    sid = request.sid; username = connected.pop(sid, None)
    if username:
        sid_of.pop(username, None)
        emit('system', {'text': f'{username} left', 'online': online_list()}, to='main')

@socketio.on('group_message')
def on_group_message(data):
    sid = request.sid; username = connected.get(sid)
    if not username: return
    message = (data.get('message') or '').strip()
    if not message: return
    if muted.get(username): emit('you_are_muted', {'text': '🔇 You are muted.'}); return
    if not run_check(message, username, sid, 'main'): return
    db.save_message(username, message, blocked=False, room='group')
    ts = datetime.datetime.now().strftime('%H:%M')
    emit('new_message', {'room': 'group', 'sender': username, 'message': message,
                          'time': ts, 'self': False}, to='main', include_self=False)
    emit('new_message', {'room': 'group', 'sender': username, 'message': message,
                          'time': ts, 'self': True})

@socketio.on('open_dm')
def on_open_dm(data):
    sid = request.sid; username = connected.get(sid)
    target = (data.get('target') or '').strip()
    if not username or not target or target == username: return
    room = dm_room(username, target); join_room(room)
    hist = db.get_dm_history(username, target, limit=50)
    emit('history', {'room': room, 'messages': [
        {'sender': r[0], 'message': r[1], 'time': r[2][:16]} for r in hist]})

@socketio.on('dm_message')
def on_dm_message(data):
    sid = request.sid; username = connected.get(sid)
    target  = (data.get('target') or '').strip()
    message = (data.get('message') or '').strip()
    if not username or not target or not message: return
    if muted.get(username): emit('you_are_muted', {'text': '🔇 You are muted.'}); return
    room = dm_room(username, target)
    if not run_check(message, username, sid, room, is_dm=True): return
    db.save_dm(username, target, message)
    ts = datetime.datetime.now().strftime('%H:%M')
    target_sid = sid_of.get(target)
    if target_sid:
        socketio.emit('new_message', {'room': room, 'sender': username, 'message': message,
                                       'time': ts, 'self': False, 'dm_from': username}, to=target_sid)
    emit('new_message', {'room': room, 'sender': username, 'message': message,
                          'time': ts, 'self': True, 'dm_to': target})


# ── RUN ───────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    db.init_db()
    is_demo = (GMAIL_ADDRESS == 'your_gmail@gmail.com' or 'xxxx' in GMAIL_APP_PASS)
    print("=" * 50)
    print(f"  SafeChat  → http://127.0.0.1:5000")
    print(f"  History   → http://127.0.0.1:5000/history")
    print(f"  Analytics → http://127.0.0.1:5000/analytics")
    print(f"  Email OTP : {'DEMO MODE (OTP printed here)' if is_demo else f'Gmail ({GMAIL_ADDRESS})'}")
    print("=" * 50)
    socketio.run(app, host='127.0.0.1', port=5000, debug=False)
