from flask import Flask, render_template, request, redirect
import sqlite3
from datetime import datetime

app = Flask(__name__)

# Initialize the database and create both tables
def init_db():
    conn = sqlite3.connect('finance_dw.db')
    cursor = conn.cursor()
    
    # ELT Staging Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS staging_transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            vendor TEXT,
            amount REAL
        )
    ''')
    
    # ETL Processed Reports Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS processed_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vendor TEXT,
            raw_amount REAL,
            tax_paid REAL,
            final_total REAL
        )
    ''')
    
    # Load Sample Data if Staging Table is empty
    cursor.execute("SELECT COUNT(*) FROM staging_transactions")
    count = cursor.fetchone()[0]
    
    if count == 0:
        sample_data = [
            ('2024-03-01', 'Starbucks', 5.50),
            ('2024-03-02', 'Amazon', 45.00),
            ('2024-03-03', 'Apple Music', 10.99)
        ]
        cursor.executemany('''
            INSERT INTO staging_transactions (date, vendor, amount) 
            VALUES (?, ?, ?)
        ''', sample_data)
        
    conn.commit()
    conn.close()
    print("Database initialized successfully.")

# Helper function for ELT logic
def get_data_from_db():
    conn = sqlite3.connect('finance_dw.db')
    cursor = conn.cursor()
    
    # 1. Fetch live transactions
    cursor.execute("SELECT vendor, amount, amount * 0.12 AS tax, amount + (amount * 0.12) AS total FROM staging_transactions")
    live_rows = cursor.fetchall()
    
    # 2. Fetch archived reports
    cursor.execute("SELECT vendor, raw_amount, tax_paid, final_total FROM processed_reports")
    archived_rows = cursor.fetchall()
    
    conn.close()
    return live_rows, archived_rows

@app.route('/')
def index():
    live_data, archived_data = get_data_from_db()
    return render_template('index.html', transactions=live_data, archive_transactions=archived_data)

@app.route('/add', methods=['POST'])
def add_transaction():
    vendor = request.form.get('vendor')
    amount = request.form.get('amount')
    current_date = datetime.now().strftime('%Y-%m-%d')
    
    conn = sqlite3.connect('finance_dw.db')
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO staging_transactions (date, vendor, amount) VALUES (?, ?, ?)", 
        (current_date, vendor, amount)
    )
    conn.commit()
    conn.close()
    
    return redirect('/')

@app.route('/delete/<name>')
def delete_transaction(name):
    conn = sqlite3.connect('finance_dw.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM staging_transactions WHERE vendor = ?", (name,))
    conn.commit()
    conn.close()
    return redirect('/')

# --- THE ETL ARCHIVE ROUTE ---
@app.route('/archive/<name>/<float:amt>')
def archive_transaction(name, amt):
    # The transformation is done in Python (ETL) before loading
    tax_calc = amt * 0.12
    total_calc = amt + tax_calc

    conn = sqlite3.connect('finance_dw.db')
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO processed_reports (vendor, raw_amount, tax_paid, final_total) 
        VALUES (?, ?, ?, ?)
    """, (name, amt, tax_calc, total_calc))
    
    # Remove it from the live ELT table
    cursor.execute("DELETE FROM staging_transactions WHERE vendor = ? AND amount = ?", (name, amt))
    
    conn.commit()
    conn.close()
    return redirect('/')

if __name__ == '__main__':
    init_db()
    print("Website starting at http://127.0.0.1:5000")
    app.run(debug=True)