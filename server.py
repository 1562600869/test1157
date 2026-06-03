#!/usr/bin/env python3
import sqlite3
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import date, datetime

DB_FILE = 'club.db'

VALID_EQUIPMENT_TYPES = ['单人艇', '双人艇', '浆板', '救生衣', '桨', '其他']
VALID_EQUIPMENT_STATUS = ['可借', '借出', '维修', '报废']
VALID_MEMBER_LEVELS = ['入门', '初级', '中级', '高级']

def validate_equipment_type(value):
    if value not in VALID_EQUIPMENT_TYPES:
        raise ValueError(f'装备类型必须是: {", ".join(VALID_EQUIPMENT_TYPES)}')
    return True

def validate_equipment_status(value):
    if value not in VALID_EQUIPMENT_STATUS:
        raise ValueError(f'装备状态必须是: {", ".join(VALID_EQUIPMENT_STATUS)}')
    return True

def validate_member_level(value):
    if value not in VALID_MEMBER_LEVELS:
        raise ValueError(f'会员等级必须是: {", ".join(VALID_MEMBER_LEVELS)}')
    return True

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS equipment
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  type TEXT NOT NULL,
                  status TEXT NOT NULL DEFAULT '可借')''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS members
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  nickname TEXT NOT NULL,
                  phone TEXT NOT NULL,
                  level TEXT NOT NULL)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS borrow_records
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  member_id INTEGER NOT NULL,
                  equipment_id INTEGER NOT NULL,
                  borrow_date TEXT NOT NULL,
                  return_date TEXT,
                  FOREIGN KEY (member_id) REFERENCES members(id),
                  FOREIGN KEY (equipment_id) REFERENCES equipment(id))''')
    
    conn.commit()
    conn.close()

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

class RequestHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path == '/' or path == '/index.html':
            self.serve_file('index.html', 'text/html; charset=utf-8')
        elif path == '/app.js':
            self.serve_file('app.js', 'application/javascript; charset=utf-8')
        elif path == '/style.css':
            self.serve_file('style.css', 'text/css; charset=utf-8')
        elif path == '/api/equipment':
            self.get_equipment()
        elif path == '/api/members':
            self.get_members()
        elif path == '/api/borrow-records':
            self.get_borrow_records()
        elif path == '/api/overdue-records':
            self.get_overdue_records()
        elif path == '/api/monthly-stats':
            self.get_monthly_stats()
        else:
            self.send_json({'error': 'Not found'}, 404)

    def serve_file(self, filename, content_type):
        if os.path.exists(filename):
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.end_headers()
            with open(filename, 'rb') as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.end_headers()

    def get_equipment(self):
        conn = get_db_connection()
        items = conn.execute('SELECT * FROM equipment ORDER BY id DESC').fetchall()
        conn.close()
        self.send_json([dict(item) for item in items])

    def get_members(self):
        conn = get_db_connection()
        items = conn.execute('SELECT * FROM members ORDER BY id DESC').fetchall()
        conn.close()
        self.send_json([dict(item) for item in items])

    def get_borrow_records(self):
        today = date.today().isoformat()
        conn = get_db_connection()
        items = conn.execute('''
            SELECT br.*, m.nickname, e.name as equipment_name, e.type as equipment_type,
                   CASE WHEN br.return_date IS NULL 
                        THEN CAST(julianday(?) - julianday(br.borrow_date) AS INTEGER)
                        ELSE 0 
                   END as overdue_days
            FROM borrow_records br
            JOIN members m ON br.member_id = m.id
            JOIN equipment e ON br.equipment_id = e.id
            ORDER BY br.id DESC
        ''', (today,)).fetchall()
        conn.close()
        result = []
        for item in items:
            d = dict(item)
            d['overdue_days'] = d['overdue_days'] if d['overdue_days'] > 0 else 0
            result.append(d)
        self.send_json(result)

    def get_overdue_records(self):
        today = date.today().isoformat()
        conn = get_db_connection()
        items = conn.execute('''
            SELECT br.*, m.nickname, e.name as equipment_name, e.type as equipment_type,
                   julianday(?) - julianday(br.borrow_date) as overdue_days
            FROM borrow_records br
            JOIN members m ON br.member_id = m.id
            JOIN equipment e ON br.equipment_id = e.id
            WHERE br.return_date IS NULL AND julianday(?) - julianday(br.borrow_date) > 7
            ORDER BY overdue_days DESC
        ''', (today, today)).fetchall()
        conn.close()
        result = []
        for item in items:
            d = dict(item)
            d['overdue_days'] = int(d['overdue_days'])
            result.append(d)
        self.send_json(result)

    def get_monthly_stats(self):
        today = date.today()
        month_start = today.replace(day=1).isoformat()
        conn = get_db_connection()
        items = conn.execute('''
            SELECT e.type, COUNT(*) as count
            FROM borrow_records br
            JOIN equipment e ON br.equipment_id = e.id
            WHERE br.borrow_date >= ?
            GROUP BY e.type
        ''', (month_start,)).fetchall()
        conn.close()
        self.send_json([dict(item) for item in items])

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}
        
        if path == '/api/equipment':
            self.create_equipment(data)
        elif path == '/api/members':
            self.create_member(data)
        elif path == '/api/borrow':
            self.create_borrow(data)
        elif path == '/api/return':
            self.return_equipment(data)
        else:
            self.send_json({'error': 'Not found'}, 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}
        
        if path.startswith('/api/equipment/'):
            eq_id = int(path.split('/')[-1])
            self.update_equipment(eq_id, data)
        elif path.startswith('/api/members/'):
            member_id = int(path.split('/')[-1])
            self.update_member(member_id, data)
        else:
            self.send_json({'error': 'Not found'}, 404)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path.startswith('/api/equipment/'):
            eq_id = int(path.split('/')[-1])
            self.delete_equipment(eq_id)
        elif path.startswith('/api/members/'):
            member_id = int(path.split('/')[-1])
            self.delete_member(member_id)
        else:
            self.send_json({'error': 'Not found'}, 404)

    def create_equipment(self, data):
        try:
            validate_equipment_type(data['type'])
            status = data.get('status', '可借')
            validate_equipment_status(status)
        except ValueError as e:
            self.send_json({'error': str(e)}, 400)
            return
        
        conn = get_db_connection()
        cursor = conn.execute('INSERT INTO equipment (name, type, status) VALUES (?, ?, ?)',
                              (data['name'], data['type'], status))
        conn.commit()
        eq_id = cursor.lastrowid
        item = conn.execute('SELECT * FROM equipment WHERE id = ?', (eq_id,)).fetchone()
        conn.close()
        self.send_json(dict(item), 201)

    def update_equipment(self, eq_id, data):
        try:
            validate_equipment_type(data['type'])
            validate_equipment_status(data['status'])
        except ValueError as e:
            self.send_json({'error': str(e)}, 400)
            return
        
        conn = get_db_connection()
        conn.execute('UPDATE equipment SET name = ?, type = ?, status = ? WHERE id = ?',
                    (data['name'], data['type'], data['status'], eq_id))
        conn.commit()
        item = conn.execute('SELECT * FROM equipment WHERE id = ?', (eq_id,)).fetchone()
        conn.close()
        if item:
            self.send_json(dict(item))
        else:
            self.send_json({'error': 'Not found'}, 404)

    def delete_equipment(self, eq_id):
        conn = get_db_connection()
        conn.execute('DELETE FROM equipment WHERE id = ?', (eq_id,))
        conn.commit()
        conn.close()
        self.send_json({'success': True})

    def create_member(self, data):
        try:
            validate_member_level(data['level'])
        except ValueError as e:
            self.send_json({'error': str(e)}, 400)
            return
        
        conn = get_db_connection()
        cursor = conn.execute('INSERT INTO members (nickname, phone, level) VALUES (?, ?, ?)',
                              (data['nickname'], data['phone'], data['level']))
        conn.commit()
        member_id = cursor.lastrowid
        item = conn.execute('SELECT * FROM members WHERE id = ?', (member_id,)).fetchone()
        conn.close()
        self.send_json(dict(item), 201)

    def update_member(self, member_id, data):
        try:
            validate_member_level(data['level'])
        except ValueError as e:
            self.send_json({'error': str(e)}, 400)
            return
        
        conn = get_db_connection()
        conn.execute('UPDATE members SET nickname = ?, phone = ?, level = ? WHERE id = ?',
                    (data['nickname'], data['phone'], data['level'], member_id))
        conn.commit()
        item = conn.execute('SELECT * FROM members WHERE id = ?', (member_id,)).fetchone()
        conn.close()
        if item:
            self.send_json(dict(item))
        else:
            self.send_json({'error': 'Not found'}, 404)

    def delete_member(self, member_id):
        conn = get_db_connection()
        conn.execute('DELETE FROM members WHERE id = ?', (member_id,))
        conn.commit()
        conn.close()
        self.send_json({'success': True})

    def create_borrow(self, data):
        conn = get_db_connection()
        try:
            active = conn.execute('''
                SELECT * FROM borrow_records 
                WHERE equipment_id = ? AND return_date IS NULL
            ''', (data['equipment_id'],)).fetchone()
            
            if active:
                self.send_json({'error': '该装备已被借出'}, 400)
                return
            
            borrow_date = date.today().isoformat()
            conn.execute('''
                INSERT INTO borrow_records (member_id, equipment_id, borrow_date)
                VALUES (?, ?, ?)
            ''', (data['member_id'], data['equipment_id'], borrow_date))
            
            conn.execute('UPDATE equipment SET status = ? WHERE id = ?',
                        ('借出', data['equipment_id']))
            
            conn.commit()
            self.send_json({'success': True})
        except Exception as e:
            conn.rollback()
            self.send_json({'error': str(e)}, 400)
        finally:
            conn.close()

    def return_equipment(self, data):
        conn = get_db_connection()
        try:
            return_date = date.today().isoformat()
            
            record = conn.execute('''
                SELECT equipment_id FROM borrow_records 
                WHERE id = ? AND return_date IS NULL
            ''', (data['record_id'],)).fetchone()
            
            if record:
                conn.execute('''
                    UPDATE borrow_records SET return_date = ?
                    WHERE id = ? AND return_date IS NULL
                ''', (return_date, data['record_id']))
                
                conn.execute('UPDATE equipment SET status = ? WHERE id = ?',
                            ('可借', record['equipment_id']))
                
                conn.commit()
                self.send_json({'success': True})
            else:
                conn.rollback()
                self.send_json({'error': '借用记录不存在或已归还'}, 400)
        except Exception as e:
            conn.rollback()
            self.send_json({'error': str(e)}, 400)
        finally:
            conn.close()

if __name__ == '__main__':
    init_db()
    server = HTTPServer(('localhost', 6173), RequestHandler)
    print('Server running at http://localhost:6173')
    server.serve_forever()
