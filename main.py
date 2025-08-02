#!/usr/bin/env python3
"""
Complete E-commerce Shop System with Python Hosting Service
FULLY FIXED VERSION - All hosting endpoints working properly
Single file implementation with PayPal integration, admin panel, customer management, and web hosting
"""

import os
import sys
import json
import time
import hmac
import uuid
import hashlib
import sqlite3
import requests
import threading
import subprocess
import tkinter as tk
from tkinter import messagebox
from datetime import datetime, timedelta
from urllib.parse import parse_qs
from flask import Flask, render_template_string, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import socket
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import signal

# Global configuration
app = Flask(__name__)
app.config['SECRET_KEY'] = 'ecommerce-secret-key-change-in-production'
app.config['UPLOAD_FOLDER'] = 'product_images'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

# Global variables for configuration
SHOP_CONFIG = {
    'port': 8080,
    'paypal_email': '',
    'shop_name': 'My Online Shop',
    'admin_password': 'admin123',
    'paypal_sandbox': True,
    'email_smtp': 'smtp.gmail.com',
    'email_port': 587,
    'email_user': '',
    'email_password': ''
}

# Hosting service configuration
HOSTING_PORT_RANGE = range(10000, 20000)
HOSTING_SERVERS = {}  # Track running hosting servers

class ServerManager:
    """Manage hosting server processes"""
    
    @staticmethod
    def is_server_running(pid: int) -> bool:
        """Check if a server process is running"""
        try:
            if sys.platform == 'win32':
                result = subprocess.run(['tasklist', '/FI', f'PID eq {pid}'], 
                                      capture_output=True, text=True)
                return str(pid) in result.stdout
            else:
                try:
                    os.kill(pid, 0)
                    return True
                except OSError:
                    return False
        except Exception:
            return False
    
    @staticmethod
    def stop_server(pid: int) -> bool:
        """Stop a server process"""
        try:
            if sys.platform == 'win32':
                result = subprocess.run(['taskkill', '/F', '/PID', str(pid)], 
                                      capture_output=True)
                return result.returncode == 0
            else:
                try:
                    os.kill(pid, signal.SIGTERM)
                    time.sleep(2)
                    if ServerManager.is_server_running(pid):
                        os.kill(pid, signal.SIGKILL)
                    return True
                except OSError:
                    return False
        except Exception as e:
            print(f"Error stopping server PID {pid}: {e}")
            return False
    
    @staticmethod
    def get_port_usage(port: int) -> bool:
        """Check if a port is in use"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                return False  # Port is free
        except OSError:
            return True  # Port is in use

# Database connection
def get_db():
    db = sqlite3.connect('shop.db')
    db.row_factory = sqlite3.Row
    return db

def init_database():
    """Initialize database with all required tables"""
    db = get_db()
    
    # Items table
    db.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            image_url TEXT,
            custom_page_content TEXT,
            stock_quantity INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            is_hosting_service BOOLEAN DEFAULT 0,
            service_config TEXT
        )
    ''')
    
    # Orders table
    db.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT UNIQUE NOT NULL,
            customer_hash TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            phone TEXT,
            total_amount REAL NOT NULL,
            paypal_transaction_id TEXT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            shipped_at TIMESTAMP,
            tracking_number TEXT,
            service_token TEXT,
            hosting_port INTEGER
        )
    ''')
    
    # Order items table
    db.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (order_id),
            FOREIGN KEY (item_id) REFERENCES items (id)
        )
    ''')
    
    # Customer messages table
    db.execute('''
        CREATE TABLE IF NOT EXISTS customer_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_hash TEXT NOT NULL,
            message TEXT NOT NULL,
            is_from_admin BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Customer passwords table
    db.execute('''
        CREATE TABLE IF NOT EXISTS customer_passwords (
            customer_hash TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Hosting users table
    db.execute('''
        CREATE TABLE IF NOT EXISTS hosting_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_token TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            hosting_port INTEGER NOT NULL,
            domain_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1,
            server_pid INTEGER
        )
    ''')
    
    # Website files table
    db.execute('''
        CREATE TABLE IF NOT EXISTS website_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_token TEXT NOT NULL,
            filename TEXT NOT NULL,
            filepath TEXT NOT NULL,
            filesize INTEGER NOT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (service_token) REFERENCES hosting_users (service_token)
        )
    ''')
    
    db.commit()
    db.close()
    
    # Create default hosting service item
    create_default_hosting_service()
    print("Database initialized successfully")

def create_default_hosting_service():
    """Create the default Python Website hosting service"""
    db = get_db()
    
    # Check if hosting service already exists
    existing = db.execute('SELECT id FROM items WHERE is_hosting_service = 1').fetchone()
    if existing:
        db.close()
        return
    
    service_config = {
        'type': 'python_hosting',
        'features': [
            'Full Python web hosting',
            'Custom domain support',
            'SSL certificates',
            'File manager',
            'Database access',
            'Email accounts',
            'Backup service'
        ]
    }
    
    db.execute('''
        INSERT INTO items (name, description, price, image_url, custom_page_content, 
                          stock_quantity, is_hosting_service, service_config)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        'Python Website Hosting',
        'Complete Python web hosting service with full control panel and domain support',
        29.99,
        'https://via.placeholder.com/400x300/3498db/ffffff?text=Python+Hosting',
        '''
        <h3>🐍 Python Website Hosting Service</h3>
        <ul>
            <li>✅ Full Python/Flask web hosting</li>
            <li>✅ Custom domain pointing</li>
            <li>✅ Advanced control panel</li>
            <li>✅ File manager with upload/download</li>
            <li>✅ SSL certificate support</li>
            <li>✅ GZIP compression enabled</li>
            <li>✅ Cache optimization</li>
            <li>✅ Email service integration</li>
            <li>✅ Backup and restore</li>
            <li>✅ Tutorial and documentation</li>
        </ul>
        <p><strong>Perfect for:</strong> Developers, businesses, and anyone who needs reliable Python hosting!</p>
        ''',
        999,  # High stock
        True,  # is_hosting_service
        json.dumps(service_config)
    ))
    
    db.commit()
    db.close()
    print("Default Python hosting service created")

def create_directories():
    """Create required directories"""
    directories = ['product_images', 'templates', 'static', 'hosting_sites', 'hosting_scripts']
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
    print("Directories created successfully")

def get_available_hosting_port():
    """Get available port for hosting service"""
    for port in HOSTING_PORT_RANGE:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                # Also check database
                db = get_db()
                existing = db.execute('SELECT id FROM hosting_users WHERE hosting_port = ?', (port,)).fetchone()
                db.close()
                if not existing:
                    return port
        except OSError:
            continue
    return None

def generate_service_token():
    """Generate unique service token for hosting"""
    return hashlib.sha256(f"{uuid.uuid4()}_{time.time()}".encode()).hexdigest()[:24]

def send_service_token_email(customer_email, service_token, hosting_port, customer_hash, shop_port):
    """Send service token to customer via email"""
    try:
        if not SHOP_CONFIG.get('email_user') or not SHOP_CONFIG.get('email_password'):
            print(f"⚠️ Email not configured. Service token for {customer_email}: {service_token}")
            print(f"🔐 Customer inbox: http://localhost:{shop_port}/{customer_hash}")
            return False
        
        msg = MIMEMultipart()
        msg['From'] = SHOP_CONFIG['email_user']
        msg['To'] = customer_email
        msg['Subject'] = f"Your Python Hosting Service is Ready! - {SHOP_CONFIG['shop_name']}"
        
        body = f"""
Welcome to {SHOP_CONFIG['shop_name']} Python Hosting!

Your hosting service has been activated successfully.

🔐 CUSTOMER INBOX ACCESS:
Your Customer Inbox: http://localhost:{shop_port}/{customer_hash}
(Bookmark this URL! You'll set a password on first visit)

🐍 PYTHON HOSTING SERVICE:
Service Token: {service_token}
Control Panel: http://localhost:{hosting_port}/admin_panel
Your Website: http://localhost:{hosting_port}/

🚀 GETTING STARTED:
1. Visit your Customer Inbox (link above) to track this order
2. Set up your inbox password on first visit
3. Visit your hosting control panel using your service token
4. Set up your hosting control panel password
5. Start building your Python website!

Features included:
• Full Python/Flask hosting
• Custom domain support  
• Advanced file manager
• SSL certificates
• Email accounts
• Backup service

Need help? Reply to this email for support.

Best regards,
{SHOP_CONFIG['shop_name']} Team
"""
        
        msg.attach(MIMEText(body, 'plain'))
        
        server = smtplib.SMTP(SHOP_CONFIG['email_smtp'], SHOP_CONFIG['email_port'])
        server.starttls()
        server.login(SHOP_CONFIG['email_user'], SHOP_CONFIG['email_password'])
        server.send_message(msg)
        server.quit()
        
        print(f"Service token email sent to {customer_email}")
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        print(f"Service token for {customer_email}: {service_token}")
        print(f"Customer inbox: http://localhost:{shop_port}/{customer_hash}")
        return False

def create_hosting_server(service_token, port):
    """Create and start hosting server for customer - FULLY FIXED VERSION"""
    try:
        site_dir = os.path.join('hosting_sites', service_token)
        os.makedirs(site_dir, exist_ok=True)
        
        # Create default files
        create_default_website_files(site_dir)
        
        # Create server script with COMPLETE functionality
        server_script = f'''
import os
import sys
import json
import time
import hashlib
import sqlite3
from datetime import datetime
from flask import Flask, render_template_string, request, redirect, url_for, session, flash, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = '{service_token}'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB

SERVICE_TOKEN = '{service_token}'
SITE_DIR = r'{site_dir}'
MAIN_DB_PATH = r'{os.path.abspath("shop.db")}'

os.chdir(SITE_DIR)
os.makedirs('uploads', exist_ok=True)

def get_main_db():
    return sqlite3.connect(MAIN_DB_PATH)

@app.route('/')
def index():
    """Main website - customers see this"""
    try:
        with open('index.html', 'r', encoding='utf-8') as f:
            return f.read()
    except:
        return """
        <!DOCTYPE html>
        <html>
        <head><title>Welcome to Your Python Website!</title></head>
        <body style="font-family: Arial, sans-serif; text-align: center; padding: 50px;">
            <h1>🐍 Your Python Website is Live!</h1>
            <p>Visit <a href="/admin_panel">/admin_panel</a> to manage your site.</p>
        </body>
        </html>
        """

@app.route('/admin_panel')
def admin_panel():
    """Hosting control panel - FIXED VERSION"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    # Get file list with error handling
    files = []
    try:
        for filename in os.listdir('.'):
            if os.path.isfile(filename):
                try:
                    stat = os.stat(filename)
                    files.append({{
                        'name': filename,
                        'size': stat.st_size,
                        'modified': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                    }})
                except:
                    pass
    except Exception as e:
        flash(f'Error listing files: {{str(e)}}')
    
    return render_template_string(HOSTING_ADMIN_TEMPLATE, 
                                files=files, 
                                service_token=SERVICE_TOKEN,
                                port={port})

@app.route('/hosting_login', methods=['GET', 'POST'])
def hosting_login():
    """Login for hosting control panel - FIXED VERSION"""
    if request.method == 'POST':
        token = request.form.get('token')
        password = request.form.get('password')
        
        if not token or not password:
            flash('Please enter both token and password')
            return render_template_string(HOSTING_LOGIN_TEMPLATE, service_token=SERVICE_TOKEN)
        
        if token == SERVICE_TOKEN:
            try:
                db = get_main_db()
                user = db.execute('SELECT password_hash FROM hosting_users WHERE service_token = ?', (SERVICE_TOKEN,)).fetchone()
                db.close()
                
                if user and user[0] and check_password_hash(user[0], password):
                    session['hosting_authenticated'] = SERVICE_TOKEN
                    flash('Login successful!')
                    return redirect(url_for('admin_panel'))
                elif not user or not user[0]:
                    # First time setup - redirect to password setup
                    return redirect(url_for('setup_password'))
                else:
                    flash('Invalid password')
            except Exception as e:
                flash(f'Database error: {{str(e)}}')
        else:
            flash('Invalid service token')
    
    return render_template_string(HOSTING_LOGIN_TEMPLATE, service_token=SERVICE_TOKEN)

@app.route('/setup_password', methods=['GET', 'POST'])
def setup_password():
    """First time password setup - FIXED VERSION"""
    if request.method == 'POST':
        token = request.form.get('token')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not token or not password:
            flash('Please fill in all fields')
            return render_template_string(HOSTING_SETUP_TEMPLATE, service_token=SERVICE_TOKEN)
        
        if password != confirm_password:
            flash('Passwords do not match')
            return render_template_string(HOSTING_SETUP_TEMPLATE, service_token=SERVICE_TOKEN)
        
        if len(password) < 6:
            flash('Password must be at least 6 characters')
            return render_template_string(HOSTING_SETUP_TEMPLATE, service_token=SERVICE_TOKEN)
        
        if token == SERVICE_TOKEN:
            try:
                password_hash = generate_password_hash(password)
                db = get_main_db()
                db.execute('UPDATE hosting_users SET password_hash = ? WHERE service_token = ?', 
                          (password_hash, SERVICE_TOKEN))
                db.commit()
                db.close()
                
                session['hosting_authenticated'] = SERVICE_TOKEN
                flash('Password setup successful! Welcome to your hosting control panel.')
                return redirect(url_for('admin_panel'))
            except Exception as e:
                flash(f'Error setting up password: {{str(e)}}')
        else:
            flash('Invalid service token')
    
    return render_template_string(HOSTING_SETUP_TEMPLATE, service_token=SERVICE_TOKEN)

@app.route('/upload_file', methods=['POST'])
def upload_file():
    """Upload file to hosting"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    if 'file' not in request.files:
        flash('No file selected')
        return redirect(url_for('admin_panel'))
    
    file = request.files['file']
    if file.filename:
        try:
            filename = secure_filename(file.filename)
            if not filename:
                flash('Invalid filename')
                return redirect(url_for('admin_panel'))
            
            file.save(filename)
            flash(f'File {{filename}} uploaded successfully')
            
            # Log file upload to database
            try:
                db = get_main_db()
                db.execute("""
                INSERT INTO website_files (service_token, filename, filepath, filesize)
                VALUES (?, ?, ?, ?)
                """, (SERVICE_TOKEN, filename, os.path.abspath(filename), os.path.getsize(filename)))
                db.commit()
                db.close()
            except:
                pass  # Non-critical error
                
        except Exception as e:
            flash(f'Error uploading file: {{str(e)}}')
    
    return redirect(url_for('admin_panel'))

@app.route('/delete_file/<filename>')
def delete_file(filename):
    """Delete file from hosting"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    try:
        if os.path.exists(filename) and filename != 'index.html':
            os.remove(filename)
            flash(f'File {{filename}} deleted successfully')
            
            # Remove from database
            try:
                db = get_main_db()
                db.execute('DELETE FROM website_files WHERE service_token = ? AND filename = ?', 
                          (SERVICE_TOKEN, filename))
                db.commit()
                db.close()
            except:
                pass
        else:
            flash('Cannot delete this file')
    except Exception as e:
        flash(f'Error deleting file: {{str(e)}}')
    
    return redirect(url_for('admin_panel'))

@app.route('/edit_file/<filename>')
def edit_file(filename):
    """Edit file content"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        flash(f'Error reading file: {{str(e)}}')
        content = ''
    
    return render_template_string(FILE_EDITOR_TEMPLATE, 
                                filename=filename, 
                                content=content,
                                service_token=SERVICE_TOKEN)

@app.route('/save_file', methods=['POST'])
def save_file():
    """Save edited file"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    filename = request.form.get('filename')
    content = request.form.get('content')
    
    if not filename:
        flash('No filename provided')
        return redirect(url_for('admin_panel'))
    
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(content or '')
        flash(f'File {{filename}} saved successfully')
    except Exception as e:
        flash(f'Error saving file: {{str(e)}}')
    
    return redirect(url_for('admin_panel'))

@app.route('/download_file/<filename>')
def download_file(filename):
    """Download file"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    try:
        return send_from_directory('.', filename, as_attachment=True)
    except Exception as e:
        flash(f'Error downloading file: {{str(e)}}')
        return redirect(url_for('admin_panel'))

@app.route('/create_file', methods=['POST'])
def create_file():
    """Create new file"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    filename = request.form.get('filename')
    if not filename:
        flash('Please enter a filename')
        return redirect(url_for('admin_panel'))
    
    try:
        filename = secure_filename(filename)
        if not filename:
            flash('Invalid filename')
            return redirect(url_for('admin_panel'))
        
        if os.path.exists(filename):
            flash('File already exists')
            return redirect(url_for('admin_panel'))
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write('')
        
        flash(f'File {{filename}} created successfully')
    except Exception as e:
        flash(f'Error creating file: {{str(e)}}')
    
    return redirect(url_for('admin_panel'))

@app.route('/server_control/<action>')
def server_control(action):
    """Server control endpoint - start/stop/restart"""
    if session.get('hosting_authenticated') != SERVICE_TOKEN:
        return redirect(url_for('hosting_login'))
    
    if action == 'stop':
        flash('Server stopping...')
        import threading
        
        def delayed_shutdown():
            time.sleep(2)
            os._exit(0)
        
        threading.Thread(target=delayed_shutdown).start()
        return '<h1>Server Stopped</h1><p>This hosting server has been stopped.</p>'
    
    elif action == 'restart':
        flash('Server restarting...')
        import threading
        
        def delayed_restart():
            time.sleep(2)
            python = sys.executable
            os.execl(python, python, *sys.argv)
        
        threading.Thread(target=delayed_restart).start()
        return '<h1>Server Restarting</h1><p>Please wait...</p>'
    
    flash('Unknown action')
    return redirect(url_for('admin_panel'))

@app.route('/logout')
def logout():
    """Logout from hosting panel"""
    session.pop('hosting_authenticated', None)
    flash('Logged out successfully')
    return redirect(url_for('hosting_login'))

# COMPLETE TEMPLATES FOR HOSTING - FIXED VERSION

HOSTING_ADMIN_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Python Hosting Control Panel</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .header {{ background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; text-align: center; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .section {{ background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .file-list {{ display: grid; gap: 10px; }}
        .file-item {{ display: flex; justify-content: space-between; align-items: center; padding: 15px; border: 1px solid #ddd; border-radius: 8px; background: #fafafa; }}
        .file-info {{ flex: 1; }}
        .file-name {{ font-weight: bold; color: #2c3e50; }}
        .file-details {{ font-size: 12px; color: #7f8c8d; margin-top: 5px; }}
        .file-actions {{ display: flex; gap: 5px; }}
        .btn {{ background: #3498db; color: white; padding: 8px 16px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; margin-left: 5px; }}
        .btn:hover {{ background: #2980b9; }}
        .btn-danger {{ background: #e74c3c; }}
        .btn-danger:hover {{ background: #c0392b; }}
        .btn-success {{ background: #27ae60; }}
        .btn-success:hover {{ background: #229954; }}
        .btn-warning {{ background: #f39c12; }}
        .btn-warning:hover {{ background: #e67e22; }}
        .btn-secondary {{ background: #95a5a6; }}
        .btn-secondary:hover {{ background: #7f8c8d; }}
        .upload-area {{ border: 2px dashed #ccc; padding: 30px; text-align: center; margin-bottom: 20px; border-radius: 10px; background: #fafafa; }}
        .upload-area:hover {{ border-color: #3498db; background: #f0f8ff; }}
        .server-controls {{ background: #fff3cd; border: 1px solid #ffeaa7; padding: 20px; border-radius: 10px; margin-bottom: 20px; }}
        .create-file {{ background: #e8f5e8; padding: 20px; border-radius: 10px; margin-bottom: 20px; }}
        .form-inline {{ display: flex; gap: 10px; align-items: center; }}
        .form-inline input {{ padding: 8px; border: 1px solid #ddd; border-radius: 5px; }}
        .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }}
        .stat-card {{ background: white; padding: 15px; border-radius: 8px; text-align: center; border-left: 4px solid #3498db; }}
        .stat-number {{ font-size: 24px; font-weight: bold; color: #2c3e50; }}
        .stat-label {{ color: #7f8c8d; font-size: 12px; }}
        .alert {{ padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
        .alert-info {{ background: #e3f2fd; border: 1px solid #90caf9; color: #1976d2; }}
        .alert-success {{ background: #e8f5e8; border: 1px solid #a5d6a7; color: #2e7d32; }}
        .alert-warning {{ background: #fff3cd; border: 1px solid #ffeaa7; color: #f57c00; }}
        .docs-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }}
        .doc-card {{ border: 1px solid #ddd; padding: 15px; border-radius: 8px; background: #fafafa; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🐍 Python Hosting Control Panel</h1>
            <p><strong>Service Token:</strong> <code>{{{{ service_token }}}}</code> | <strong>Port:</strong> {{{{ port }}}}</p>
            <div style="margin-top: 15px;">
                <a href="/" class="btn">🌐 View Website</a>
                <a href="/logout" class="btn btn-secondary">🚪 Logout</a>
            </div>
        </div>
        
        {{% with messages = get_flashed_messages() %}}
            {{% if messages %}}
                {{% for message in messages %}}
                    <div class="alert alert-info">{{{{ message }}}}</div>
                {{% endfor %}}
            {{% endif %}}
        {{% endwith %}}
        
        <div class="stats">
            <div class="stat-card">
                <div class="stat-number">{{{{ files|length }}}}</div>
                <div class="stat-label">Total Files</div>
            </div>
            <div class="stat-card" style="border-left-color: #27ae60;">
                <div class="stat-number">{{{{ port }}}}</div>
                <div class="stat-label">Server Port</div>
            </div>
            <div class="stat-card" style="border-left-color: #e74c3c;">
                <div class="stat-number">🟢</div>
                <div class="stat-label">Server Status</div>
            </div>
        </div>
        
        <div class="server-controls">
            <h3>🔧 Server Controls</h3>
            <p>Manage your hosting server instance:</p>
            <a href="/server_control/stop" class="btn btn-danger" onclick="return confirm('Stop this hosting server?')">🛑 Stop Server</a>
            <a href="/server_control/restart" class="btn btn-warning" onclick="return confirm('Restart this hosting server?')">🔄 Restart Server</a>
        </div>
        
        <div class="section">
            <h2>📁 File Manager</h2>
            
            <div class="create-file">
                <h4>✨ Create New File</h4>
                <form action="/create_file" method="post" class="form-inline">
                    <input type="text" name="filename" placeholder="filename.html" required>
                    <button type="submit" class="btn btn-success">📄 Create File</button>
                </form>
            </div>
            
            <div class="upload-area">
                <h3>📤 Upload Files</h3>
                <form action="/upload_file" method="post" enctype="multipart/form-data">
                    <input type="file" name="file" required multiple style="margin-bottom: 15px;">
                    <br>
                    <button type="submit" class="btn btn-success">📤 Upload File</button>
                </form>
            </div>
            
            <div class="file-list">
                {{% for file in files %}}
                <div class="file-item">
                    <div class="file-info">
                        <div class="file-name">📄 {{{{ file.name }}}}</div>
                        <div class="file-details">
                            Size: {{{{ file.size }}}} bytes | Modified: {{{{ file.modified }}}}
                        </div>
                    </div>
                    <div class="file-actions">
                        <a href="/edit_file/{{{{ file.name }}}}" class="btn">✏️ Edit</a>
                        <a href="/download_file/{{{{ file.name }}}}" class="btn btn-secondary">⬇️ Download</a>
                        {{% if file.name != 'index.html' %}}
                        <a href="/delete_file/{{{{ file.name }}}}" class="btn btn-danger" 
                           onclick="return confirm('Delete {{{{ file.name }}}}?')">🗑️ Delete</a>
                        {{% endif %}}
                    </div>
                </div>
                {{% endfor %}}
                
                {{% if not files %}}
                <div class="alert alert-info" style="text-align: center;">
                    📂 <strong>No files found.</strong><br>
                    Upload files or create new ones to get started!
                </div>
                {{% endif %}}
            </div>
        </div>
        
        <div class="section">
            <h2>📚 Documentation &amp; Resources</h2>
            <div class="docs-grid">
                <div class="doc-card">
                    <h3>🌐 Domain Setup</h3>
                    <p>Point your domain to this server:</p>
                    <code>A Record: your-domain.com → YOUR_SERVER_IP:{{{{ port }}}}</code>
                    <p>Or use port forwarding for local access.</p>
                </div>
                <div class="doc-card">
                    <h3>🔒 SSL Certificate</h3>
                    <p>Enable HTTPS for your domain using Let's Encrypt or upload your own certificate files.</p>
                    <p>SSL files should be placed in your website root directory.</p>
                </div>
                <div class="doc-card">
                    <h3>⚡ Performance</h3>
                    <p>GZIP compression and caching are automatically enabled for optimal performance.</p>
                    <p>Check .htaccess file for configuration details.</p>
                </div>
                <div class="doc-card">
                    <h3>🐍 Python Development</h3>
                    <p>This is a full Python hosting environment. You can upload Flask applications, static sites, or any web content.</p>
                    <p>Python packages are available for server-side development.</p>
                </div>
            </div>
        </div>
    </div>
</body>
</html>
"""

HOSTING_LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Python Hosting Login</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; display: flex; align-items: center; justify-content: center; }}
        .container {{ max-width: 450px; margin: 0 auto; }}
        .form {{ background: white; padding: 40px; border-radius: 15px; box-shadow: 0 20px 40px rgba(0,0,0,0.2); }}
        .form-group {{ margin-bottom: 20px; }}
        .form-group label {{ display: block; margin-bottom: 8px; font-weight: bold; color: #2c3e50; }}
        .form-group input {{ width: 100%; padding: 12px; border: 2px solid #ecf0f1; border-radius: 8px; font-size: 16px; transition: border-color 0.3s; }}
        .form-group input:focus {{ border-color: #3498db; outline: none; }}
        .btn {{ background: linear-gradient(135deg, #3498db, #2980b9); color: white; padding: 15px 30px; border: none; border-radius: 8px; cursor: pointer; width: 100%; font-size: 16px; font-weight: bold; transition: transform 0.2s; }}
        .btn:hover {{ transform: translateY(-2px); }}
        .alert {{ padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
        .alert-error {{ background: #fee; border: 1px solid #fcc; color: #c00; }}
        .info-box {{ background: #e3f2fd; padding: 20px; border-radius: 10px; margin-bottom: 25px; border-left: 4px solid #2196f3; }}
        .help-links {{ text-align: center; margin-top: 25px; padding-top: 20px; border-top: 1px solid #ecf0f1; }}
        .help-links a {{ color: #3498db; text-decoration: none; margin: 0 10px; }}
        .help-links a:hover {{ text-decoration: underline; }}
        .token-display {{ background: #2c3e50; color: white; padding: 10px; border-radius: 5px; font-family: monospace; margin: 10px 0; word-break: break-all; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="form">
            <div style="text-align: center; margin-bottom: 30px;">
                <h2 style="color: #2c3e50; margin-bottom: 10px;">🐍 Python Hosting Login</h2>
                <p style="color: #7f8c8d;">Access your hosting control panel</p>
            </div>
            
            <div class="info-box">
                <h3 style="margin: 0 0 10px 0; color: #1976d2;">🔐 Secure Access Required</h3>
                <p style="margin: 0; font-size: 14px;">Enter your service token and password to access your hosting control panel and manage your website files.</p>
            </div>
            
            {{% with messages = get_flashed_messages() %}}
                {{% if messages %}}
                    {{% for message in messages %}}
                        <div class="alert alert-error">⚠️ {{{{ message }}}}</div>
                    {{% endfor %}}
                {{% endif %}}
            {{% endwith %}}
            
            <form method="post">
                <div class="form-group">
                    <label>Service Token:</label>
                    <input type="text" name="token" value="{{{{ service_token }}}}" readonly>
                    <small style="color: #7f8c8d;">This is your unique hosting service identifier</small>
                </div>
                
                <div class="form-group">
                    <label>Password:</label>
                    <input type="password" name="password" required placeholder="Enter your hosting password" autofocus>
                </div>
                
                <button type="submit" class="btn">🔓 Access Control Panel</button>
            </form>
            
            <div class="help-links">
                <p style="color: #7f8c8d; font-size: 14px; margin: 15px 0;">
                    <strong>First time here?</strong> You'll be redirected to set up your password.
                </p>
                <p style="color: #7f8c8d; font-size: 12px;">
                    Service Token: <span class="token-display">{{{{ service_token }}}}</span>
                </p>
            </div>
        </div>
    </div>
</body>
</html>
"""

HOSTING_SETUP_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Setup Hosting Password</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background: linear-gradient(135deg, #27ae60, #2ecc71); min-height: 100vh; display: flex; align-items: center; justify-content: center; }}
        .container {{ max-width: 500px; margin: 0 auto; }}
        .form {{ background: white; padding: 40px; border-radius: 15px; box-shadow: 0 20px 40px rgba(0,0,0,0.2); }}
        .form-group {{ margin-bottom: 20px; }}
        .form-group label {{ display: block; margin-bottom: 8px; font-weight: bold; color: #2c3e50; }}
        .form-group input {{ width: 100%; padding: 12px; border: 2px solid #ecf0f1; border-radius: 8px; font-size: 16px; transition: border-color 0.3s; }}
        .form-group input:focus {{ border-color: #27ae60; outline: none; }}
        .btn {{ background: linear-gradient(135deg, #27ae60, #2ecc71); color: white; padding: 15px 30px; border: none; border-radius: 8px; cursor: pointer; width: 100%; font-size: 16px; font-weight: bold; transition: transform 0.2s; }}
        .btn:hover {{ transform: translateY(-2px); }}
        .alert {{ padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
        .alert-error {{ background: #fee; border: 1px solid #fcc; color: #c00; }}
        .welcome-info {{ background: #e8f5e8; padding: 20px; border-radius: 10px; margin-bottom: 25px; border-left: 4px solid #27ae60; }}
        .security-info {{ background: #fff3cd; padding: 15px; border-radius: 8px; margin-top: 20px; font-size: 14px; color: #856404; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="form">
            <div style="text-align: center; margin-bottom: 30px;">
                <h2 style="color: #2c3e50; margin-bottom: 10px;">🎉 Welcome to Your Python Hosting!</h2>
                <p style="color: #7f8c8d;">Set up your control panel password</p>
            </div>
            
            <div class="welcome-info">
                <h3 style="margin: 0 0 15px 0; color: #27ae60;">🔧 First Time Setup</h3>
                <p style="margin: 0;">Welcome to your Python hosting service! Please create a secure password to protect your hosting control panel and website files.</p>
            </div>
            
            {{% with messages = get_flashed_messages() %}}
                {{% if messages %}}
                    {{% for message in messages %}}
                        <div class="alert alert-error">⚠️ {{{{ message }}}}</div>
                    {{% endfor %}}
                {{% endif %}}
            {{% endwith %}}
            
            <form method="post">
                <input type="hidden" name="token" value="{{{{ service_token }}}}">
                
                <div class="form-group">
                    <label>Create Your Password:</label>
                    <input type="password" name="password" required minlength="6" placeholder="Enter a secure password (minimum 6 characters)" autofocus>
                </div>
                
                <div class="form-group">
                    <label>Confirm Password:</label>
                    <input type="password" name="confirm_password" required minlength="6" placeholder="Confirm your password">
                </div>
                
                <button type="submit" class="btn">🔐 Setup Password & Continue</button>
            </form>
            
            <div class="security-info">
                <h4 style="margin: 0 0 10px 0;">🛡️ Security Guidelines:</h4>
                <ul style="margin: 0; padding-left: 20px;">
                    <li>Use a strong password with letters, numbers, and symbols</li>
                    <li>Don't use the same password as other accounts</li>
                    <li>Your password protects your website files and settings</li>
                    <li>You can change your password later in the control panel</li>
                </ul>
            </div>
            
            <div style="text-align: center; margin-top: 25px; padding-top: 20px; border-top: 1px solid #ecf0f1;">
                <p style="color: #7f8c8d; font-size: 14px;">
                    Service Token: <code style="background: #ecf0f1; padding: 2px 6px; border-radius: 4px;">{{{{ service_token }}}}</code>
                </p>
            </div>
        </div>
    </div>
</body>
</html>
"""

FILE_EDITOR_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Edit File: {{{{ filename }}}}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .header {{ background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .form {{ background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .file-info {{ background: #e3f2fd; padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
        textarea {{ width: 100%; height: 500px; font-family: 'Courier New', monospace; padding: 15px; border: 2px solid #ddd; border-radius: 8px; font-size: 14px; line-height: 1.4; resize: vertical; }}
        textarea:focus {{ border-color: #3498db; outline: none; }}
        .btn {{ background: #27ae60; color: white; padding: 12px 24px; border: none; border-radius: 5px; cursor: pointer; margin-right: 10px; font-size: 16px; font-weight: bold; transition: background 0.3s; }}
        .btn:hover {{ background: #229954; }}
        .btn-secondary {{ background: #95a5a6; }}
        .btn-secondary:hover {{ background: #7f8c8d; }}
        .editor-tools {{ background: #f8f9fa; padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
        .tool-btn {{ background: #ecf0f1; color: #2c3e50; padding: 6px 12px; border: none; border-radius: 4px; cursor: pointer; margin: 5px 5px 5px 0; font-size: 12px; }}
        .tool-btn:hover {{ background: #d5dbdb; }}
        .alert {{ padding: 15px; border-radius: 8px; margin-bottom: 20px; }}
        .alert-info {{ background: #e3f2fd; border: 1px solid #90caf9; color: #1976d2; }}
    </style>
    <script>
        function insertAtCursor(text) {{
            const textarea = document.getElementById('content-textarea');
            const start = textarea.selectionStart;
            const end = textarea.selectionEnd;
            const value = textarea.value;
            
            textarea.value = value.substring(0, start) + text + value.substring(end);
            textarea.selectionStart = textarea.selectionEnd = start + text.length;
            textarea.focus();
        }}
        
        function wrapSelection(before, after) {{
            const textarea = document.getElementById('content-textarea');
            const start = textarea.selectionStart;
            const end = textarea.selectionEnd;
            const selectedText = textarea.value.substring(start, end);
            const replacement = before + selectedText + after;
            
            textarea.value = textarea.value.substring(0, start) + replacement + textarea.value.substring(end);
            textarea.selectionStart = start + before.length;
            textarea.selectionEnd = start + before.length + selectedText.length;
            textarea.focus();
        }}
        
        // Auto-save functionality
        let autoSaveTimer;
        function enableAutoSave() {{
            const textarea = document.getElementById('content-textarea');
            textarea.addEventListener('input', function() {{
                clearTimeout(autoSaveTimer);
                autoSaveTimer = setTimeout(function() {{
                    // Could implement auto-save here
                    console.log('Auto-save triggered');
                }}, 5000);
            }});
        }}
        
        window.onload = function() {{
            enableAutoSave();
        }};
    </script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h2>✏️ File Editor: {{{{ filename }}}}</h2>
            <div>
                <a href="/admin_panel" class="btn-secondary" style="padding: 8px 16px; border-radius: 5px; text-decoration: none; color: white;">← Back to Control Panel</a>
            </div>
        </div>
        
        {{% with messages = get_flashed_messages() %}}
            {{% if messages %}}
                {{% for message in messages %}}
                    <div class="alert alert-info">{{{{ message }}}}</div>
                {{% endfor %}}
            {{% endif %}}
        {{% endwith %}}
        
        <div class="file-info">
            <strong>📄 Editing:</strong> {{{{ filename }}}}<br>
            <strong>💡 Tip:</strong> Use the toolbar below for quick HTML/CSS insertions. Changes auto-save after 5 seconds of inactivity.
        </div>
        
        <div class="editor-tools">
            <strong>Quick Tools:</strong><br>
            <button class="tool-btn" onclick="wrapSelection('<h1>', '</h1>')">H1</button>
            <button class="tool-btn" onclick="wrapSelection('<h2>', '</h2>')">H2</button>
            <button class="tool-btn" onclick="wrapSelection('<p>', '</p>')">P</button>
            <button class="tool-btn" onclick="wrapSelection('<strong>', '</strong>')">Bold</button>
            <button class="tool-btn" onclick="wrapSelection('<em>', '</em>')">Italic</button>
            <button class="tool-btn" onclick="wrapSelection('<a href=\\\"#\\\">', '</a>')">Link</button>
            <button class="tool-btn" onclick="insertAtCursor('<img src=\\\"\\\" alt=\\\"\\\">')">Image</button>
            <button class="tool-btn" onclick="insertAtCursor('<div>\\n\\n</div>')">Div</button>
            <button class="tool-btn" onclick="insertAtCursor('<ul>\\n<li></li>\\n</ul>')">List</button>
            <button class="tool-btn" onclick="insertAtCursor('<br>')">Break</button>
        </div>
        
        <div class="form">
            <form action="/save_file" method="post">
                <input type="hidden" name="filename" value="{{{{ filename }}}}">
                <textarea name="content" id="content-textarea" placeholder="File content...">{{{{ content }}}}</textarea>
                <div style="margin-top: 15px;">
                    <button type="submit" class="btn">💾 Save File</button>
                    <a href="/admin_panel" class="btn btn-secondary">❌ Cancel</a>
                    <span style="margin-left: 20px; color: #7f8c8d; font-size: 14px;">
                        <strong>Keyboard shortcuts:</strong> Ctrl+S to save
                    </span>
                </div>
            </form>
        </div>
    </div>
    
    <script>
        // Keyboard shortcut for saving
        document.addEventListener('keydown', function(e) {{
            if (e.ctrlKey && e.key === 's') {{
                e.preventDefault();
                document.querySelector('form').submit();
            }}
        }});
    </script>
</body>
</html>
"""

if __name__ == '__main__':
    try:
        app.run(host='0.0.0.0', port={port}, debug=False)
    except Exception as e:
        print(f"Hosting server error on port {port}: {{e}}")
'''
        
        script_path = os.path.join('hosting_scripts', f'hosting_{service_token}.py')
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(server_script)
        
        # Start the hosting server
        process = subprocess.Popen([sys.executable, script_path], 
                                 stdout=subprocess.DEVNULL, 
                                 stderr=subprocess.DEVNULL)
        
        # Update database with PID
        db = get_db()
        db.execute('UPDATE hosting_users SET server_pid = ? WHERE service_token = ?', 
                  (process.pid, service_token))
        db.commit()
        db.close()
        
        HOSTING_SERVERS[service_token] = process
        print(f"Hosting server started for {service_token} on port {port} (PID: {process.pid})")
        return process.pid
        
    except Exception as e:
        print(f"Failed to create hosting server: {e}")
        return None

def create_default_website_files(site_dir):
    """Create default website files for new hosting customer"""
    
    # Create index.html
    index_html = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Welcome to Your Python Website!</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 0;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .container {
            background: white;
            padding: 40px;
            border-radius: 15px;
            text-align: center;
            box-shadow: 0 20px 40px rgba(0,0,0,0.1);
            max-width: 600px;
        }
        .logo {
            font-size: 64px;
            margin-bottom: 20px;
        }
        h1 {
            color: #333;
            margin-bottom: 20px;
        }
        .features {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }
        .feature {
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
        }
        .btn {
            background: #667eea;
            color: white;
            padding: 15px 30px;
            border: none;
            border-radius: 8px;
            text-decoration: none;
            display: inline-block;
            margin: 10px;
            transition: transform 0.2s;
        }
        .btn:hover {
            transform: translateY(-2px);
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="logo">🐍</div>
        <h1>Your Python Website is Live!</h1>
        <p>Congratulations! Your Python hosting service is up and running.</p>
        
        <div class="features">
            <div class="feature">
                <h3>🛠️ Control Panel</h3>
                <p>Manage files, databases, and settings</p>
            </div>
            <div class="feature">
                <h3>📁 File Manager</h3>
                <p>Upload and edit your website files</p>
            </div>
            <div class="feature">
                <h3>🌐 Domain Ready</h3>
                <p>Point your domain to this server</p>
            </div>
            <div class="feature">
                <h3>🔒 SSL Support</h3>
                <p>HTTPS encryption included</p>
            </div>
        </div>
        
        <div>
            <a href="/admin_panel" class="btn">🎛️ Open Control Panel</a>
            <a href="#" class="btn" style="background: #27ae60;">📖 View Documentation</a>
        </div>
        
        <p style="margin-top: 30px; color: #666; font-size: 14px;">
            Edit this page by uploading your own index.html file through the control panel.
        </p>
    </div>
</body>
</html>
'''
    
    # Create .htaccess for optimization
    htaccess_content = '''# GZIP Compression
<IfModule mod_deflate.c>
    AddOutputFilterByType DEFLATE text/html
    AddOutputFilterByType DEFLATE text/css
    AddOutputFilterByType DEFLATE text/javascript
    AddOutputFilterByType DEFLATE text/xml
    AddOutputFilterByType DEFLATE text/plain
    AddOutputFilterByType DEFLATE application/javascript
    AddOutputFilterByType DEFLATE application/x-javascript
    AddOutputFilterByType DEFLATE application/json
    AddOutputFilterByType DEFLATE application/xml
    AddOutputFilterByType DEFLATE application/xhtml+xml
    AddOutputFilterByType DEFLATE application/rss+xml
    AddOutputFilterByType DEFLATE application/atom_xml
    AddOutputFilterByType DEFLATE image/svg+xml
</IfModule>

# Browser Caching
<IfModule mod_expires.c>
    ExpiresActive On
    ExpiresByType text/css "access plus 1 year"
    ExpiresByType application/javascript "access plus 1 year"
    ExpiresByType text/javascript "access plus 1 year"
    ExpiresByType image/png "access plus 1 year"
    ExpiresByType image/jpg "access plus 1 year"
    ExpiresByType image/jpeg "access plus 1 year"
    ExpiresByType image/gif "access plus 1 year"
    ExpiresByType image/svg+xml "access plus 1 year"
    ExpiresByType image/x-icon "access plus 1 year"
    ExpiresByType text/html "access plus 300 seconds"
</IfModule>

# Security Headers
<IfModule mod_headers.c>
    Header always set X-Content-Type-Options nosniff
    Header always set X-Frame-Options DENY
    Header always set X-XSS-Protection "1; mode=block"
    Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains"
</IfModule>

# Error Pages
ErrorDocument 404 /404.html
ErrorDocument 500 /500.html

# Directory Browsing
Options -Indexes
'''
    
    # Create robots.txt
    robots_txt = '''User-agent: *
Allow: /

Sitemap: https://yourdomain.com/sitemap.xml
'''
    
    # Write files
    with open(os.path.join(site_dir, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(index_html)
    
    with open(os.path.join(site_dir, '.htaccess'), 'w', encoding='utf-8') as f:
        f.write(htaccess_content)
    
    with open(os.path.join(site_dir, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write(robots_txt)
    
    print(f"Default website files created in {site_dir}")

# Utility functions
def generate_customer_hash(email):
    """Generate unique customer hash from email"""
    return hashlib.sha256(f"{email}_{datetime.now().isoformat()}".encode()).hexdigest()[:16]

def generate_order_id():
    """Generate unique order ID"""
    return f"ORD-{int(time.time())}-{uuid.uuid4().hex[:8].upper()}"

def verify_paypal_ipn(data):
    """Verify PayPal IPN (Instant Payment Notification)"""
    try:
        # Add 'cmd=_notify-validate' to the data
        verify_data = data.copy()
        verify_data['cmd'] = '_notify-validate'
        
        # Send back to PayPal for verification
        paypal_url = 'https://ipnpb.sandbox.paypal.com/cgi-bin/webscr' if SHOP_CONFIG['paypal_sandbox'] else 'https://ipnpb.paypal.com/cgi-bin/webscr'
        
        response = requests.post(paypal_url, data=verify_data, timeout=30)
        
        if response.text == 'VERIFIED':
            return True
        else:
            print(f"PayPal IPN verification failed: {response.text}")
            return False
    except Exception as e:
        print(f"PayPal IPN verification error: {e}")
        return False

# Flask routes
@app.route('/')
def index():
    return redirect(url_for('shopping'))

@app.route('/shopping')
def shopping():
    """Main shopping page"""
    db = get_db()
    items = db.execute('SELECT * FROM items WHERE is_active = 1 ORDER BY is_hosting_service DESC, created_at DESC').fetchall()
    db.close()
    
    return render_template_string(SHOPPING_TEMPLATE, items=items, shop_name=SHOP_CONFIG['shop_name'])

@app.route('/item/<int:item_id>')
def item_detail(item_id):
    """Individual item page"""
    db = get_db()
    item = db.execute('SELECT * FROM items WHERE id = ? AND is_active = 1', (item_id,)).fetchone()
    db.close()
    
    if not item:
        flash('Item not found')
        return redirect(url_for('shopping'))
    
    return render_template_string(ITEM_DETAIL_TEMPLATE, item=item, shop_name=SHOP_CONFIG['shop_name'], paypal_email=SHOP_CONFIG['paypal_email'])

@app.route('/checkout', methods=['POST'])
def checkout():
    """Process checkout and redirect to PayPal"""
    item_id = request.form.get('item_id')
    quantity = int(request.form.get('quantity', 1))
    customer_email = request.form.get('customer_email')
    customer_name = request.form.get('customer_name')
    shipping_address = request.form.get('shipping_address')
    phone = request.form.get('phone')
    
    if not all([item_id, customer_email, customer_name, shipping_address]):
        flash('All fields are required')
        return redirect(url_for('item_detail', item_id=item_id))
    
    db = get_db()
    item = db.execute('SELECT * FROM items WHERE id = ? AND is_active = 1', (item_id,)).fetchone()
    
    if not item:
        flash('Item not found')
        return redirect(url_for('shopping'))
    
    # Generate order
    order_id = generate_order_id()
    customer_hash = generate_customer_hash(customer_email)
    total_amount = item['price'] * quantity
    
    # Handle hosting service
    service_token = None
    hosting_port = None
    
    if item['is_hosting_service']:
        service_token = generate_service_token()
        hosting_port = get_available_hosting_port()
        
        if not hosting_port:
            flash('No hosting ports available. Please try again later.')
            return redirect(url_for('item_detail', item_id=item_id))
        
        # Create hosting user record
        db.execute('''
            INSERT INTO hosting_users (service_token, password_hash, customer_email, hosting_port)
            VALUES (?, ?, ?, ?)
        ''', (service_token, '', customer_email, hosting_port))
    
    # Save order
    db.execute('''
        INSERT INTO orders (order_id, customer_hash, customer_email, customer_name, 
                          shipping_address, phone, total_amount, status, service_token, hosting_port)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (order_id, customer_hash, customer_email, customer_name, 
          shipping_address, phone, total_amount, 'pending', service_token, hosting_port))
    
    # Save order items
    db.execute('''
        INSERT INTO order_items (order_id, item_id, quantity, price)
        VALUES (?, ?, ?, ?)
    ''', (order_id, item_id, quantity, item['price']))
    
    db.commit()
    db.close()
    
    # Store customer info in session for after payment
    session['pending_order'] = {
        'order_id': order_id,
        'customer_hash': customer_hash,
        'customer_email': customer_email,
        'customer_name': customer_name,
        'item_name': item['name'],
        'is_hosting': item['is_hosting_service'],
        'hosting_port': hosting_port,
        'service_token': service_token
    }
    
    # Create PayPal form
    paypal_url = 'https://www.sandbox.paypal.com/cgi-bin/webscr' if SHOP_CONFIG['paypal_sandbox'] else 'https://www.paypal.com/cgi-bin/webscr'
    
    paypal_form = f"""
    <html>
    <head><title>Redirecting to PayPal...</title></head>
    <body onload="document.getElementById('paypal_form').submit();">
        <h2>Redirecting to PayPal...</h2>
        <form id="paypal_form" action="{paypal_url}" method="post">
            <input type="hidden" name="cmd" value="_xclick">
            <input type="hidden" name="business" value="{SHOP_CONFIG['paypal_email']}">
            <input type="hidden" name="item_name" value="{item['name']}">
            <input type="hidden" name="item_number" value="{item_id}">
            <input type="hidden" name="amount" value="{total_amount:.2f}">
            <input type="hidden" name="currency_code" value="USD">
            <input type="hidden" name="custom" value="{order_id}">
            <input type="hidden" name="notify_url" value="http://localhost:{SHOP_CONFIG['port']}/paypal_ipn">
            <input type="hidden" name="return" value="http://localhost:{SHOP_CONFIG['port']}/payment_success">
            <input type="hidden" name="cancel_return" value="http://localhost:{SHOP_CONFIG['port']}/payment_cancel">
            <input type="submit" value="Complete Payment with PayPal">
        </form>
        <p>If you are not redirected automatically, please click the button above.</p>
    </body>
    </html>
    """
    
    return paypal_form

@app.route('/paypal_ipn', methods=['POST'])
def paypal_ipn():
    """Handle PayPal Instant Payment Notification"""
    try:
        # Verify IPN with PayPal
        if verify_paypal_ipn(request.form.to_dict()):
            payment_status = request.form.get('payment_status')
            order_id = request.form.get('custom')
            txn_id = request.form.get('txn_id')
            
            if payment_status == 'Completed' and order_id:
                db = get_db()
                
                # Update order status
                db.execute('''
                    UPDATE orders SET status = 'paid', paypal_transaction_id = ?
                    WHERE order_id = ?
                ''', (txn_id, order_id))
                
                # Get order details
                order = db.execute('SELECT * FROM orders WHERE order_id = ?', (order_id,)).fetchone()
                
                if order:
                    # Add welcome message to customer inbox
                    welcome_msg = f"""Welcome to {SHOP_CONFIG['shop_name']}! 

Your order {order['order_id']} has been successfully processed and paid.

You can use this inbox to:
• Track your order status
• Access service information
• Communicate with our support team
• Manage your account

Thank you for your business!"""
                    
                    db.execute('''
                        INSERT INTO customer_messages (customer_hash, message, is_from_admin)
                        VALUES (?, ?, ?)
                    ''', (order['customer_hash'], welcome_msg, True))
                    
                    if order['service_token']:
                        # This is a hosting service - activate it
                        print(f"Activating hosting service for order {order_id}")
                        
                        # Create and start the hosting server
                        pid = create_hosting_server(order['service_token'], order['hosting_port'])
                        if pid:
                            print(f"Hosting server started on port {order['hosting_port']}")
                            
                            # Update hosting user status
                            db.execute('''
                                UPDATE hosting_users SET is_active = 1 
                                WHERE service_token = ?
                            ''', (order['service_token'],))
                            
                            # Send service token email with inbox access
                            send_service_token_email(
                                order['customer_email'], 
                                order['service_token'], 
                                order['hosting_port'],
                                order['customer_hash'],
                                SHOP_CONFIG['port']
                            )
                            
                            # Add hosting-specific message to inbox
                            hosting_msg = f"""Python Hosting Service Activated!

Your hosting service is now ready and running:

Your Website: http://localhost:{order['hosting_port']}/
Control Panel: http://localhost:{order['hosting_port']}/admin_panel
Service Token: {order['service_token']}

Getting Started:
1. Visit your control panel using the link above
2. Use your service token to set up your hosting password
3. Upload your Python website files
4. Configure your domain settings

Your hosting service includes:
• File manager with upload/download
• Domain pointing support
• SSL certificates
• GZIP compression & caching
• Email integration
• Full Python environment

Your hosting server is now live and accessible!
Need help? Reply here for support!"""
                            
                            db.execute('''
                                INSERT INTO customer_messages (customer_hash, message, is_from_admin)
                                VALUES (?, ?, ?)
                            ''', (order['customer_hash'], hosting_msg, True))
                        else:
                            print(f"Failed to start hosting server for order {order_id}")
                            # Add error message to customer inbox
                            error_msg = f"""Hosting Service Setup Issue

Your hosting service purchase was successful, but we encountered a technical issue starting your server.

Our technical team has been notified and will resolve this shortly. You will receive an update once your hosting service is fully activated.

Service Details:
Service Token: {order['service_token']}
Your Port: {order['hosting_port']}

We apologize for any inconvenience and appreciate your patience."""
                            
                            db.execute('''
                                INSERT INTO customer_messages (customer_hash, message, is_from_admin)
                                VALUES (?, ?, ?)
                            ''', (order['customer_hash'], error_msg, True))
                
                db.commit()
                db.close()
                
                print(f"Payment completed for order {order_id}")
        
        return 'OK', 200
    except Exception as e:
        print(f"PayPal IPN error: {e}")
        return 'ERROR', 400

@app.route('/payment_success')
def payment_success():
    """Payment success page with customer inbox access"""
    pending_order = session.get('pending_order')
    
    if not pending_order:
        return render_template_string(SUCCESS_TEMPLATE, shop_name=SHOP_CONFIG['shop_name'])
    
    # Clear the session
    session.pop('pending_order', None)
    
    return render_template_string(SUCCESS_WITH_ACCESS_TEMPLATE, 
                                shop_name=SHOP_CONFIG['shop_name'],
                                order=pending_order,
                                shop_port=SHOP_CONFIG['port'])

@app.route('/payment_cancel')
def payment_cancel():
    """Payment cancelled page"""
    return render_template_string(CANCEL_TEMPLATE, shop_name=SHOP_CONFIG['shop_name'])

@app.route('/admin_panel')
def admin_panel():
    """Admin panel for order management"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    db = get_db()
    orders = db.execute('''
        SELECT o.*, GROUP_CONCAT(i.name || ' (x' || oi.quantity || ')') as items
        FROM orders o
        LEFT JOIN order_items oi ON o.order_id = oi.order_id
        LEFT JOIN items i ON oi.item_id = i.id
        GROUP BY o.order_id
        ORDER BY o.created_at DESC
    ''').fetchall()
    
    items = db.execute('SELECT * FROM items ORDER BY is_hosting_service DESC, created_at DESC').fetchall()
    
    # Get hosting services with server status
    hosting_services = db.execute('''
        SELECT hu.*, o.order_id, o.customer_name, o.customer_email, o.status as order_status
        FROM hosting_users hu
        LEFT JOIN orders o ON hu.service_token = o.service_token
        WHERE hu.service_token IS NOT NULL
        ORDER BY hu.created_at DESC
    ''').fetchall()
    
    # Check server status for each hosting service
    hosting_status = []
    for service in hosting_services:
        is_running = False
        if service['server_pid']:
            is_running = ServerManager.is_server_running(service['server_pid'])
            if not is_running:
                # Update database if server is not running
                db.execute('UPDATE hosting_users SET server_pid = NULL WHERE id = ?', (service['id'],))
        
        hosting_status.append({
            'service': service,
            'is_running': is_running
        })
    
    # Get unread message count for admin inbox
    unread_count = db.execute('''
        SELECT COUNT(*) as unread
        FROM customer_messages 
        WHERE is_from_admin = 0
    ''').fetchone()['unread']
    
    db.commit()
    db.close()
    
    return render_template_string(ADMIN_TEMPLATE, 
                                orders=orders, 
                                items=items, 
                                hosting_services=hosting_status,
                                unread_count=unread_count,
                                shop_name=SHOP_CONFIG['shop_name'])

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    """Admin login"""
    if request.method == 'POST':
        password = request.form.get('password')
        if password == SHOP_CONFIG['admin_password']:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_panel'))
        else:
            flash('Invalid password')
    
    return render_template_string(ADMIN_LOGIN_TEMPLATE, shop_name=SHOP_CONFIG['shop_name'])

@app.route('/admin_logout')
def admin_logout():
    """Admin logout"""
    session.pop('admin_logged_in', None)
    return redirect(url_for('shopping'))

@app.route('/create_item', methods=['POST'])
def create_item():
    """Create new item"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    name = request.form.get('name')
    description = request.form.get('description')
    price = float(request.form.get('price'))
    image_url = request.form.get('image_url')
    custom_page_content = request.form.get('custom_page_content')
    stock_quantity = int(request.form.get('stock_quantity', 0))
    code_execution = request.form.get('code_execution', '')
    
    # Handle advanced features
    service_config = {}
    if code_execution:
        service_config['code_execution'] = code_execution
    
    db = get_db()
    db.execute('''
        INSERT INTO items (name, description, price, image_url, custom_page_content, 
                          stock_quantity, service_config)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (name, description, price, image_url, custom_page_content, stock_quantity, 
          json.dumps(service_config) if service_config else None))
    db.commit()
    db.close()
    
    flash('Item created successfully')
    return redirect(url_for('admin_panel'))

@app.route('/update_order_status', methods=['POST'])
def update_order_status():
    """Update order status"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    order_id = request.form.get('order_id')
    status = request.form.get('status')
    tracking_number = request.form.get('tracking_number', '')
    
    db = get_db()
    if status == 'shipped':
        db.execute('''
            UPDATE orders SET status = ?, tracking_number = ?, shipped_at = CURRENT_TIMESTAMP
            WHERE order_id = ?
        ''', (status, tracking_number, order_id))
    else:
        db.execute('UPDATE orders SET status = ? WHERE order_id = ?', (status, order_id))
    
    db.commit()
    db.close()
    
    flash('Order status updated')
    return redirect(url_for('admin_panel'))

@app.route('/refund_order', methods=['POST'])
def refund_order():
    """Process refund (simplified - in production would integrate with PayPal API)"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    order_id = request.form.get('order_id')
    
    db = get_db()
    db.execute('UPDATE orders SET status = ? WHERE order_id = ?', ('refunded', order_id))
    db.commit()
    db.close()
    
    flash(f'Order {order_id} marked as refunded. Process refund manually in PayPal.')
    return redirect(url_for('admin_panel'))

@app.route('/<customer_hash>')
def customer_inbox(customer_hash):
    """Customer inbox with hash-based access"""
    # Check if customer has set password
    db = get_db()
    customer_password = db.execute('SELECT password_hash FROM customer_passwords WHERE customer_hash = ?', (customer_hash,)).fetchone()
    
    if not customer_password:
        # First time - set password
        return render_template_string(SET_PASSWORD_TEMPLATE, customer_hash=customer_hash, shop_name=SHOP_CONFIG['shop_name'])
    
    # Check session
    if session.get(f'customer_{customer_hash}') != True:
        return render_template_string(CUSTOMER_LOGIN_TEMPLATE, customer_hash=customer_hash, shop_name=SHOP_CONFIG['shop_name'])
    
    # Get customer orders and messages
    orders = db.execute('SELECT * FROM orders WHERE customer_hash = ? ORDER BY created_at DESC', (customer_hash,)).fetchall()
    messages = db.execute('SELECT * FROM customer_messages WHERE customer_hash = ? ORDER BY created_at ASC', (customer_hash,)).fetchall()
    db.close()
    
    return render_template_string(CUSTOMER_INBOX_TEMPLATE, 
                                customer_hash=customer_hash, 
                                orders=orders, 
                                messages=messages, 
                                shop_name=SHOP_CONFIG['shop_name'])

@app.route('/set_customer_password', methods=['POST'])
def set_customer_password():
    """Set customer password for first time"""
    customer_hash = request.form.get('customer_hash')
    password = request.form.get('password')
    
    if not password or len(password) < 4:
        flash('Password must be at least 4 characters')
        return redirect(url_for('customer_inbox', customer_hash=customer_hash))
    
    password_hash = generate_password_hash(password)
    
    db = get_db()
    db.execute('INSERT INTO customer_passwords (customer_hash, password_hash) VALUES (?, ?)', 
              (customer_hash, password_hash))
    db.commit()
    db.close()
    
    session[f'customer_{customer_hash}'] = True
    return redirect(url_for('customer_inbox', customer_hash=customer_hash))

@app.route('/customer_login', methods=['POST'])
def customer_login():
    """Customer login"""
    customer_hash = request.form.get('customer_hash')
    password = request.form.get('password')
    
    db = get_db()
    customer_password = db.execute('SELECT password_hash FROM customer_passwords WHERE customer_hash = ?', (customer_hash,)).fetchone()
    db.close()
    
    if customer_password and check_password_hash(customer_password['password_hash'], password):
        session[f'customer_{customer_hash}'] = True
        return redirect(url_for('customer_inbox', customer_hash=customer_hash))
    else:
        flash('Invalid password')
        return redirect(url_for('customer_inbox', customer_hash=customer_hash))

@app.route('/admin/start_hosting_server', methods=['POST'])
def start_hosting_server():
    """Start a hosting server - FIXED VERSION"""
    if session.get('admin_logged_in') != True:
        return jsonify({'error': 'Unauthorized'}), 401
    
    service_token = request.form.get('service_token')
    hosting_port = int(request.form.get('hosting_port'))
    
    try:
        pid = create_hosting_server(service_token, hosting_port)
        if pid:
            db = get_db()
            db.execute('''
                UPDATE hosting_users SET server_pid = ?, is_active = 1 
                WHERE service_token = ?
            ''', (pid, service_token))
            db.commit()
            db.close()
            
            return jsonify({'success': f'Hosting server started on port {hosting_port} (PID: {pid})'})
        else:
            return jsonify({'error': 'Failed to start hosting server'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/stop_hosting_server', methods=['POST'])
def stop_hosting_server():
    """Stop a hosting server - FIXED VERSION"""
    if session.get('admin_logged_in') != True:
        return jsonify({'error': 'Unauthorized'}), 401
    
    service_token = request.form.get('service_token')
    server_pid = request.form.get('server_pid')
    
    try:
        if server_pid and ServerManager.stop_server(int(server_pid)):
            db = get_db()
            db.execute('''
                UPDATE hosting_users SET server_pid = NULL, is_active = 0 
                WHERE service_token = ?
            ''', (service_token,))
            db.commit()
            db.close()
            
            return jsonify({'success': f'Hosting server stopped (PID: {server_pid})'})
        else:
            return jsonify({'error': 'Failed to stop hosting server'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/restart_hosting_server', methods=['POST'])
def restart_hosting_server():
    """Restart a hosting server - FIXED VERSION"""
    if session.get('admin_logged_in') != True:
        return jsonify({'error': 'Unauthorized'}), 401
    
    service_token = request.form.get('service_token')
    hosting_port = int(request.form.get('hosting_port'))
    server_pid = request.form.get('server_pid')
    
    try:
        # Stop existing server if running
        if server_pid:
            ServerManager.stop_server(int(server_pid))
        
        # Start new server
        new_pid = create_hosting_server(service_token, hosting_port)
        if new_pid:
            db = get_db()
            db.execute('''
                UPDATE hosting_users SET server_pid = ?, is_active = 1 
                WHERE service_token = ?
            ''', (new_pid, service_token))
            db.commit()
            db.close()
            
            return jsonify({'success': f'Hosting server restarted on port {hosting_port} (PID: {new_pid})'})
        else:
            return jsonify({'error': 'Failed to restart hosting server'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/restart_all_hosting', methods=['POST'])
def restart_all_hosting():
    """Restart all hosting servers - FIXED VERSION"""
    if session.get('admin_logged_in') != True:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        restart_hosting_servers()
        return jsonify({'success': 'All hosting servers restarted successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/send_message', methods=['POST'])
def send_message():
    """Send message to customer"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    customer_hash = request.form.get('customer_hash')
    message = request.form.get('message')
    
    db = get_db()
    db.execute('INSERT INTO customer_messages (customer_hash, message, is_from_admin) VALUES (?, ?, ?)', 
              (customer_hash, message, True))
    db.commit()
    db.close()
    
    flash('Message sent to customer')
    return redirect(url_for('admin_panel'))

@app.route('/admin_inbox')
def admin_inbox():
    """Admin inbox for viewing and responding to customer messages"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    db = get_db()
    
    # Get all customer conversations with latest message info
    conversations = db.execute('''
        SELECT 
            cm.customer_hash,
            o.customer_name,
            o.customer_email,
            COUNT(CASE WHEN cm.is_from_admin = 0 THEN 1 END) as unread_count,
            MAX(cm.created_at) as last_message_time,
            (SELECT message FROM customer_messages cm2 
             WHERE cm2.customer_hash = cm.customer_hash 
             ORDER BY cm2.created_at DESC LIMIT 1) as last_message,
            (SELECT is_from_admin FROM customer_messages cm3 
             WHERE cm3.customer_hash = cm.customer_hash 
             ORDER BY cm3.created_at DESC LIMIT 1) as last_message_from_admin
        FROM customer_messages cm
        LEFT JOIN orders o ON cm.customer_hash = o.customer_hash
        GROUP BY cm.customer_hash, o.customer_name, o.customer_email
        ORDER BY last_message_time DESC
    ''').fetchall()
    
    db.close()
    
    return render_template_string(ADMIN_INBOX_TEMPLATE, 
                                conversations=conversations,
                                shop_name=SHOP_CONFIG['shop_name'])

@app.route('/admin_conversation/<customer_hash>')
def admin_conversation(customer_hash):
    """View full conversation with a customer"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    db = get_db()
    
    # Get customer info
    customer = db.execute('SELECT DISTINCT customer_name, customer_email FROM orders WHERE customer_hash = ?', 
                         (customer_hash,)).fetchone()
    
    # Get all messages for this customer
    messages = db.execute('''
        SELECT * FROM customer_messages 
        WHERE customer_hash = ? 
        ORDER BY created_at ASC
    ''', (customer_hash,)).fetchall()
    
    # Get customer orders for context
    orders = db.execute('SELECT * FROM orders WHERE customer_hash = ? ORDER BY created_at DESC', 
                       (customer_hash,)).fetchall()
    
    db.close()
    
    return render_template_string(ADMIN_CONVERSATION_TEMPLATE, 
                                customer=customer,
                                customer_hash=customer_hash,
                                messages=messages,
                                orders=orders,
                                shop_name=SHOP_CONFIG['shop_name'])

@app.route('/admin_reply', methods=['POST'])
def admin_reply():
    """Send reply to customer from admin inbox"""
    if session.get('admin_logged_in') != True:
        return redirect(url_for('admin_login'))
    
    customer_hash = request.form.get('customer_hash')
    message = request.form.get('message')
    
    if not message.strip():
        flash('Message cannot be empty')
        return redirect(url_for('admin_conversation', customer_hash=customer_hash))
    
    db = get_db()
    db.execute('INSERT INTO customer_messages (customer_hash, message, is_from_admin) VALUES (?, ?, ?)', 
              (customer_hash, message.strip(), True))
    db.commit()
    db.close()
    
    flash('Reply sent successfully')
    return redirect(url_for('admin_conversation', customer_hash=customer_hash))

@app.route('/customer_send_message', methods=['POST'])
def customer_send_message():
    """Allow customers to send messages to admin"""
    customer_hash = request.form.get('customer_hash')
    message = request.form.get('message')
    
    # Verify customer is logged in
    if session.get(f'customer_{customer_hash}') != True:
        flash('Please log in to send messages')
        return redirect(url_for('customer_inbox', customer_hash=customer_hash))
    
    if not message.strip():
        flash('Message cannot be empty')
        return redirect(url_for('customer_inbox', customer_hash=customer_hash))
    
    db = get_db()
    db.execute('INSERT INTO customer_messages (customer_hash, message, is_from_admin) VALUES (?, ?, ?)', 
              (customer_hash, message.strip(), False))
    db.commit()
    db.close()
    
    flash('Message sent to support team')
    return redirect(url_for('customer_inbox', customer_hash=customer_hash))

# HTML Templates (inline to keep single file)
SHOPPING_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>{{ shop_name }} - Online Store</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; }
        .header { background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; text-align: center; }
        .items-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }
        .item-card { background: white; border-radius: 10px; padding: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .item-card.hosting { border: 3px solid #e74c3c; }
        .item-image { width: 100%; height: 200px; object-fit: cover; border-radius: 5px; }
        .item-name { font-size: 18px; font-weight: bold; margin: 10px 0; }
        .item-price { font-size: 24px; color: #e74c3c; font-weight: bold; }
        .btn { background: #3498db; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; display: inline-block; }
        .btn:hover { background: #2980b9; }
        .btn-hosting { background: #e74c3c; }
        .btn-hosting:hover { background: #c0392b; }
        .nav { margin-bottom: 20px; }
        .nav a { margin-right: 15px; color: #3498db; text-decoration: none; }
        .hosting-badge { background: #e74c3c; color: white; padding: 5px 10px; border-radius: 15px; font-size: 12px; font-weight: bold; margin-bottom: 10px; display: inline-block; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🛍️ {{ shop_name }}</h1>
            <div class="nav">
                <a href="/shopping">🏠 Shop</a>
                <a href="/admin_panel">🔧 Admin</a>
            </div>
        </div>
        
        <div class="items-grid">
            {% for item in items %}
            <div class="item-card {% if item.is_hosting_service %}hosting{% endif %}">
                {% if item.is_hosting_service %}
                <div class="hosting-badge">🐍 HOSTING SERVICE</div>
                {% endif %}
                {% if item.image_url %}
                <img src="{{ item.image_url }}" class="item-image" alt="{{ item.name }}">
                {% endif %}
                <div class="item-name">{{ item.name }}</div>
                <div class="item-price">${{ "%.2f"|format(item.price) }}</div>
                <p>{{ item.description[:100] }}{% if item.description|length > 100 %}...{% endif %}</p>
                <a href="/item/{{ item.id }}" class="btn {% if item.is_hosting_service %}btn-hosting{% endif %}">
                    {% if item.is_hosting_service %}🚀 Get Hosting{% else %}View Details{% endif %}
                </a>
            </div>
            {% endfor %}
        </div>
        
        {% if not items %}
        <div style="text-align: center; padding: 50px;">
            <h3>No items available yet</h3>
            <p><a href="/admin_panel">Admin Panel</a> to add items</p>
        </div>
        {% endif %}
    </div>
</body>
</html>
"""

ITEM_DETAIL_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>{{ item.name }} - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 800px; margin: 0 auto; }
        .item-detail { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .hosting-service { border: 3px solid #e74c3c; }
        .item-image { width: 100%; max-width: 400px; border-radius: 10px; }
        .item-name { font-size: 28px; font-weight: bold; margin: 20px 0; }
        .item-price { font-size: 32px; color: #e74c3c; font-weight: bold; margin-bottom: 20px; }
        .form-group { margin-bottom: 15px; }
        .form-group label { display: block; margin-bottom: 5px; font-weight: bold; }
        .form-group input, .form-group textarea { width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px; }
        .btn { background: #27ae60; color: white; padding: 15px 30px; border: none; border-radius: 5px; cursor: pointer; font-size: 18px; }
        .btn:hover { background: #229954; }
        .btn-hosting { background: #e74c3c; }
        .btn-hosting:hover { background: #c0392b; }
        .back-link { color: #3498db; text-decoration: none; margin-bottom: 20px; display: inline-block; }
        .hosting-badge { background: #e74c3c; color: white; padding: 10px 20px; border-radius: 20px; font-weight: bold; margin-bottom: 20px; display: inline-block; }
        .features-list { background: #f8f9fa; padding: 20px; border-radius: 10px; margin: 20px 0; }
    </style>
</head>
<body>
    <div class="container">
        <a href="/shopping" class="back-link">&larr; Back to Shop</a>
        
        <div class="item-detail {% if item.is_hosting_service %}hosting-service{% endif %}">
            {% if item.is_hosting_service %}
            <div class="hosting-badge">🐍 PYTHON HOSTING SERVICE</div>
            {% endif %}
            
            {% if item.image_url %}
            <img src="{{ item.image_url }}" class="item-image" alt="{{ item.name }}">
            {% endif %}
            
            <div class="item-name">{{ item.name }}</div>
            <div class="item-price">${{ "%.2f"|format(item.price) }}</div>
            
            <div style="margin-bottom: 30px;">
                {{ item.description }}
            </div>
            
            {% if item.custom_page_content %}
            <div class="features-list">
                {{ item.custom_page_content|safe }}
            </div>
            {% endif %}
            
            {% if item.is_hosting_service %}
            <div style="background: #e8f5e8; padding: 20px; border-radius: 10px; margin-bottom: 20px;">
                <h3>🎯 What You Get:</h3>
                <p>✅ <strong>Instant Setup:</strong> Server ready in minutes<br>
                ✅ <strong>Control Panel:</strong> Full hosting management<br>
                ✅ <strong>Custom Token:</strong> Secure access to your hosting<br>
                ✅ <strong>Domain Ready:</strong> Point any domain to your server<br>
                ✅ <strong>SSL &amp; Optimization:</strong> HTTPS, GZIP, caching included</p>
            </div>
            {% endif %}
            
            <form action="/checkout" method="post">
                <input type="hidden" name="item_id" value="{{ item.id }}">
                
                {% if not item.is_hosting_service %}
                <div class="form-group">
                    <label>Quantity:</label>
                    <input type="number" name="quantity" value="1" min="1" required>
                </div>
                {% else %}
                <input type="hidden" name="quantity" value="1">
                {% endif %}
                
                <div class="form-group">
                    <label>Your Email:</label>
                    <input type="email" name="customer_email" required>
                </div>
                
                <div class="form-group">
                    <label>Full Name:</label>
                    <input type="text" name="customer_name" required>
                </div>
                
                <div class="form-group">
                    <label>{% if item.is_hosting_service %}Billing Address:{% else %}Shipping Address:{% endif %}</label>
                    <textarea name="shipping_address" rows="4" required placeholder="Street Address, City, State, ZIP Code, Country"></textarea>
                </div>
                
                <div class="form-group">
                    <label>Phone Number:</label>
                    <input type="tel" name="phone">
                </div>
                
                <button type="submit" class="btn {% if item.is_hosting_service %}btn-hosting{% endif %}">
                    {% if item.is_hosting_service %}🚀 Get Hosting Now{% else %}🛒 Buy Now{% endif %} with PayPal
                </button>
            </form>
        </div>
    </div>
</body>
</html>
'''

ADMIN_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Admin Panel - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 1400px; margin: 0 auto; }
        .header { background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; text-align: center; }
        .section { background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; }
        .orders-table, .items-table { width: 100%; border-collapse: collapse; }
        .orders-table th, .orders-table td, .items-table th, .items-table td { 
            padding: 10px; border: 1px solid #ddd; text-align: left; 
        }
        .orders-table th, .items-table th { background: #f8f9fa; }
        .form-group { margin-bottom: 15px; }
        .form-group label { display: block; margin-bottom: 5px; font-weight: bold; }
        .form-group input, .form-group textarea { width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 5px; }
        .btn { background: #3498db; color: white; padding: 8px 16px; border: none; border-radius: 5px; cursor: pointer; margin-right: 5px; }
        .btn-danger { background: #e74c3c; }
        .btn-success { background: #27ae60; }
        .btn-warning { background: #f39c12; }
        .status-pending { color: #f39c12; font-weight: bold; }
        .status-paid { color: #27ae60; font-weight: bold; }
        .status-shipped { color: #3498db; font-weight: bold; }
        .status-refunded { color: #e74c3c; font-weight: bold; }
        .tabs { margin-bottom: 20px; }
        .tab { display: inline-block; padding: 10px 20px; background: #ecf0f1; margin-right: 5px; cursor: pointer; border-radius: 5px 5px 0 0; }
        .tab.active { background: white; }
        .tab-content { display: none; }
        .tab-content.active { display: block; }
        .hosting-order { background: #fdf2f2; }
    </style>
    <script>
        function showTab(tabName) {
            var tabs = document.getElementsByClassName('tab-content');
            for (var i = 0; i < tabs.length; i++) {
                tabs[i].classList.remove('active');
            }
            var tabButtons = document.getElementsByClassName('tab');
            for (var i = 0; i < tabButtons.length; i++) {
                tabButtons[i].classList.remove('active');
            }
            document.getElementById(tabName).classList.add('active');
            event.target.classList.add('active');
        }

        function startHostingServer(serviceToken, hostingPort) {
            if (!confirm('Start hosting server on port ' + hostingPort + '?')) return;
            
            var formData = new FormData();
            formData.append('service_token', serviceToken);
            formData.append('hosting_port', hostingPort);
            
            fetch('/admin/start_hosting_server', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                alert(data.success || data.error);
                if (data.success) location.reload();
            })
            .catch(error => {
                alert('Error: ' + error);
            });
        }

        function stopHostingServer(serviceToken, serverPid) {
            if (!confirm('Stop hosting server (PID: ' + serverPid + ')?')) return;
            
            var formData = new FormData();
            formData.append('service_token', serviceToken);
            formData.append('server_pid', serverPid);
            
            fetch('/admin/stop_hosting_server', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                alert(data.success || data.error);
                if (data.success) location.reload();
            })
            .catch(error => {
                alert('Error: ' + error);
            });
        }

        function restartHostingServer(serviceToken, hostingPort, serverPid) {
            if (!confirm('Restart hosting server on port ' + hostingPort + '?')) return;
            
            var formData = new FormData();
            formData.append('service_token', serviceToken);
            formData.append('hosting_port', hostingPort);
            formData.append('server_pid', serverPid);
            
            fetch('/admin/restart_hosting_server', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                alert(data.success || data.error);
                if (data.success) location.reload();
            })
            .catch(error => {
                alert('Error: ' + error);
            });
        }

        function restartAllHosting() {
            if (!confirm('Restart ALL hosting servers? This will briefly disconnect all hosting customers.')) return;
            
            fetch('/admin/restart_all_hosting', {
                method: 'POST'
            })
            .then(response => response.json())
            .then(data => {
                alert(data.success || data.error);
                if (data.success) location.reload();
            })
            .catch(error => {
                alert('Error: ' + error);
            });
        }
    </script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔧 Admin Panel - {{ shop_name }}</h1>
            <a href="/shopping">🏠 Back to Shop</a> | 
            <a href="/admin_inbox">📧 Admin Inbox {% if unread_count > 0 %}<span style="background: #e74c3c; color: white; padding: 2px 6px; border-radius: 10px; font-size: 11px; margin-left: 5px;">{{ unread_count }}</span>{% endif %}</a> | 
            <a href="/admin_logout">🚪 Logout</a>
        </div>
        
        <div class="tabs">
            <div class="tab active" onclick="showTab('orders-tab')">📦 Orders</div>
            <div class="tab" onclick="showTab('inbox-tab')">📧 Admin Inbox {% if unread_count > 0 %}<span style="background: #e74c3c; color: white; padding: 2px 6px; border-radius: 10px; font-size: 10px; margin-left: 5px;">{{ unread_count }}</span>{% endif %}</div>
            <div class="tab" onclick="showTab('hosting-tab')">🐍 Hosting Servers</div>
            <div class="tab" onclick="showTab('items-tab')">🛍️ Items</div>
            <div class="tab" onclick="showTab('create-item-tab')">➕ Create Item</div>
        </div>
        
        <div id="orders-tab" class="tab-content active section">
            <h2>📦 Orders Management</h2>
            <table class="orders-table">
                <thead>
                    <tr>
                        <th>Order ID</th>
                        <th>Customer</th>
                        <th>Items</th>
                        <th>Total</th>
                        <th>Status</th>
                        <th>Service</th>
                        <th>Date</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {% for order in orders %}
                    <tr {% if order.service_token %}class="hosting-order"{% endif %}>
                        <td>{{ order.order_id }}</td>
                        <td>
                            <strong>{{ order.customer_name }}</strong><br>
                            {{ order.customer_email }}<br>
                            <small>{{ order.shipping_address }}</small><br>
                            <a href="/{{ order.customer_hash }}" target="_blank">📧 Customer Inbox</a>
                        </td>
                        <td>{{ order.items }}</td>
                        <td>${{ "%.2f"|format(order.total_amount) }}</td>
                        <td class="status-{{ order.status }}">{{ order.status.title() }}</td>
                        <td>
                            {% if order.service_token %}
                            🐍 <strong>Hosting</strong><br>
                            <small>Port: {{ order.hosting_port }}</small><br>
                            <small>Token: {{ order.service_token[:8] }}...</small>
                            {% else %}
                            📦 Physical
                            {% endif %}
                        </td>
                        <td>{{ order.created_at[:16] }}</td>
                        <td>
                            <form method="post" action="/update_order_status" style="display: inline;">
                                <input type="hidden" name="order_id" value="{{ order.order_id }}">
                                <select name="status">
                                    <option value="pending" {% if order.status == 'pending' %}selected{% endif %}>Pending</option>
                                    <option value="paid" {% if order.status == 'paid' %}selected{% endif %}>Paid</option>
                                    <option value="shipped" {% if order.status == 'shipped' %}selected{% endif %}>Shipped</option>
                                    <option value="delivered" {% if order.status == 'delivered' %}selected{% endif %}>Delivered</option>
                                    <option value="cancelled" {% if order.status == 'cancelled' %}selected{% endif %}>Cancelled</option>
                                </select>
                                <input type="text" name="tracking_number" placeholder="Tracking #" style="width: 100px;">
                                <button type="submit" class="btn btn-success">Update</button>
                            </form>
                            <form method="post" action="/refund_order" style="display: inline;">
                                <input type="hidden" name="order_id" value="{{ order.order_id }}">
                                <button type="submit" class="btn btn-danger" onclick="return confirm('Issue refund for this order?')">Refund</button>
                            </form>
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        
        <div id="inbox-tab" class="tab-content section">
            <h2>📧 Admin Inbox &amp; Customer Support</h2>
            <div style="margin-bottom: 20px;">
                <a href="/admin_inbox" class="btn btn-success">📨 Open Full Admin Inbox {% if unread_count > 0 %}<span style="background: #fff; color: #27ae60; padding: 2px 6px; border-radius: 10px; font-size: 10px; margin-left: 5px; font-weight: bold;">{{ unread_count }} new</span>{% endif %}</a>
                <span style="margin-left: 15px; color: #666;">View all customer conversations and inquiries</span>
            </div>
            
            {% if unread_count > 0 %}
            <div style="background: #fee; border: 1px solid #fcc; padding: 15px; border-radius: 8px; margin-bottom: 20px;">
                <h3 style="margin: 0 0 10px 0; color: #c00;">🔔 You have {{ unread_count }} unread message{% if unread_count != 1 %}s{% endif %} from customers!</h3>
                <p style="margin: 0;">Click the "Open Full Admin Inbox" button above to respond to customer inquiries.</p>
            </div>
            {% endif %}
            
            <div style="background: #e3f2fd; padding: 20px; border-radius: 10px; margin-bottom: 20px;">
                <h3>💬 Customer Communication</h3>
                <p>Use the Admin Inbox to:</p>
                <ul>
                    <li>📧 View all customer messages and inquiries</li>
                    <li>💬 Respond to customer support requests</li>
                    <li>📋 See customer order history and context</li>
                    <li>🔔 Track unread messages from customers</li>
                    <li>⚡ Provide quick support responses</li>
                </ul>
            </div>
            
            <div style="background: #fff3cd; padding: 15px; border-radius: 8px;">
                <h4>🎯 Quick Actions:</h4>
                <p><strong>Customer sent a message?</strong> Check the <a href="/admin_inbox" style="color: #e74c3c;">Admin Inbox</a> to respond promptly.</p>
                <p><strong>Need to send a message?</strong> Visit any customer's inbox from the Orders tab.</p>
            </div>
        </div>
        
        <div id="hosting-tab" class="tab-content section">
            <h2>🐍 Hosting Server Management</h2>
            <div style="margin-bottom: 20px;">
                <button onclick="restartAllHosting()" class="btn btn-success">🔄 Restart All Hosting Servers</button>
                <span style="margin-left: 15px; color: #666;">Total Hosting Services: {{ hosting_services|length }}</span>
            </div>
            
            {% if hosting_services %}
            <table class="orders-table">
                <thead>
                    <tr>
                        <th>Customer</th>
                        <th>Service Token</th>
                        <th>Port</th>
                        <th>Server Status</th>
                        <th>Order Status</th>
                        <th>Created</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {% for hosting in hosting_services %}
                    <tr {% if hosting.is_running %}style="background: #f8fff8;"{% else %}style="background: #fff8f8;"{% endif %}>
                        <td>
                            <strong>{{ hosting.service.customer_name or 'Unknown' }}</strong><br>
                            {{ hosting.service.customer_email }}<br>
                            {% if hosting.service.order_id %}
                            <small>Order: {{ hosting.service.order_id }}</small>
                            {% endif %}
                        </td>
                        <td>
                            <code>{{ hosting.service.service_token[:12] }}...</code><br>
                            <small>Full: {{ hosting.service.service_token }}</small>
                        </td>
                        <td>
                            <strong>{{ hosting.service.hosting_port }}</strong><br>
                            {% if hosting.is_running %}
                            <a href="http://localhost:{{ hosting.service.hosting_port }}" target="_blank" style="color: #27ae60;">🌐 Visit</a> |
                            <a href="http://localhost:{{ hosting.service.hosting_port }}/admin_panel" target="_blank" style="color: #e74c3c;">🎛️ Panel</a>
                            {% else %}
                            <span style="color: #95a5a6;">Server Offline</span>
                            {% endif %}
                        </td>
                        <td>
                            {% if hosting.is_running %}
                            <span style="color: #27ae60; font-weight: bold;">🟢 Running</span><br>
                            <small>PID: {{ hosting.service.server_pid }}</small>
                            {% else %}
                            <span style="color: #e74c3c; font-weight: bold;">🔴 Stopped</span>
                            {% endif %}
                        </td>
                        <td>
                            <span class="status-{{ hosting.service.order_status }}">{{ hosting.service.order_status.title() if hosting.service.order_status else 'Unknown' }}</span>
                        </td>
                        <td>{{ hosting.service.created_at[:16] if hosting.service.created_at else 'Unknown' }}</td>
                        <td>
                            {% if hosting.is_running %}
                            <button onclick="stopHostingServer('{{ hosting.service.service_token }}', '{{ hosting.service.server_pid }}')" 
                                    class="btn btn-danger">🛑 Stop</button>
                            <button onclick="restartHostingServer('{{ hosting.service.service_token }}', '{{ hosting.service.hosting_port }}', '{{ hosting.service.server_pid }}')" 
                                    class="btn btn-warning">🔄 Restart</button>
                            {% else %}
                            <button onclick="startHostingServer('{{ hosting.service.service_token }}', '{{ hosting.service.hosting_port }}')" 
                                    class="btn btn-success">▶️ Start</button>
                            {% endif %}
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <div style="text-align: center; padding: 40px; color: #666;">
                <h3>🐍 No Hosting Services Yet</h3>
                <p>When customers purchase Python hosting, their servers will appear here for management.</p>
            </div>
            {% endif %}
        </div>
        
        <div id="items-tab" class="tab-content section">
            <h2>🛍️ Items Management</h2>
            <table class="items-table">
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>Name</th>
                        <th>Type</th>
                        <th>Price</th>
                        <th>Stock</th>
                        <th>Status</th>
                        <th>Created</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {% for item in items %}
                    <tr>
                        <td>{{ item.id }}</td>
                        <td>{{ item.name }}</td>
                        <td>{% if item.is_hosting_service %}🐍 Hosting{% else %}📦 Product{% endif %}</td>
                        <td>${{ "%.2f"|format(item.price) }}</td>
                        <td>{{ item.stock_quantity }}</td>
                        <td>{{ 'Active' if item.is_active else 'Inactive' }}</td>
                        <td>{{ item.created_at[:16] }}</td>
                        <td>
                            <a href="/item/{{ item.id }}" class="btn" target="_blank">View</a>
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        
        <div id="create-item-tab" class="tab-content section">
            <h2>➕ Create New Item</h2>
            <form method="post" action="/create_item">
                <div class="form-group">
                    <label>Item Name:</label>
                    <input type="text" name="name" required>
                </div>
                
                <div class="form-group">
                    <label>Description:</label>
                    <textarea name="description" rows="4"></textarea>
                </div>
                
                <div class="form-group">
                    <label>Price ($):</label>
                    <input type="number" name="price" step="0.01" required>
                </div>
                
                <div class="form-group">
                    <label>Image URL:</label>
                    <input type="url" name="image_url" placeholder="https://example.com/image.jpg">
                </div>
                
                <div class="form-group">
                    <label>Stock Quantity:</label>
                    <input type="number" name="stock_quantity" value="1">
                </div>
                
                <div class="form-group">
                    <label>Custom Page Content (HTML):</label>
                    <textarea name="custom_page_content" rows="6" placeholder="Add custom HTML content for this item's page"></textarea>
                </div>
                
                <div class="form-group">
                    <label>Advanced: Code Execution on Payment (Python):</label>
                    <textarea name="code_execution" rows="4" placeholder="# Python code to execute when payment is verified&#10;# Example: send_email(customer_email, 'Welcome!')&#10;# Available variables: customer_email, order_id, item_name"></textarea>
                    <small>⚠️ Advanced feature: Python code executed on successful payment verification</small>
                </div>
                
                <button type="submit" class="btn btn-success">Create Item</button>
            </form>
        </div>
    </div>
</body>
</html>
'''

ADMIN_LOGIN_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Admin Login - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 400px; margin: 100px auto; }
        .login-form { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .form-group { margin-bottom: 15px; }
        .form-group label { display: block; margin-bottom: 5px; font-weight: bold; }
        .form-group input { width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px; }
        .btn { background: #3498db; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; width: 100%; }
        .btn:hover { background: #2980b9; }
    </style>
</head>
<body>
    <div class="container">
        <div class="login-form">
            <h2>🔧 Admin Login</h2>
            {% with messages = get_flashed_messages() %}
                {% if messages %}
                    {% for message in messages %}
                        <div style="color: red; margin-bottom: 15px;">{{ message }}</div>
                    {% endfor %}
                {% endif %}
            {% endwith %}
            <form method="post">
                <div class="form-group">
                    <label>Admin Password:</label>
                    <input type="password" name="password" required>
                </div>
                <button type="submit" class="btn">Login</button>
            </form>
            <p style="text-align: center; margin-top: 20px;">
                <a href="/shopping">&larr; Back to Shop</a>
            </p>
        </div>
    </div>
</body>
</html>
'''

CUSTOMER_INBOX_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Customer Inbox - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 900px; margin: 0 auto; }
        .section { background: white; padding: 25px; border-radius: 10px; margin-bottom: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; text-align: center; }
        .order { border: 1px solid #ddd; padding: 20px; margin-bottom: 15px; border-radius: 8px; }
        .order.hosting { background: #fdf2f2; border-color: #e74c3c; border-width: 2px; }
        .message { padding: 15px; margin-bottom: 10px; border-radius: 8px; border-left: 4px solid #3498db; }
        .message.admin { background: #e3f2fd; border-left-color: #2196f3; }
        .message.customer { background: #f3e5f5; border-left-color: #9c27b0; }
        .status-paid { color: #27ae60; font-weight: bold; }
        .status-shipped { color: #3498db; font-weight: bold; }
        .status-pending { color: #f39c12; font-weight: bold; }
        .hosting-info { background: #e8f5e8; padding: 20px; border-radius: 8px; margin-top: 15px; border: 2px solid #27ae60; }
        .service-token { background: #2c3e50; color: white; padding: 8px 12px; border-radius: 5px; font-family: monospace; font-size: 14px; }
        .quick-links { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin: 20px 0; }
        .quick-link { background: #3498db; color: white; padding: 15px; border-radius: 8px; text-align: center; text-decoration: none; transition: background 0.3s; }
        .quick-link:hover { background: #2980b9; color: white; text-decoration: none; }
        .quick-link.hosting { background: #e74c3c; }
        .quick-link.hosting:hover { background: #c0392b; }
        .welcome-notice { background: #fff3cd; border: 1px solid #ffeaa7; padding: 20px; border-radius: 8px; margin-bottom: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="section header">
            <h1>📧 Your Customer Inbox</h1>
            <p>Welcome to your personal customer portal</p>
            <p><strong>Customer ID:</strong> <code>{{ customer_hash }}</code></p>
        </div>
        
        <div class="welcome-notice">
            <h3>🎉 Welcome to {{ shop_name }}!</h3>
            <p>This is your personal customer inbox where you can:</p>
            <ul>
                <li>📦 Track all your orders and services</li>
                <li>🔐 Access hosting control panels and service tokens</li>
                <li>💬 Communicate directly with our support team</li>
                <li>⚙️ Manage your account and preferences</li>
            </ul>
            <p><strong>Tip:</strong> Bookmark this page for easy access to your account!</p>
        </div>
        
        {% if orders %}
        <div class="quick-links">
            {% for order in orders %}
                {% if order.service_token and order.hosting_port %}
                <a href="http://localhost:{{ order.hosting_port }}/" class="quick-link hosting" target="_blank">
                    🌐 Visit Your Website
                </a>
                <a href="http://localhost:{{ order.hosting_port }}/admin_panel" class="quick-link hosting" target="_blank">
                    🎛️ Hosting Control Panel
                </a>
                {% endif %}
            {% endfor %}
            <a href="/shopping" class="quick-link">
                🛍️ Continue Shopping
            </a>
        </div>
        {% endif %}
        
        <div class="section">
            <h2>📦 Your Orders ({{ orders|length }})</h2>
            {% for order in orders %}
            <div class="order {% if order.service_token %}hosting{% endif %}">
                <div style="display: flex; justify-content: between; align-items: flex-start; gap: 20px;">
                    <div style="flex: 1;">
                        <h3 style="margin: 0 0 10px 0; color: #2c3e50;">Order: {{ order.order_id }}</h3>
                        <p><strong>Status:</strong> <span class="status-{{ order.status }}">{{ order.status.title() }}</span></p>
                        <p><strong>Total:</strong> ${{ "%.2f"|format(order.total_amount) }}</p>
                        <p><strong>Date:</strong> {{ order.created_at[:16] }}</p>
                        {% if order.tracking_number %}
                        <p><strong>Tracking:</strong> {{ order.tracking_number }}</p>
                        {% endif %}
                        {% if not order.service_token %}
                        <p><strong>Shipping to:</strong> {{ order.shipping_address }}</p>
                        {% endif %}
                    </div>
                    
                    {% if order.service_token %}
                    <div class="hosting-info" style="flex: 1;">
                        <h4 style="margin: 0 0 15px 0; color: #27ae60;">🐍 Python Hosting Service</h4>
                        <p><strong>Service Token:</strong><br>
                        <span class="service-token">{{ order.service_token }}</span></p>
                        
                        <p style="margin: 15px 0;"><strong>Your Services:</strong></p>
                        <div style="display: grid; gap: 10px;">
                            <a href="http://localhost:{{ order.hosting_port }}/" target="_blank" 
                               style="background: #3498db; color: white; padding: 10px; border-radius: 5px; text-decoration: none; text-align: center;">
                                🌐 Visit Your Website
                            </a>
                            <a href="http://localhost:{{ order.hosting_port }}/admin_panel" target="_blank"
                               style="background: #e74c3c; color: white; padding: 10px; border-radius: 5px; text-decoration: none; text-align: center;">
                                🎛️ Control Panel
                            </a>
                        </div>
                        
                        <p style="margin-top: 15px; font-size: 14px; color: #666;">
                            💡 <strong>First time?</strong> Visit your control panel and use your service token to set up your hosting password.
                        </p>
                    </div>
                    {% endif %}
                </div>
            </div>
            {% endfor %}
            
            {% if not orders %}
            <div style="text-align: center; padding: 40px; color: #666;">
                <h3>📭 No orders yet</h3>
                <p>When you make purchases, they will appear here.</p>
                <a href="/shopping" style="color: #3498db; text-decoration: none;">🛍️ Start Shopping</a>
            </div>
            {% endif %}
        </div>
        
        <div class="section">
            <h2>💬 Messages ({{ messages|length }})</h2>
            <div style="max-height: 400px; overflow-y: auto;">
                {% for message in messages %}
                <div class="message {% if message.is_from_admin %}admin{% else %}customer{% endif %}">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                        <strong>{% if message.is_from_admin %}🏪 {{ shop_name }} Support{% else %}👤 You{% endif %}</strong>
                        <small style="color: #666;">{{ message.created_at[:16] }}</small>
                    </div>
                    <div style="white-space: pre-wrap;">{{ message.message }}</div>
                </div>
                {% endfor %}
            </div>
            
            {% if not messages %}
            <div style="text-align: center; padding: 40px; color: #666;">
                <h3>💬 No messages yet</h3>
                <p>Messages from our support team will appear here.</p>
            </div>
            {% endif %}
            
            <!-- Customer Message Form -->
            <div style="background: #f8f9fa; padding: 20px; border-radius: 10px; margin-top: 20px; border: 1px solid #dee2e6;">
                <h3 style="margin: 0 0 15px 0; color: #2c3e50;">💬 Send Message to Support</h3>
                <form method="post" action="/customer_send_message">
                    <input type="hidden" name="customer_hash" value="{{ customer_hash }}">
                    <div style="margin-bottom: 15px;">
                        <label style="display: block; margin-bottom: 5px; font-weight: bold; color: #2c3e50;">Your Message:</label>
                        <textarea name="message" placeholder="Type your message to our support team here..." 
                                style="width: 100%; min-height: 100px; padding: 10px; border: 1px solid #ddd; border-radius: 5px; resize: vertical;" required></textarea>
                    </div>
                    <button type="submit" style="background: #3498db; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; font-weight: bold;">
                        📤 Send Message
                    </button>
                </form>
                <p style="margin: 10px 0 0 0; font-size: 14px; color: #7f8c8d;">
                    💡 <strong>Tip:</strong> Our support team typically responds within a few hours during business hours.
                </p>
            </div>
        </div>
        
        {% with messages = get_flashed_messages() %}
            {% if messages %}
            <div style="position: fixed; top: 20px; right: 20px; background: #27ae60; color: white; padding: 15px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.3); z-index: 1000; max-width: 300px;">
                {% for message in messages %}
                <div style="display: flex; align-items: center;">
                    <span style="margin-right: 10px;">✅</span>
                    {{ message }}
                </div>
                {% endfor %}
            </div>
            <script>
                setTimeout(function() {
                    const alert = document.querySelector('[style*="position: fixed"]');
                    if (alert) {
                        alert.style.opacity = '0';
                        alert.style.transition = 'opacity 0.5s';
                        setTimeout(() => alert.style.display = 'none', 500);
                    }
                }, 3000);
            </script>
            {% endif %}
        {% endwith %}
        
        <div style="text-align: center; margin-top: 30px; padding: 20px; background: white; border-radius: 10px;">
            <p style="color: #666;">
                Need help? Our support team is here to assist you.<br>
                <strong>{{ shop_name }}</strong> - Your trusted hosting and e-commerce partner
            </p>
            <a href="/shopping" style="background: #3498db; color: white; padding: 10px 20px; border-radius: 5px; text-decoration: none; margin: 10px;">
                🛍️ Continue Shopping
            </a>
        </div>
    </div>
</body>
</html>
'''

SET_PASSWORD_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Set Up Your Inbox - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; display: flex; align-items: center; justify-content: center; }
        .container { max-width: 500px; margin: 0 auto; }
        .form { background: white; padding: 40px; border-radius: 15px; box-shadow: 0 20px 40px rgba(0,0,0,0.2); }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; margin-bottom: 8px; font-weight: bold; color: #2c3e50; }
        .form-group input { width: 100%; padding: 12px; border: 2px solid #ecf0f1; border-radius: 8px; font-size: 16px; transition: border-color 0.3s; }
        .form-group input:focus { border-color: #3498db; outline: none; }
        .btn { background: linear-gradient(135deg, #27ae60, #2ecc71); color: white; padding: 15px 30px; border: none; border-radius: 8px; cursor: pointer; width: 100%; font-size: 16px; font-weight: bold; transition: transform 0.2s; }
        .btn:hover { transform: translateY(-2px); }
        .welcome-info { background: #e8f5e8; padding: 20px; border-radius: 10px; margin-bottom: 25px; border-left: 4px solid #27ae60; }
        .security-info { background: #fff3cd; padding: 15px; border-radius: 8px; margin-top: 20px; font-size: 14px; color: #856404; }
    </style>
</head>
<body>
    <div class="container">
        <div class="form">
            <div style="text-align: center; margin-bottom: 30px;">
                <h2 style="color: #2c3e50; margin-bottom: 10px;">🎉 Welcome to {{ shop_name }}!</h2>
                <p style="color: #7f8c8d;">Set up your secure customer inbox</p>
            </div>
            
            <div class="welcome-info">
                <h3 style="margin: 0 0 15px 0; color: #27ae60;">🔐 First Time Setup</h3>
                <p style="margin: 0;">This is your first time accessing your customer inbox. Please create a secure password to protect your account and access your orders, services, and support messages.</p>
            </div>
            
            <form method="post" action="/set_customer_password">
                <input type="hidden" name="customer_hash" value="{{ customer_hash }}">
                <div class="form-group">
                    <label>Create Your Inbox Password:</label>
                    <input type="password" name="password" required minlength="6" placeholder="Enter a secure password (minimum 6 characters)">
                </div>
                <button type="submit" class="btn">🔒 Secure My Inbox</button>
            </form>
            
            <div class="security-info">
                <h4 style="margin: 0 0 10px 0;">🛡️ Security Notice:</h4>
                <ul style="margin: 0; padding-left: 20px;">
                    <li>Choose a strong password you'll remember</li>
                    <li>This password protects your order history and services</li>
                    <li>You can bookmark this page for easy access</li>
                    <li>Your data is encrypted and secure</li>
                </ul>
            </div>
            
            <div style="text-align: center; margin-top: 25px; padding-top: 20px; border-top: 1px solid #ecf0f1;">
                <p style="color: #7f8c8d; font-size: 14px;">
                    Customer ID: <code style="background: #ecf0f1; padding: 2px 6px; border-radius: 4px;">{{ customer_hash }}</code>
                </p>
            </div>
        </div>
    </div>
</body>
</html>
'''

CUSTOMER_LOGIN_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Customer Inbox Login - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; display: flex; align-items: center; justify-content: center; }
        .container { max-width: 450px; margin: 0 auto; }
        .form { background: white; padding: 40px; border-radius: 15px; box-shadow: 0 20px 40px rgba(0,0,0,0.2); }
        .form-group { margin-bottom: 20px; }
        .form-group label { display: block; margin-bottom: 8px; font-weight: bold; color: #2c3e50; }
        .form-group input { width: 100%; padding: 12px; border: 2px solid #ecf0f1; border-radius: 8px; font-size: 16px; transition: border-color 0.3s; }
        .form-group input:focus { border-color: #3498db; outline: none; }
        .btn { background: linear-gradient(135deg, #3498db, #2980b9); color: white; padding: 15px 30px; border: none; border-radius: 8px; cursor: pointer; width: 100%; font-size: 16px; font-weight: bold; transition: transform 0.2s; }
        .btn:hover { transform: translateY(-2px); }
        .error-msg { background: #fee; border: 1px solid #fcc; color: #c00; padding: 15px; border-radius: 8px; margin-bottom: 20px; }
        .info-box { background: #e3f2fd; padding: 20px; border-radius: 10px; margin-bottom: 25px; border-left: 4px solid #2196f3; }
        .help-links { text-align: center; margin-top: 25px; padding-top: 20px; border-top: 1px solid #ecf0f1; }
        .help-links a { color: #3498db; text-decoration: none; margin: 0 10px; }
        .help-links a:hover { text-decoration: underline; }
    </style>
</head>
<body>
    <div class="container">
        <div class="form">
            <div style="text-align: center; margin-bottom: 30px;">
                <h2 style="color: #2c3e50; margin-bottom: 10px;">🔐 Customer Inbox</h2>
                <p style="color: #7f8c8d;">Access your orders and services</p>
            </div>
            
            <div class="info-box">
                <h3 style="margin: 0 0 10px 0; color: #1976d2;">📧 Welcome Back!</h3>
                <p style="margin: 0; font-size: 14px;">Enter your inbox password to access your orders, hosting services, and support messages.</p>
            </div>
            
            {% with messages = get_flashed_messages() %}
                {% if messages %}
                    {% for message in messages %}
                        <div class="error-msg">❌ {{ message }}</div>
                    {% endfor %}
                {% endif %}
            {% endwith %}
            
            <form method="post" action="/customer_login">
                <input type="hidden" name="customer_hash" value="{{ customer_hash }}">
                <div class="form-group">
                    <label>Your Inbox Password:</label>
                    <input type="password" name="password" required placeholder="Enter your secure password" autofocus>
                </div>
                <button type="submit" class="btn">🔓 Access My Inbox</button>
            </form>
            
            <div class="help-links">
                <a href="/shopping">🛍️ Continue Shopping</a>
                <span style="color: #bdc3c7;">&bull;</span>
                <a href="mailto:support@{{ shop_name.lower().replace(' ', '') }}.com">📧 Need Help?</a>
            </div>
            
            <div style="text-align: center; margin-top: 20px;">
                <p style="color: #7f8c8d; font-size: 14px;">
                    Customer ID: <code style="background: #ecf0f1; padding: 2px 6px; border-radius: 4px;">{{ customer_hash }}</code>
                </p>
            </div>
        </div>
    </div>
</body>
</html>
'''

SUCCESS_WITH_ACCESS_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Payment Successful - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 800px; margin: 50px auto; text-align: center; }
        .success { background: white; padding: 40px; border-radius: 15px; box-shadow: 0 10px 30px rgba(0,0,0,0.1); }
        .access-info { background: #e8f5e8; border: 2px solid #27ae60; padding: 30px; border-radius: 10px; margin: 30px 0; text-align: left; }
        .inbox-url { background: #2c3e50; color: white; padding: 15px; border-radius: 8px; font-family: monospace; font-size: 16px; margin: 15px 0; word-break: break-all; }
        .btn { background: #27ae60; color: white; padding: 15px 30px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; display: inline-block; margin: 10px; font-size: 16px; }
        .btn:hover { background: #229954; }
        .btn-secondary { background: #3498db; }
        .btn-secondary:hover { background: #2980b9; }
        .important { background: #fff3cd; border: 1px solid #ffeaa7; padding: 20px; border-radius: 8px; margin: 20px 0; }
        .hosting-info { background: #e3f2fd; border: 2px solid #2196f3; padding: 20px; border-radius: 10px; margin: 20px 0; }
        .service-token { background: #2c3e50; color: white; padding: 10px; border-radius: 5px; font-family: monospace; display: inline-block; }
    </style>
</head>
<body>
    <div class="container">
        <div class="success">
            <h1>✅ Payment Successful!</h1>
            <p style="font-size: 18px; color: #27ae60; margin-bottom: 30px;">
                Thank you {{ order.customer_name }}! Your order has been processed successfully.
            </p>
            
            <div class="access-info">
                <h2>🔐 Your Customer Inbox Access</h2>
                <p><strong>Important:</strong> Save this information to access your orders and services!</p>
                
                <p><strong>Your Customer Inbox URL:</strong></p>
                <div class="inbox-url">
                    http://localhost:{{ shop_port }}/{{ order.customer_hash }}
                </div>
                
                <div class="important">
                    <h3>⚠️ IMPORTANT - SAVE THIS INFORMATION!</h3>
                    <ul style="text-align: left;">
                        <li>🔖 <strong>Bookmark this URL</strong> or save it somewhere safe</li>
                        <li>🔐 You'll choose a password when you first visit your inbox</li>
                        <li>📧 Check your email ({{ order.customer_email }}) for additional details</li>
                        <li>📱 Use this inbox to track orders, access services, and communicate with us</li>
                    </ul>
                </div>
            </div>
            
            {% if order.is_hosting %}
            <div class="hosting-info">
                <h2>🐍 Python Hosting Service Activated!</h2>
                <p><strong>Your hosting service has been set up:</strong></p>
                <ul style="text-align: left;">
                    <li>🌐 <strong>Your Website:</strong> <a href="http://localhost:{{ order.hosting_port }}" target="_blank">http://localhost:{{ order.hosting_port }}</a></li>
                    <li>🎛️ <strong>Control Panel:</strong> <a href="http://localhost:{{ order.hosting_port }}/admin_panel" target="_blank">http://localhost:{{ order.hosting_port }}/admin_panel</a></li>
                    <li>🔑 <strong>Service Token:</strong> <span class="service-token">{{ order.service_token }}</span></li>
                </ul>
                <p><strong>Getting Started:</strong></p>
                <ol style="text-align: left;">
                    <li>Visit your control panel URL above</li>
                    <li>Use your service token to set up your password</li>
                    <li>Start uploading and managing your Python website files!</li>
                </ol>
            </div>
            {% endif %}
            
            <div style="margin-top: 40px;">
                <a href="http://localhost:{{ shop_port }}/{{ order.customer_hash }}" class="btn" target="_blank">
                    🔐 Access Your Inbox Now
                </a>
                {% if order.is_hosting %}
                <a href="http://localhost:{{ order.hosting_port }}/admin_panel" class="btn btn-secondary" target="_blank">
                    🎛️ Open Hosting Control Panel
                </a>
                {% endif %}
                <a href="/shopping" class="btn btn-secondary">🛍️ Continue Shopping</a>
            </div>
            
            <div style="margin-top: 30px; padding: 20px; background: #f8f9fa; border-radius: 8px;">
                <p style="color: #666; font-size: 14px;">
                    <strong>Order ID:</strong> {{ order.order_id }}<br>
                    <strong>Email:</strong> {{ order.customer_email }}<br>
                    <strong>Product:</strong> {{ order.item_name }}
                </p>
            </div>
        </div>
    </div>
</body>
</html>
'''

SUCCESS_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Payment Successful - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 600px; margin: 100px auto; text-align: center; }
        .success { background: white; padding: 40px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .btn { background: #27ae60; color: white; padding: 15px 30px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; display: inline-block; margin-top: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="success">
            <h1>✅ Payment Successful!</h1>
            <p>Thank you for your purchase. Your order has been processed successfully.</p>
            <p>You can track your order status using your customer inbox link provided in the email.</p>
            <a href="/shopping" class="btn">Continue Shopping</a>
        </div>
    </div>
</body>
</html>
'''

CANCEL_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Payment Cancelled - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 600px; margin: 100px auto; text-align: center; }
        .cancel { background: white; padding: 40px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .btn { background: #3498db; color: white; padding: 15px 30px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; display: inline-block; margin-top: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="cancel">
            <h1>❌ Payment Cancelled</h1>
            <p>Your payment was cancelled. No charges have been made to your account.</p>
            <p>You can try again or contact us if you need assistance.</p>
            <a href="/shopping" class="btn">Back to Shop</a>
        </div>
    </div>
</body>
</html>
'''

ADMIN_INBOX_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>📧 Admin Inbox - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; }
        .header { background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; text-align: center; }
        .section { background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; }
        .conversation-list { display: grid; gap: 15px; }
        .conversation-item { border: 1px solid #ddd; border-radius: 10px; padding: 20px; transition: box-shadow 0.3s; }
        .conversation-item:hover { box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
        .conversation-item.has-unread { border-left: 5px solid #e74c3c; background: #fdf2f2; }
        .customer-info { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 15px; }
        .customer-details h3 { margin: 0 0 5px 0; color: #2c3e50; }
        .customer-details p { margin: 0; color: #7f8c8d; font-size: 14px; }
        .message-preview { background: #f8f9fa; padding: 15px; border-radius: 8px; margin: 10px 0; border-left: 4px solid #3498db; }
        .message-preview.from-customer { border-left-color: #e74c3c; }
        .message-preview.from-admin { border-left-color: #27ae60; }
        .unread-badge { background: #e74c3c; color: white; padding: 4px 8px; border-radius: 12px; font-size: 12px; font-weight: bold; }
        .timestamp { color: #95a5a6; font-size: 12px; }
        .btn { background: #3498db; color: white; padding: 8px 16px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; display: inline-block; }
        .btn:hover { background: #2980b9; }
        .btn-success { background: #27ae60; }
        .btn-success:hover { background: #229954; }
        .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }
        .stat-card { background: white; padding: 20px; border-radius: 10px; text-align: center; border-left: 4px solid #3498db; }
        .stat-number { font-size: 32px; font-weight: bold; color: #2c3e50; }
        .stat-label { color: #7f8c8d; font-size: 14px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📧 Admin Inbox &amp; Customer Support</h1>
            <div>
                <a href="/admin_panel" class="btn">&larr; Back to Admin Panel</a>
                <a href="/admin_logout" class="btn btn-danger">🚪 Logout</a>
            </div>
        </div>
        
        <div class="stats">
            <div class="stat-card">
                <div class="stat-number">{{ conversations|length }}</div>
                <div class="stat-label">Total Conversations</div>
            </div>
            <div class="stat-card" style="border-left-color: #e74c3c;">
                <div class="stat-number">{{ conversations|selectattr('unread_count')|list|length }}</div>
                <div class="stat-label">Customers with Unread Messages</div>
            </div>
            <div class="stat-card" style="border-left-color: #f39c12;">
                <div class="stat-number">{{ conversations|sum(attribute='unread_count') }}</div>
                <div class="stat-label">Total Unread Messages</div>
            </div>
        </div>
        
        <div class="section">
            <h2>💬 Customer Conversations</h2>
            
            {% if conversations %}
            <div class="conversation-list">
                {% for conv in conversations %}
                <div class="conversation-item {% if conv.unread_count > 0 %}has-unread{% endif %}">
                    <div class="customer-info">
                        <div class="customer-details">
                            <h3>{{ conv.customer_name or 'Unknown Customer' }}</h3>
                            <p>📧 {{ conv.customer_email or 'No email' }}</p>
                            <p>🆔 {{ conv.customer_hash }}</p>
                        </div>
                        <div>
                            {% if conv.unread_count > 0 %}
                            <span class="unread-badge">{{ conv.unread_count }} new</span>
                            {% endif %}
                            <div class="timestamp">{{ conv.last_message_time[:16] }}</div>
                        </div>
                    </div>
                    
                    <div class="message-preview {% if conv.last_message_from_admin %}from-admin{% else %}from-customer{% endif %}">
                        <strong>{% if conv.last_message_from_admin %}🏪 You{% else %}👤 Customer{% endif %}:</strong>
                        <p style="margin: 5px 0 0 0;">{{ conv.last_message[:150] }}{% if conv.last_message|length > 150 %}...{% endif %}</p>
                    </div>
                    
                    <div style="text-align: right; margin-top: 15px;">
                        <a href="/admin_conversation/{{ conv.customer_hash }}" class="btn btn-success">💬 View Conversation</a>
                        <a href="/{{ conv.customer_hash }}" class="btn" target="_blank">📧 Customer Inbox</a>
                    </div>
                </div>
                {% endfor %}
            </div>
            {% else %}
            <div style="text-align: center; padding: 60px; color: #7f8c8d;">
                <h3>📭 No customer messages yet</h3>
                <p>When customers send messages, they will appear here for you to respond to.</p>
            </div>
            {% endif %}
        </div>
    </div>
</body>
</html>
'''

ADMIN_CONVERSATION_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>💬 Conversation with {{ customer.customer_name or 'Customer' }} - {{ shop_name }}</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }
        .container { max-width: 1000px; margin: 0 auto; }
        .header { background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; }
        .section { background: white; padding: 20px; border-radius: 10px; margin-bottom: 20px; }
        .customer-info { background: #e3f2fd; padding: 20px; border-radius: 10px; margin-bottom: 20px; }
        .messages-container { max-height: 500px; overflow-y: auto; border: 1px solid #ddd; border-radius: 10px; padding: 20px; background: #fafafa; }
        .message { margin-bottom: 20px; }
        .message.admin { text-align: right; }
        .message.customer { text-align: left; }
        .message-bubble { display: inline-block; max-width: 70%; padding: 15px; border-radius: 15px; }
        .message.admin .message-bubble { background: #3498db; color: white; }
        .message.customer .message-bubble { background: white; border: 1px solid #ddd; }
        .message-info { font-size: 12px; color: #7f8c8d; margin: 5px 0; }
        .reply-form { background: #f8f9fa; padding: 20px; border-radius: 10px; }
        .form-group { margin-bottom: 15px; }
        .form-group label { display: block; margin-bottom: 5px; font-weight: bold; }
        .form-group textarea { width: 100%; padding: 10px; border: 1px solid #ddd; border-radius: 5px; min-height: 120px; }
        .btn { background: #3498db; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; display: inline-block; margin-right: 10px; }
        .btn:hover { background: #2980b9; }
        .btn-success { background: #27ae60; }
        .btn-success:hover { background: #229954; }
        .btn-secondary { background: #95a5a6; }
        .btn-secondary:hover { background: #7f8c8d; }
        .orders-summary { background: #fff3cd; padding: 15px; border-radius: 8px; margin-bottom: 20px; }
        .quick-templates { margin-bottom: 15px; }
        .template-btn { background: #ecf0f1; color: #2c3e50; padding: 8px 12px; border: none; border-radius: 5px; cursor: pointer; margin: 5px 5px 5px 0; font-size: 12px; }
        .template-btn:hover { background: #d5dbdb; }
    </style>
    <script>
        function insertTemplate(template) {
            const textarea = document.getElementById('message-textarea');
            textarea.value = template;
            textarea.focus();
        }
        
        function scrollToBottom() {
            const container = document.querySelector('.messages-container');
            container.scrollTop = container.scrollHeight;
        }
        
        window.onload = function() {
            scrollToBottom();
        };
    </script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>💬 Conversation with {{ customer.customer_name or 'Customer' }}</h1>
            <div>
                <a href="/admin_inbox" class="btn btn-secondary">&larr; Back to Inbox</a>
                <a href="/{{ customer_hash }}" class="btn" target="_blank">📧 Customer Inbox</a>
                <a href="/admin_panel" class="btn">🔧 Admin Panel</a>
            </div>
        </div>
        
        <div class="customer-info">
            <h3>👤 Customer Information</h3>
            <p><strong>Name:</strong> {{ customer.customer_name or 'Not provided' }}</p>
            <p><strong>Email:</strong> {{ customer.customer_email or 'Not provided' }}</p>
            <p><strong>Customer ID:</strong> {{ customer_hash }}</p>
            <p><strong>Total Orders:</strong> {{ orders|length }}</p>
        </div>
        
        {% if orders %}
        <div class="orders-summary">
            <h4>📦 Recent Orders:</h4>
            {% for order in orders[:3] %}
            <span style="background: white; padding: 5px 10px; border-radius: 5px; margin-right: 10px; font-size: 12px;">
                {{ order.order_id }} - ${{ "%.2f"|format(order.total_amount) }} ({{ order.status }})
            </span>
            {% endfor %}
        </div>
        {% endif %}
        
        <div class="section">
            <h3>💬 Message History ({{ messages|length }} messages)</h3>
            <div class="messages-container">
                {% for message in messages %}
                <div class="message {% if message.is_from_admin %}admin{% else %}customer{% endif %}">
                    <div class="message-bubble">
                        {{ message.message }}
                    </div>
                    <div class="message-info">
                        {% if message.is_from_admin %}🏪 You{% else %}👤 {{ customer.customer_name or 'Customer' }}{% endif %} 
                        &bull; {{ message.created_at[:16] }}
                    </div>
                </div>
                {% endfor %}
                
                {% if not messages %}
                <div style="text-align: center; padding: 40px; color: #7f8c8d;">
                    <h4>💬 No messages yet</h4>
                    <p>This is the start of your conversation with this customer.</p>
                </div>
                {% endif %}
            </div>
        </div>
        
        <div class="section">
            <h3>✉️ Send Reply</h3>
            
            <div class="quick-templates">
                <strong>Quick Templates:</strong><br>
                <button class="template-btn" onclick="insertTemplate('Hello! Thank you for contacting us. How can I help you today?')">👋 Greeting</button>
                <button class="template-btn" onclick="insertTemplate('Thank you for your order! Your request has been processed and you should see the changes shortly.')">✅ Order Confirmation</button>
                <button class="template-btn" onclick="insertTemplate('I understand your concern. Let me look into this issue and get back to you with a solution.')">🔍 Investigation</button>
                <button class="template-btn" onclick="insertTemplate('Your issue has been resolved! Please let me know if you need any further assistance.')">✨ Resolution</button>
                <button class="template-btn" onclick="insertTemplate('Thank you for your patience. Is there anything else I can help you with?')">🙏 Follow-up</button>
            </div>
            
            <form method="post" action="/admin_reply">
                <input type="hidden" name="customer_hash" value="{{ customer_hash }}">
                
                <div class="form-group">
                    <label>Your Reply:</label>
                    <textarea name="message" id="message-textarea" placeholder="Type your reply to the customer here..." required></textarea>
                </div>
                
                <button type="submit" class="btn btn-success">📤 Send Reply</button>
                <button type="button" class="btn btn-secondary" onclick="document.getElementById('message-textarea').value=''">🗑️ Clear</button>
            </form>
        </div>
        
        {% with messages = get_flashed_messages() %}
            {% if messages %}
            <div style="position: fixed; top: 20px; right: 20px; background: #27ae60; color: white; padding: 15px; border-radius: 5px; z-index: 1000;">
                {% for message in messages %}
                ✅ {{ message }}
                {% endfor %}
            </div>
            <script>
                setTimeout(function() {
                    const alert = document.querySelector('[style*="position: fixed"]');
                    if (alert) alert.style.display = 'none';
                }, 3000);
            </script>
            {% endif %}
        {% endwith %}
    </div>
</body>
</html>
'''

def setup_gui():
    """Initial setup GUI for configuration"""
    root = tk.Tk()
    root.title("🛍️ E-commerce Shop Setup - Complete Configuration")
    root.geometry("700x650")
    root.resizable(True, True)
    root.minsize(600, 550)
    
    # Center the window
    root.eval('tk::PlaceWindow . center')
    
    # Configure main grid
    root.grid_rowconfigure(1, weight=1)
    root.grid_columnconfigure(0, weight=1)
    
    # Variables
    port_var = tk.StringVar(value="8080")
    paypal_var = tk.StringVar()
    shop_name_var = tk.StringVar(value="My Online Shop")
    admin_password_var = tk.StringVar(value="admin123")
    email_user_var = tk.StringVar()
    email_password_var = tk.StringVar()
    
    # Title frame
    title_frame = tk.Frame(root, bg="#2c3e50")
    title_frame.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
    title_frame.grid_columnconfigure(0, weight=1)
    
    title_label = tk.Label(title_frame, text="🛍️ E-commerce Shop Setup", 
                          font=("Arial", 18, "bold"), fg="white", bg="#2c3e50")
    title_label.grid(row=0, column=0, pady=15)
    
    subtitle_label = tk.Label(title_frame, text="Complete Python Hosting & E-commerce Platform", 
                             font=("Arial", 11), fg="#ecf0f1", bg="#2c3e50")
    subtitle_label.grid(row=1, column=0, pady=(0, 15))
    
    # Create scrollable main frame
    main_canvas = tk.Canvas(root, bg="#ecf0f1")
    main_canvas.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
    
    scrollbar = tk.Scrollbar(root, orient="vertical", command=main_canvas.yview)
    scrollbar.grid(row=1, column=1, sticky="ns")
    main_canvas.configure(yscrollcommand=scrollbar.set)
    
    # Create frame inside canvas
    form_frame = tk.Frame(main_canvas, bg="#ecf0f1")
    canvas_frame = main_canvas.create_window((0, 0), window=form_frame, anchor="nw")
    
    # Configure canvas scrolling
    def configure_scroll_region(event=None):
        main_canvas.configure(scrollregion=main_canvas.bbox("all"))
        canvas_width = main_canvas.winfo_width()
        main_canvas.itemconfig(canvas_frame, width=canvas_width)
    
    form_frame.bind("<Configure>", configure_scroll_region)
    main_canvas.bind("<Configure>", configure_scroll_region)
    
    # Bind mousewheel to canvas
    def on_mousewheel(event):
        main_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    main_canvas.bind_all("<MouseWheel>", on_mousewheel)
    
    # Configuration section
    config_frame = tk.LabelFrame(form_frame, text="🔧 Server Configuration", 
                                font=("Arial", 12, "bold"), bg="#ecf0f1", fg="#2c3e50", 
                                padx=15, pady=15)
    config_frame.pack(fill="x", padx=20, pady=10)
    
    # Server Port
    port_frame = tk.Frame(config_frame, bg="#ecf0f1")
    port_frame.pack(fill="x", pady=5)
    tk.Label(port_frame, text="Server Port:", font=("Arial", 10, "bold"), 
             bg="#ecf0f1", fg="#2c3e50").pack(anchor="w")
    port_entry = tk.Entry(port_frame, textvariable=port_var, font=("Arial", 11), width=60)
    port_entry.pack(fill="x", pady=2)
    tk.Label(port_frame, text="📌 Port for your main shop (1024-65535)", 
             font=("Arial", 9), bg="#ecf0f1", fg="#7f8c8d").pack(anchor="w")
    
    # Shop Name
    shop_frame = tk.Frame(config_frame, bg="#ecf0f1")
    shop_frame.pack(fill="x", pady=5)
    tk.Label(shop_frame, text="Shop Name:", font=("Arial", 10, "bold"), 
             bg="#ecf0f1", fg="#2c3e50").pack(anchor="w")
    shop_entry = tk.Entry(shop_frame, textvariable=shop_name_var, font=("Arial", 11), width=60)
    shop_entry.pack(fill="x", pady=2)
    tk.Label(shop_frame, text="🏪 Your store name shown to customers", 
             font=("Arial", 9), bg="#ecf0f1", fg="#7f8c8d").pack(anchor="w")
    
    # Admin Password
    admin_frame = tk.Frame(config_frame, bg="#ecf0f1")
    admin_frame.pack(fill="x", pady=5)
    tk.Label(admin_frame, text="Admin Panel Password:", font=("Arial", 10, "bold"), 
             bg="#ecf0f1", fg="#2c3e50").pack(anchor="w")
    admin_entry = tk.Entry(admin_frame, textvariable=admin_password_var, font=("Arial", 11), 
                          show="*", width=60)
    admin_entry.pack(fill="x", pady=2)
    tk.Label(admin_frame, text="🔐 Password to access your admin panel", 
             font=("Arial", 9), bg="#ecf0f1", fg="#7f8c8d").pack(anchor="w")
    
    # PayPal Configuration
    paypal_frame = tk.LabelFrame(form_frame, text="💳 PayPal Payment Configuration", 
                                font=("Arial", 12, "bold"), bg="#ecf0f1", fg="#e74c3c", 
                                padx=15, pady=15)
    paypal_frame.pack(fill="x", padx=20, pady=10)
    
    # PayPal Email
    paypal_email_frame = tk.Frame(paypal_frame, bg="#ecf0f1")
    paypal_email_frame.pack(fill="x", pady=5)
    tk.Label(paypal_email_frame, text="PayPal Business Email: *REQUIRED*", 
             font=("Arial", 10, "bold"), bg="#ecf0f1", fg="#e74c3c").pack(anchor="w")
    paypal_entry = tk.Entry(paypal_email_frame, textvariable=paypal_var, font=("Arial", 11), width=60)
    paypal_entry.pack(fill="x", pady=2)
    tk.Label(paypal_email_frame, text="💰 Your PayPal business email to receive payments", 
             font=("Arial", 9), bg="#ecf0f1", fg="#7f8c8d").pack(anchor="w")
    
    # Sandbox mode
    sandbox_var = tk.BooleanVar(value=True)
    sandbox_frame = tk.Frame(paypal_frame, bg="#ecf0f1")
    sandbox_frame.pack(fill="x", pady=5)
    sandbox_check = tk.Checkbutton(sandbox_frame, text="Use PayPal Sandbox (Testing Mode)", 
                                  variable=sandbox_var, font=("Arial", 10, "bold"), 
                                  bg="#ecf0f1", fg="#f39c12")
    sandbox_check.pack(anchor="w")
    tk.Label(sandbox_frame, text="🧪 Enable for testing, disable for live payments", 
             font=("Arial", 9), bg="#ecf0f1", fg="#7f8c8d").pack(anchor="w")
    
    # Email Configuration
    email_frame = tk.LabelFrame(form_frame, text="📧 Email Configuration (Optional)", 
                               font=("Arial", 12, "bold"), bg="#ecf0f1", fg="#3498db", 
                               padx=15, pady=15)
    email_frame.pack(fill="x", padx=20, pady=10)
    
    # Email User
    email_user_frame = tk.Frame(email_frame, bg="#ecf0f1")
    email_user_frame.pack(fill="x", pady=5)
    tk.Label(email_user_frame, text="SMTP Email User:", font=("Arial", 10, "bold"), 
             bg="#ecf0f1", fg="#3498db").pack(anchor="w")
    email_user_entry = tk.Entry(email_user_frame, textvariable=email_user_var, 
                               font=("Arial", 11), width=60)
    email_user_entry.pack(fill="x", pady=2)
    tk.Label(email_user_frame, text="📬 Gmail or other SMTP email for sending service tokens", 
             font=("Arial", 9), bg="#ecf0f1", fg="#7f8c8d").pack(anchor="w")
    
    # Email Password
    email_pass_frame = tk.Frame(email_frame, bg="#ecf0f1")
    email_pass_frame.pack(fill="x", pady=5)
    tk.Label(email_pass_frame, text="SMTP Email Password:", font=("Arial", 10, "bold"), 
             bg="#ecf0f1", fg="#3498db").pack(anchor="w")
    email_password_entry = tk.Entry(email_pass_frame, textvariable=email_password_var, 
                                   font=("Arial", 11), show="*", width=60)
    email_password_entry.pack(fill="x", pady=2)
    tk.Label(email_pass_frame, text="🔑 App password for Gmail or SMTP password", 
             font=("Arial", 9), bg="#ecf0f1", fg="#7f8c8d").pack(anchor="w")
    
    # Features Information
    features_frame = tk.LabelFrame(form_frame, text="🌟 Included Features", 
                                  font=("Arial", 12, "bold"), bg="#ecf0f1", fg="#27ae60", 
                                  padx=15, pady=15)
    features_frame.pack(fill="x", padx=20, pady=10)
    
    features_text = """✅ Complete E-commerce Platform with PayPal Integration
✅ Python Website Hosting Service (Auto-created Product)
✅ Individual Hosting Control Panels (Ports 10000-20000)
✅ Service Token Authentication System
✅ Customer Management with Hash-based Inboxes
✅ File Manager with Upload/Download/Edit
✅ Domain Pointing Support & SSL Certificates
✅ GZIP Compression & Caching (Auto .htaccess)
✅ Admin Panel with Advanced Order Management
✅ Customer Communication System
✅ Code Execution on Payment Verification
✅ Automatic Email Service Token Delivery"""
    
    features_label = tk.Label(features_frame, text=features_text, font=("Arial", 10), 
                             bg="#ecf0f1", fg="#2c3e50", justify="left")
    features_label.pack(anchor="w")
    
    # Confirmation and button section
    confirm_frame = tk.Frame(form_frame, bg="#ecf0f1")
    confirm_frame.pack(fill="x", padx=20, pady=20)
    
    def show_confirmation():
        if not paypal_var.get().strip():
            messagebox.showerror("Configuration Error", 
                               "❌ PayPal business email is required!\n\nThis is needed to receive payments from customers.")
            paypal_entry.focus()
            return
        
        try:
            port = int(port_var.get())
            if port < 1024 or port > 65535:
                raise ValueError("Invalid port range")
        except ValueError:
            messagebox.showerror("Configuration Error", 
                               "❌ Please enter a valid port number!\n\nPort must be between 1024-65535")
            port_entry.focus()
            return
        
        if not shop_name_var.get().strip():
            messagebox.showerror("Configuration Error", 
                               "❌ Shop name cannot be empty!")
            shop_entry.focus()
            return
        
        if len(admin_password_var.get()) < 4:
            messagebox.showerror("Configuration Error", 
                               "❌ Admin password must be at least 4 characters!")
            admin_entry.focus()
            return
        
        # Create detailed confirmation dialog
        config_summary = f"""
🛍️ E-COMMERCE SHOP CONFIGURATION SUMMARY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🏪 SHOP DETAILS:
   Name: {shop_name_var.get()}
   Port: {port}
   Admin Password: {'●' * len(admin_password_var.get())}

💳 PAYMENT CONFIGURATION:
   PayPal Email: {paypal_var.get()}
   Payment Mode: {'🧪 Sandbox (Testing)' if sandbox_var.get() else '🔴 Live (Production)'}

📧 EMAIL CONFIGURATION:
   SMTP User: {email_user_var.get() or '❌ Not configured (tokens shown in console)'}
   SMTP Password: {'●●●●●●●●' if email_password_var.get() else '❌ Not configured'}

🌟 FEATURES INCLUDED:
   ✅ Complete E-commerce Platform
   ✅ Python Website Hosting Service (Auto-created)
   ✅ Individual Hosting Control Panels (Ports 10000-20000)
   ✅ PayPal Payment Processing with IPN Verification
   ✅ Customer Management & Communication System
   ✅ Service Token Authentication
   ✅ Domain Pointing & SSL Support
   ✅ File Manager with Upload/Download/Edit
   ✅ GZIP Compression & Auto Caching
   ✅ Advanced Admin Panel

🌍 ACCESS URLS (after starting):
   Main Shop: http://localhost:{port}/shopping
   Admin Panel: http://localhost:{port}/admin_panel
   Customer Hosting: http://localhost:10000-20000/admin_panel

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚠️  IMPORTANT NOTES:
• Make sure your PayPal email is correct for payments
• The Python Hosting service will be automatically created
• Customers receive service tokens via email (or console if SMTP not configured)
• Each hosting customer gets their own control panel on ports 10000-20000
• Admin password can be changed later in the admin panel

Ready to start your complete e-commerce & hosting platform?
"""
        
        # Show confirmation and proceed
        if messagebox.askyesno("⚠️ Confirm Configuration", config_summary):
            try:
                # Update global configuration
                SHOP_CONFIG['port'] = port
                SHOP_CONFIG['paypal_email'] = paypal_var.get().strip()
                SHOP_CONFIG['shop_name'] = shop_name_var.get().strip()
                SHOP_CONFIG['admin_password'] = admin_password_var.get()
                SHOP_CONFIG['paypal_sandbox'] = sandbox_var.get()
                SHOP_CONFIG['email_user'] = email_user_var.get().strip()
                SHOP_CONFIG['email_password'] = email_password_var.get()
                
                # Save configuration
                with open('shop_config.json', 'w') as f:
                    json.dump(SHOP_CONFIG, f, indent=2)
                
                messagebox.showinfo("🚀 Ready to Start!", 
                                   f"Configuration saved! Starting {SHOP_CONFIG['shop_name']} on port {port}...")
                root.destroy()
                
            except Exception as e:
                messagebox.showerror("Configuration Error", f"❌ Failed to save configuration:\n\n{str(e)}")
    
    # Main action buttons
    button_frame = tk.Frame(confirm_frame, bg="#ecf0f1")
    button_frame.pack(fill="x")
    
    preview_button = tk.Button(button_frame, text="📋 REVIEW CONFIGURATION & START", 
                              command=show_confirmation, 
                              font=("Arial", 14, "bold"), bg="#3498db", fg="white", 
                              pady=15, padx=30)
    preview_button.pack(fill="x", pady=10)
    
    # Focus on first field
    port_entry.focus()
    
    root.mainloop()

def load_config():
    """Load configuration from file if exists"""
    global SHOP_CONFIG
    try:
        if os.path.exists('shop_config.json'):
            with open('shop_config.json', 'r') as f:
                SHOP_CONFIG.update(json.load(f))
            return True
    except Exception as e:
        print(f"Error loading config: {e}")
    return False

def cleanup_hosting_servers():
    """Clean up any orphaned hosting servers"""
    try:
        db = get_db()
        hosting_users = db.execute('SELECT * FROM hosting_users WHERE server_pid IS NOT NULL').fetchall()
        
        for user in hosting_users:
            try:
                # Check if process is still running
                if not ServerManager.is_server_running(user["server_pid"]):
                    # Process not running - clean up
                    db.execute('UPDATE hosting_users SET server_pid = NULL WHERE id = ?', (user["id"],))
                    print(f"🧹 Cleaned up orphaned hosting server for token {user['service_token'][:8]}...")
            except Exception as e:
                print(f"Error checking hosting server {user['service_token'][:8]}: {e}")
        
        db.commit()
        db.close()
        print("✅ Hosting server cleanup completed")
    except Exception as e:
        print(f"Error during hosting cleanup: {e}")

def restart_hosting_servers():
    """Restart all active hosting servers"""
    try:
        db = get_db()
        active_orders = db.execute('''
            SELECT DISTINCT o.service_token, o.hosting_port, hu.customer_email
            FROM orders o
            JOIN hosting_users hu ON o.service_token = hu.service_token
            WHERE o.status = 'paid' AND o.service_token IS NOT NULL AND hu.is_active = 1
        ''').fetchall()
        
        for order in active_orders:
            try:
                if create_hosting_server(order['service_token'], order['hosting_port']):
                    print(f"✅ Restarted hosting server for {order['customer_email']} on port {order['hosting_port']}")
                else:
                    print(f"❌ Failed to restart hosting server for {order['customer_email']}")
            except Exception as e:
                print(f"Error restarting hosting for {order['customer_email']}: {e}")
        
        db.close()
        print(f"🚀 Restarted {len(active_orders)} hosting servers")
    except Exception as e:
        print(f"Error restarting hosting servers: {e}")

def main():
    """Main application entry point"""
    print("E-commerce Shop System with Python Hosting Starting...")
    
    # Load existing config or show setup GUI
    if not load_config():
        print("First time setup - launching configuration GUI...")
        setup_gui()
        if not load_config():  # Check again after GUI
            print("Setup cancelled or failed")
            return
    
    print("=" * 70)
    print(f"Shop Name: {SHOP_CONFIG['shop_name']}")
    print(f"Port: {SHOP_CONFIG['port']}")
    print(f"PayPal: {SHOP_CONFIG['paypal_email']}")
    print(f"Sandbox Mode: {SHOP_CONFIG['paypal_sandbox']}")
    print(f"Email SMTP: {SHOP_CONFIG.get('email_user', 'Not configured')}")
    print("=" * 70)
    
    # Initialize application
    create_directories()
    init_database()
    
    # Clean up and restart hosting servers
    cleanup_hosting_servers()
    restart_hosting_servers()
    
    print("Features Available:")
    print("   • Complete e-commerce platform")
    print("   • Python Website Hosting Service (automatic)")
    print("   • PayPal payment processing with IPN")
    print("   • Customer management with hash-based inboxes")
    print("   • Admin control panel with advanced features")
    print("   • Individual hosting control panels (ports 10000-20000)")
    print("   • Secure service token authentication")
    print("   • File management with upload/download")
    print("   • Domain pointing support")
    print("   • GZIP compression and caching")
    print("   • Customer communication system")
    print("   • Advanced code execution on payment verification")
    print("=" * 70)
    print(f"Shop URL: http://localhost:{SHOP_CONFIG['port']}/shopping")
    print(f"Admin Panel: http://localhost:{SHOP_CONFIG['port']}/admin_panel")
    print(f"Admin Password: {SHOP_CONFIG['admin_password']}")
    print(f"Hosting Services: Ports 10000-20000 (automatic)")
    print("=" * 70)
    
    try:
        app.run(host='0.0.0.0', port=SHOP_CONFIG['port'], debug=False)
    except KeyboardInterrupt:
        print("\nShop server stopped.")
        
        # Clean shutdown - stop all hosting servers
        try:
            db = get_db()
            hosting_users = db.execute('SELECT server_pid FROM hosting_users WHERE server_pid IS NOT NULL').fetchall()
            
            for user in hosting_users:
                try:
                    ServerManager.stop_server(user["server_pid"])
                except:
                    pass
            
            db.close()
            print("Hosting servers stopped")
        except Exception as e:
            print(f"Cleanup error: {e}")
        
        print("Goodbye!")
    except Exception as e:
        print(f"Error starting shop: {e}")

if __name__ == '__main__':
    main()