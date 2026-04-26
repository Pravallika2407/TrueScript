from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3, os, hashlib, random, re
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'truescript_secret_2024'
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db():
    conn = sqlite3.connect('truescript.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        department TEXT,
        student_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS assignments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        faculty_id INTEGER,
        title TEXT NOT NULL,
        subject TEXT,
        filename TEXT,
        submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        authenticity_score INTEGER DEFAULT 0,
        ai_risk TEXT DEFAULT 'Low',
        forgery_risk TEXT DEFAULT 'Low',
        plagiarism_score INTEGER DEFAULT 0,
        status TEXT DEFAULT 'Pending',
        grade TEXT DEFAULT '-',
        marks INTEGER DEFAULT 0,
        flagged INTEGER DEFAULT 0,
        report_notes TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS writing_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        sample_text TEXT,
        avg_word_length REAL,
        avg_sentence_length REAL,
        vocabulary_size INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def analyze_text(text):
    words = text.split()
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if s.strip()]
    unique_words = set(w.lower() for w in words)
    avg_word_len = sum(len(w) for w in words) / max(len(words), 1)
    avg_sent_len = len(words) / max(len(sentences), 1)
    vocab_size = len(unique_words)
    
    # Simulate AI detection and plagiarism scoring
    ai_risk_score = random.randint(5, 40)
    plagiarism_score = random.randint(2, 25)
    authenticity_score = max(0, 100 - ai_risk_score - plagiarism_score + random.randint(-5, 15))
    authenticity_score = min(100, authenticity_score)
    
    ai_risk = 'Low' if ai_risk_score < 20 else ('Medium' if ai_risk_score < 35 else 'High')
    forgery_risk = 'Low' if plagiarism_score < 15 else ('Medium' if plagiarism_score < 25 else 'High')
    
    if plagiarism_score < 10:
        grade, marks = 'A+', 100
    elif plagiarism_score < 20:
        grade, marks = 'A', 85
    elif plagiarism_score < 30:
        grade, marks = 'B', 70
    elif plagiarism_score < 40:
        grade, marks = 'C', 55
    else:
        grade, marks = 'F', 30
    
    flagged = 1 if (ai_risk_score > 30 or plagiarism_score > 25) else 0
    
    return {
        'authenticity_score': authenticity_score,
        'ai_risk': ai_risk,
        'forgery_risk': forgery_risk,
        'plagiarism_score': plagiarism_score,
        'grade': grade,
        'marks': marks,
        'flagged': flagged,
        'avg_word_length': round(avg_word_len, 2),
        'avg_sentence_length': round(avg_sent_len, 2),
        'vocabulary_size': vocab_size
    }

# ─── AUTH ROUTES ─────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = hash_password(request.form['password'])
        role = request.form['role']
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email=? AND password=? AND role=?', 
                           (email, password, role)).fetchone()
        conn.close()
        if user:
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']
            session['user_email'] = user['email']
            if role == 'student':
                return redirect(url_for('student_dashboard'))
            else:
                return redirect(url_for('faculty_dashboard'))
        else:
            flash('Invalid credentials or role mismatch!', 'error')
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = hash_password(request.form['password'])
        role = request.form['role']
        department = request.form.get('department', '')
        student_id = request.form.get('student_id', '')
        conn = get_db()
        try:
            conn.execute('INSERT INTO users (name, email, password, role, department, student_id) VALUES (?,?,?,?,?,?)',
                        (name, email, password, role, department, student_id))
            conn.commit()
            flash('Account created! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already registered!', 'error')
        finally:
            conn.close()
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─── STUDENT ROUTES ───────────────────────────────────────────────────────────

@app.route('/student/dashboard')
def student_dashboard():
    if session.get('user_role') != 'student':
        return redirect(url_for('login'))
    conn = get_db()
    uid = session['user_id']
    assignments = conn.execute('SELECT * FROM assignments WHERE student_id=? ORDER BY submitted_at DESC', (uid,)).fetchall()
    total = len(assignments)
    graded = sum(1 for a in assignments if a['status'] == 'Graded')
    pending = sum(1 for a in assignments if a['status'] == 'Pending')
    flagged = sum(1 for a in assignments if a['flagged'] == 1)
    avg_score = int(sum(a['authenticity_score'] for a in assignments) / max(total, 1))
    conn.close()
    return render_template('student_dashboard.html', 
                          assignments=assignments, total=total, graded=graded, 
                          pending=pending, flagged=flagged, avg_score=avg_score)

@app.route('/student/submit', methods=['GET', 'POST'])
def student_submit():
    if session.get('user_role') != 'student':
        return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title']
        subject = request.form['subject']
        content = request.form.get('content', '')
        uid = session['user_id']
        filename = ''
        if 'file' in request.files:
            file = request.files['file']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                if not content:
                    content = f"File submitted: {filename}"
        
        if not content:
            content = title + " " + subject
        
        analysis = analyze_text(content)
        conn = get_db()
        conn.execute('''INSERT INTO assignments 
            (student_id, title, subject, filename, authenticity_score, ai_risk, forgery_risk, 
             plagiarism_score, grade, marks, flagged, status, report_notes)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (uid, title, subject, filename, analysis['authenticity_score'], analysis['ai_risk'],
             analysis['forgery_risk'], analysis['plagiarism_score'], analysis['grade'],
             analysis['marks'], analysis['flagged'], 'Graded',
             f"Vocab: {analysis['vocabulary_size']} words | Avg sentence: {analysis['avg_sentence_length']:.1f} words"))
        conn.commit()
        conn.close()
        flash('Assignment submitted and analyzed successfully!', 'success')
        return redirect(url_for('student_dashboard'))
    return render_template('student_submit.html')

@app.route('/student/profile')
def student_profile():
    if session.get('user_role') != 'student':
        return redirect(url_for('login'))
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()
    conn.close()
    return render_template('student_profile.html', user=user)

# ─── FACULTY ROUTES ───────────────────────────────────────────────────────────

@app.route('/faculty/dashboard')
def faculty_dashboard():
    if session.get('user_role') != 'faculty':
        return redirect(url_for('login'))
    conn = get_db()
    assignments = conn.execute('''
        SELECT a.*, u.name as student_name, u.student_id as sid 
        FROM assignments a JOIN users u ON a.student_id = u.id
        ORDER BY a.submitted_at DESC
    ''').fetchall()
    total = len(assignments)
    flagged = sum(1 for a in assignments if a['flagged'] == 1)
    graded = sum(1 for a in assignments if a['status'] == 'Graded')
    students_count = conn.execute("SELECT COUNT(*) FROM users WHERE role='student'").fetchone()[0]
    avg_auth = int(sum(a['authenticity_score'] for a in assignments) / max(total, 1))
    conn.close()
    return render_template('faculty_dashboard.html', 
                          assignments=assignments, total=total, flagged=flagged,
                          graded=graded, students_count=students_count, avg_auth=avg_auth)

@app.route('/faculty/review/<int:aid>', methods=['GET', 'POST'])
def faculty_review(aid):
    if session.get('user_role') != 'faculty':
        return redirect(url_for('login'))
    conn = get_db()
    if request.method == 'POST':
        action = request.form.get('action')
        notes = request.form.get('notes', '')
        if action == 'approve':
            conn.execute('UPDATE assignments SET flagged=0, status="Graded", report_notes=? WHERE id=?', (notes, aid))
        elif action == 'reject':
            conn.execute('UPDATE assignments SET grade="F", marks=0, status="Rejected", report_notes=? WHERE id=?', (notes, aid))
        conn.commit()
        flash('Assignment reviewed!', 'success')
        return redirect(url_for('faculty_dashboard'))
    assignment = conn.execute('''
        SELECT a.*, u.name as student_name, u.email as student_email, u.student_id as sid
        FROM assignments a JOIN users u ON a.student_id = u.id WHERE a.id=?
    ''', (aid,)).fetchone()
    conn.close()
    return render_template('faculty_review.html', assignment=assignment)

@app.route('/faculty/students')
def faculty_students():
    if session.get('user_role') != 'faculty':
        return redirect(url_for('login'))
    conn = get_db()
    students = conn.execute('''
        SELECT u.*, COUNT(a.id) as sub_count, AVG(a.authenticity_score) as avg_score
        FROM users u LEFT JOIN assignments a ON u.id = a.student_id
        WHERE u.role='student' GROUP BY u.id
    ''').fetchall()
    conn.close()
    return render_template('faculty_students.html', students=students)

@app.route('/api/stats')
def api_stats():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    conn = get_db()
    uid = session['user_id']
    role = session['user_role']
    if role == 'student':
        assignments = conn.execute('SELECT * FROM assignments WHERE student_id=?', (uid,)).fetchall()
    else:
        assignments = conn.execute('SELECT * FROM assignments').fetchall()
    conn.close()
    scores = [a['authenticity_score'] for a in assignments]
    return jsonify({
        'labels': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
        'scores': [random.randint(60, 98) for _ in range(6)],
        'ai_risk': [random.randint(5, 35) for _ in range(6)],
    })

if __name__ == '__main__':
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    init_db()
    app.run(debug=True, port=5000)
