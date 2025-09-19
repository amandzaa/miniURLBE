from flask import Flask, request, jsonify, redirect
from flask_cors import CORS
import sqlite3
import string
import random
from datetime import datetime
import os

app = Flask(__name__)
# Enable CORS for all routes (adjust origins if you need to restrict)
CORS(app)

# Database configuration
DATABASE = 'url_shortener.db'

def get_db_connection():
    """Create a database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """Initialize the database with required tables"""
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_url TEXT NOT NULL,
            short_code TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            click_count INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def generate_short_code(length=6):
    """Generate a random short code"""
    characters = string.ascii_letters + string.digits
    return ''.join(random.choice(characters) for _ in range(length))

def is_valid_url(url):
    """Basic URL validation"""
    return url.startswith(('http://', 'https://'))

@app.route('/shorten', methods=['POST'])
def shorten_url():
    """API to shorten a URL"""
    try:
        data = request.get_json()
        
        if not data or 'url' not in data:
            return jsonify({'error': 'URL is required'}), 400
        
        original_url = data['url'].strip()
        
        if not original_url:
            return jsonify({'error': 'URL cannot be empty'}), 400
        
        if not is_valid_url(original_url):
            return jsonify({'error': 'Invalid URL format. URL must start with http:// or https://'}), 400
        
        conn = get_db_connection()
        
        # Check if URL already exists
        existing = conn.execute(
            'SELECT short_code FROM urls WHERE original_url = ?', 
            (original_url,)
        ).fetchone()
        
        if existing:
            conn.close()
            return jsonify({
                'short_code': existing['short_code'],
                'short_url': f"{request.host_url}{existing['short_code']}",
                'original_url': original_url
            }), 200
        
        # Generate unique short code
        while True:
            short_code = generate_short_code()
            existing_code = conn.execute(
                'SELECT id FROM urls WHERE short_code = ?', 
                (short_code,)
            ).fetchone()
            if not existing_code:
                break
        
        # Insert new URL
        conn.execute(
            'INSERT INTO urls (original_url, short_code) VALUES (?, ?)',
            (original_url, short_code)
        )
        conn.commit()
        conn.close()
        
        return jsonify({
            'short_code': short_code,
            'short_url': f"{request.host_url}{short_code}",
            'original_url': original_url
        }), 201
        
    except Exception as e:
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/<short_code>')
def redirect_url(short_code):
    """API to redirect short URL to original URL"""
    try:
        conn = get_db_connection()
        
        # Get the original URL and increment click count
        url_record = conn.execute(
            'SELECT original_url FROM urls WHERE short_code = ?', 
            (short_code,)
        ).fetchone()
        
        if not url_record:
            conn.close()
            return jsonify({'error': 'Short code not found'}), 404
        
        # Increment click count
        conn.execute(
            'UPDATE urls SET click_count = click_count + 1 WHERE short_code = ?',
            (short_code,)
        )
        conn.commit()
        conn.close()
        
        return redirect(url_record['original_url'])
        
    except Exception as e:
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/stats/<short_code>')
def get_stats(short_code):
    """Get statistics for a short URL"""
    try:
        conn = get_db_connection()
        
        stats = conn.execute(
            'SELECT original_url, short_code, created_at, click_count FROM urls WHERE short_code = ?',
            (short_code,)
        ).fetchone()
        
        conn.close()
        
        if not stats:
            return jsonify({'error': 'Short code not found'}), 404
        
        return jsonify({
            'short_code': stats['short_code'],
            'original_url': stats['original_url'],
            'created_at': stats['created_at'],
            'click_count': stats['click_count']
        })
        
    except Exception as e:
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

@app.route('/', methods=['GET'])
def index():
    """Index route with basic API usage information"""
    return jsonify({
        'name': 'Mini URL Shortener API',
        'version': '1.0',
        'endpoints': {
            'POST /shorten': {
                'description': 'Create a short URL',
                'content_type': 'application/json',
                'body_example': {'url': 'https://example.com'}
            },
            'GET /<short_code>': 'Redirects to the original URL',
            'GET /stats/<short_code>': 'Returns stats for the short URL',
            'GET /health': 'Health check'
        }
    })

if __name__ == '__main__':
    # Initialize database on startup
    init_database()
    
    # Run the application
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', '5000'))
    app.run(debug=True, host=host, port=port)