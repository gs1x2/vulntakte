import sqlite3
import os
from flask import Flask, request, render_template, render_template_string, redirect, url_for, session, g, send_file

app = Flask(__name__)
app.secret_key = 'vk_super_secret_key_2024'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

DATABASE = 'vulntakte.db'

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
    return db

def init_db():
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                          (id INTEGER PRIMARY KEY, username TEXT, password TEXT, avatar TEXT, status TEXT)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS posts 
                          (id INTEGER PRIMARY KEY, author_id INTEGER, author_name TEXT, content TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        
        cursor.execute("SELECT * FROM users WHERE username = 'admin'")
        if not cursor.fetchone():
            cursor.execute("INSERT INTO users (username, password, avatar, status) VALUES ('admin', 'admin123', 'default.png', 'Founder of Vulntakte')")
        db.commit()

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('feed'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db()
        cursor = conn.cursor()
        
        query = f"SELECT * FROM users WHERE username = '{username}' AND password = '{password}'"
        
        try:
            cursor.execute(query)
            user = cursor.fetchone()
            if user:
                session['user_id'] = user[0]
                session['username'] = user[1]
                return redirect(url_for('feed'))
            else:
                return render_template('login.html', error="Incorrect login or password")
        except Exception as e:
            return render_template('login.html', error=str(e))
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM users WHERE username = '{username}'")
        if cursor.fetchone():
             return render_template('register.html', error="User already exists")
        
        cursor.execute(f"INSERT INTO users (username, password, avatar, status) VALUES ('{username}', '{password}', 'default.png', 'New here!')")
        conn.commit()
        return redirect(url_for('login'))
        
    return render_template('register.html')

@app.route('/feed', methods=['GET', 'POST'])
def feed():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'POST':
        content = request.form['content']
        author_id = session['user_id']
        author_name = session['username']
        
        cursor.execute(f"INSERT INTO posts (author_id, author_name, content) VALUES ({author_id}, '{author_name}', '{content}')")
        conn.commit()

    cursor.execute("SELECT * FROM posts ORDER BY id DESC")
    posts = cursor.fetchall()
    
    return render_template('feed.html', posts=posts)

@app.route('/id<int:user_id>')
def profile(user_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")
    user = cursor.fetchone()
    
    if not user:
        return "User not found", 404

   
    template = f"""
    {{% extends "base.html" %}}
    {{% block content %}}
    <div class="profile-header">
        <div class="avatar-area">
            <img src="/media?file={user[3]}" class="avatar-big">
        </div>
        <div class="info-area">
            <h2>{user[1]}</h2>
            <p class="status">"{user[4]}"</p>
            {{% if session.user_id == {user[0]} %}}
                <a href="/settings" class="btn">Редактировать</a>
            {{% endif %}}
        </div>
    </div>
    {{% endblock %}}
    """
    return render_template_string(template)

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        new_status = request.form.get('status')
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file.filename != '':
                filename = file.filename
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                cursor.execute(f"UPDATE users SET avatar = '{filename}' WHERE id = {session['user_id']}")
        
        if new_status:
            cursor.execute(f"UPDATE users SET status = '{new_status}' WHERE id = {session['user_id']}")
        
        conn.commit()
        return redirect(url_for('profile', user_id=session['user_id']))

    return render_template('settings.html')

@app.route('/media')
def get_media():
    filename = request.args.get('file')
    if not filename:
        return "No file specified", 400
    
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    # LFI Logic
    try:
        # Intentionally not using send_from_directory to allow traversal
        if os.path.exists(filepath):
             return send_file(filepath)
        
        # If traversal leads outside
        if os.path.exists(filename):
             return send_file(filename)
             
        # Fallback for traversal relative path
        try:
             with open(filepath, 'rb') as f:
                 return f.read()
        except:
             return "File not found", 404
             
    except Exception as e:
        return str(e), 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    init_db()
    app.run(host='0.0.0.0', port=5000)
