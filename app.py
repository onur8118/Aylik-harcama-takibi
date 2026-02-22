import os
import sqlite3
from flask import Flask, render_template, request, redirect, session, jsonify

app = Flask(__name__)
app.secret_key = "supersecretkey"

# ---------------------------
# Database oluştur
# ---------------------------
DB_NAME = "database.db"

def init_db():
    if not os.path.exists(DB_NAME):
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        # Kullanıcılar
        c.execute("""CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT
        )""")
        # Aylar
        c.execute("""CREATE TABLE months (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT
        )""")
        # Gelir
        c.execute("""CREATE TABLE income (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL,
            month_id INTEGER
        )""")
        # Harcama
        c.execute("""CREATE TABLE expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            amount REAL,
            month_id INTEGER
        )""")
        # Başlangıçta 1. ay
        c.execute("INSERT INTO months (name) VALUES ('1. Ay')")
        conn.commit()
        conn.close()

init_db()

# ---------------------------
# Login
# ---------------------------
@app.route("/", methods=["GET","POST"])
def login():
    if request.method=="POST":
        fullname = request.form.get("fullname")
        if not fullname:
            return render_template("login.html")
        session["user"] = fullname
        return redirect("/dashboard")
    return render_template("login.html")

# ---------------------------
# Logout
# ---------------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------------------------
# Dashboard
# ---------------------------
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Son ay
    c.execute("SELECT id FROM months ORDER BY id DESC LIMIT 1")
    month_id = c.fetchone()[0]

    # Gelir
    c.execute("SELECT amount FROM income WHERE month_id=?", (month_id,))
    income_data = c.fetchone()
    income = income_data[0] if income_data else 0

    # Harcamalar
    c.execute("SELECT * FROM expenses WHERE month_id=?", (month_id,))
    expenses = c.fetchall()
    c.execute("SELECT SUM(amount) FROM expenses WHERE month_id=?", (month_id,))
    total = c.fetchone()[0] or 0

    remaining = income - total
    warning = total > income and income > 0

    conn.close()
    return render_template("dashboard.html",
                           user=session["user"],
                           income=income,
                           expenses=expenses,
                           total=total,
                           remaining=remaining,
                           warning=warning)

# ---------------------------
# Gelir ekle
# ---------------------------
@app.route("/set_income", methods=["POST"])
def set_income():
    if "user" not in session:
        return redirect("/")
    amount = float(request.form.get("amount",0))
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id FROM months ORDER BY id DESC LIMIT 1")
    month_id = c.fetchone()[0]
    # Aynı ayda önceki geliri sil
    c.execute("DELETE FROM income WHERE month_id=?", (month_id,))
    c.execute("INSERT INTO income (amount,month_id) VALUES (?,?)",(amount,month_id))
    conn.commit()
    conn.close()
    return redirect("/dashboard")

# ---------------------------
# Harcama ekle
# ---------------------------
@app.route("/add_expense", methods=["POST"])
def add_expense():
    if "user" not in session:
        return redirect("/")
    name = request.form.get("name")
    amount = float(request.form.get("amount",0))
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT id FROM months ORDER BY id DESC LIMIT 1")
    month_id = c.fetchone()[0]
    c.execute("INSERT INTO expenses (name,amount,month_id) VALUES (?,?,?)",(name,amount,month_id))
    conn.commit()
    conn.close()
    return redirect("/dashboard")

# ---------------------------
# Harcama sil
# ---------------------------
@app.route("/delete/<int:id>")
def delete(id):
    if "user" not in session:
        return redirect("/")
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM expenses WHERE id=?",(id,))
    conn.commit()
    conn.close()
    return redirect("/dashboard")

# ---------------------------
# Yeni ay başlat
# ---------------------------
@app.route("/new_month")
def new_month():
    if "user" not in session:
        return redirect("/")
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM months")
    count = c.fetchone()[0]
    new_name = f"{count+1}. Ay"
    c.execute("INSERT INTO months (name) VALUES (?)",(new_name,))
    conn.commit()
    conn.close()
    return redirect("/dashboard")

# ---------------------------
# Reset All veriler (opsiyonel)
# ---------------------------
@app.route("/reset")
def reset_all():
    if "user" not in session:
        return redirect("/")
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)
    init_db()
    return redirect("/dashboard")

# ---------------------------
# Kategori bazlı karşılaştırma
# ---------------------------
@app.route("/compare")
def compare():
    if "user" not in session:
        return redirect("/")

    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # İki son ay
    c.execute("SELECT id FROM months ORDER BY id DESC LIMIT 2")
    months = c.fetchall()
    if len(months)<2:
        conn.close()
        return jsonify({"msg":"Yeterli veri yok."})

    current_id = months[0][0]
    prev_id = months[1][0]

    # Harcama isimleri kesişimi
    c.execute("SELECT name, amount FROM expenses WHERE month_id=?",(current_id,))
    current_expenses = {row[0]:row[1] for row in c.fetchall()}
    c.execute("SELECT name, amount FROM expenses WHERE month_id=?",(prev_id,))
    prev_expenses = {row[0]:row[1] for row in c.fetchall()}

    common_items = set(current_expenses.keys()) & set(prev_expenses.keys())
    comparison = []

    for item in common_items:
        cur = current_expenses[item]
        prev = prev_expenses[item]
        percent_change = round(((cur-prev)/prev)*100,2) if prev != 0 else 0
        if percent_change>0:
            text = f"{item}: %{percent_change} arttı"
        elif percent_change<0:
            text = f"{item}: %{abs(percent_change)} azaldı"
        else:
            text = f"{item}: Değişmedi"
        comparison.append(text)

    conn.close()
    return jsonify({"comparison":comparison})

if __name__=="__main__":
    app.run(debug=True)