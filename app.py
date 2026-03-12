"""
Student Result Management Portal - Backend
Built with Flask + SQLite
Author: Beginner-friendly code with detailed comments
"""

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
import os
import hashlib

# ──────────────────────────────────────────────
# App Setup
# ──────────────────────────────────────────────

app = Flask(__name__)

# Secret key is used to sign session cookies securely
app.secret_key = "student_portal_secret_key_2024"

# Path to our SQLite database file
DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")


# ──────────────────────────────────────────────
# Database Helper Functions
# ──────────────────────────────────────────────

def get_db():
    """
    Opens a connection to the SQLite database.
    Returns: a database connection object.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Allows accessing columns by name (e.g., row["name"])
    conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key CASCADE support
    return conn


def hash_password(password):
    """
    Converts a plain-text password into a SHA-256 hash for secure storage.
    We never store raw passwords in the database.
    """
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    """
    Creates the database tables if they don't already exist.
    Also inserts a default admin account so you can log in right away.

    Tables created:
      - users    : stores login credentials and role (admin/student)
      - students : stores student profile info (name, roll number, email)
      - results  : stores individual subject results per semester
    """
    conn = get_db()
    cursor = conn.cursor()

    # Create the 'users' table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT    NOT NULL UNIQUE,
            password TEXT    NOT NULL,
            role     TEXT    NOT NULL CHECK(role IN ('admin', 'student'))
        )
    """)

    # Create the 'students' table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL UNIQUE,
            name        TEXT    NOT NULL,
            roll_number TEXT    NOT NULL UNIQUE,
            email       TEXT    NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # Create the 'results' table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id    INTEGER NOT NULL,
            subject       TEXT    NOT NULL,
            marks_obtained REAL   NOT NULL,
            total_marks   REAL    NOT NULL,
            semester      INTEGER NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    # Insert default admin account (only if it doesn't exist yet)
    existing_admin = cursor.execute(
        "SELECT id FROM users WHERE username = 'admin'"
    ).fetchone()

    if not existing_admin:
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            ("admin", hash_password("admin123"), "admin")
        )

    conn.commit()
    conn.close()


# ──────────────────────────────────────────────
# Authentication Routes
# ──────────────────────────────────────────────

@app.route("/", methods=["GET", "POST"])
def login():
    """
    Handles the login page.
    GET  → shows the login form
    POST → validates credentials and redirects to the right dashboard
    """
    # If the user is already logged in, send them to their dashboard
    if "user_id" in session:
        if session["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        else:
            return redirect(url_for("student_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        # Look up the user in the database
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? AND password = ?",
            (username, hash_password(password))
        ).fetchone()
        conn.close()

        if user:
            # Save user info in the session (like a login cookie)
            session["user_id"]  = user["id"]
            session["username"] = user["username"]
            session["role"]     = user["role"]

            # Redirect based on role
            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"), code=303)
            else:
                return redirect(url_for("student_dashboard"), code=303)
        else:
            flash("Invalid username or password. Please try again.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    """
    Logs the user out by clearing their session data,
    then redirects them back to the login page.
    """
    session.clear()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("login"))


# ──────────────────────────────────────────────
# Admin Routes
# ──────────────────────────────────────────────

@app.route("/admin")
def admin_dashboard():
    """
    Shows the admin dashboard with:
    - List of all students
    - All results in the system
    Only accessible if the logged-in user is an admin.
    """
    if "user_id" not in session or session["role"] != "admin":
        flash("Access denied. Please log in as admin.", "error")
        return redirect(url_for("login"))

    conn = get_db()

    # Fetch all students along with their user info
    students = conn.execute("""
        SELECT s.id, s.name, s.roll_number, s.email, u.username
        FROM students s
        JOIN users u ON s.user_id = u.id
        ORDER BY s.roll_number
    """).fetchall()

    # Fetch all results with the student's name attached
    results = conn.execute("""
        SELECT r.id, s.name, s.roll_number, r.subject,
               r.marks_obtained, r.total_marks, r.semester
        FROM results r
        JOIN students s ON r.student_id = s.id
        ORDER BY s.roll_number, r.semester, r.subject
    """).fetchall()

    conn.close()
    return render_template("admin_dashboard.html",
                           students=students,
                           results=results,
                           username=session["username"])


@app.route("/admin/add_student", methods=["POST"])
def add_student():
    """
    Adds a new student to the database.
    Creates both a 'users' record (for login) and a 'students' record (for profile).
    """
    if "user_id" not in session or session["role"] != "admin":
        return redirect(url_for("login"))

    name        = request.form.get("name", "").strip()
    roll_number = request.form.get("roll_number", "").strip()
    email       = request.form.get("email", "").strip()
    username    = request.form.get("username", "").strip()
    password    = request.form.get("password", "").strip()

    # Basic validation: make sure no fields are empty
    if not all([name, roll_number, email, username, password]):
        flash("All fields are required to add a student.", "error")
        return redirect(url_for("admin_dashboard"), code=303)

    conn = get_db()
    try:
        # Step 1: Create the login user account
        cursor = conn.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, 'student')",
            (username, hash_password(password))
        )
        new_user_id = cursor.lastrowid  # Get the ID of the newly created user

        # Step 2: Create the student profile linked to that user
        conn.execute(
            "INSERT INTO students (user_id, name, roll_number, email) VALUES (?, ?, ?, ?)",
            (new_user_id, name, roll_number, email)
        )
        conn.commit()
        flash(f"Student '{name}' added successfully!", "success")
    except sqlite3.IntegrityError as e:
        # This error happens if the username or roll number already exists
        conn.rollback()
        flash("Error: Username or Roll Number already exists.", "error")
    finally:
        conn.close()

    return redirect(url_for("admin_dashboard"), code=303)


@app.route("/admin/add_result", methods=["POST"])
def add_result():
    """
    Adds a new result entry for a specific student.
    """
    if "user_id" not in session or session["role"] != "admin":
        return redirect(url_for("login"))

    student_id     = request.form.get("student_id")
    subject        = request.form.get("subject", "").strip()
    marks_obtained = request.form.get("marks_obtained")
    total_marks    = request.form.get("total_marks")
    semester       = request.form.get("semester")

    if not all([student_id, subject, marks_obtained, total_marks, semester]):
        flash("All result fields are required.", "error")
        return redirect(url_for("admin_dashboard"), code=303)

    try:
        marks_obtained = float(marks_obtained)
        total_marks    = float(total_marks)
        semester       = int(semester)

        # Validate that marks obtained can't exceed total marks
        if marks_obtained > total_marks:
            flash("Marks obtained cannot be greater than total marks.", "error")
            return redirect(url_for("admin_dashboard"))

        if total_marks <= 0:
            flash("Total marks must be greater than zero.", "error")
            return redirect(url_for("admin_dashboard"))

    except ValueError:
        flash("Marks and semester must be valid numbers.", "error")
        return redirect(url_for("admin_dashboard"))

    conn = get_db()
    conn.execute(
        "INSERT INTO results (student_id, subject, marks_obtained, total_marks, semester) VALUES (?, ?, ?, ?, ?)",
        (student_id, subject, marks_obtained, total_marks, semester)
    )
    conn.commit()
    conn.close()

    flash("Result added successfully!", "success")
    return redirect(url_for("admin_dashboard"), code=303)


@app.route("/admin/edit_result/<int:result_id>", methods=["POST"])
def edit_result(result_id):
    """
    Updates an existing result entry by its ID.
    """
    if "user_id" not in session or session["role"] != "admin":
        return redirect(url_for("login"))

    subject        = request.form.get("subject", "").strip()
    marks_obtained = request.form.get("marks_obtained")
    total_marks    = request.form.get("total_marks")
    semester       = request.form.get("semester")

    try:
        marks_obtained = float(marks_obtained)
        total_marks    = float(total_marks)
        semester       = int(semester)

        if marks_obtained > total_marks:
            flash("Marks obtained cannot be greater than total marks.", "error")
            return redirect(url_for("admin_dashboard"))

    except ValueError:
        flash("Invalid input for marks or semester.", "error")
        return redirect(url_for("admin_dashboard"))

    conn = get_db()
    conn.execute(
        "UPDATE results SET subject=?, marks_obtained=?, total_marks=?, semester=? WHERE id=?",
        (subject, marks_obtained, total_marks, semester, result_id)
    )
    conn.commit()
    conn.close()

    flash("Result updated successfully!", "success")
    return redirect(url_for("admin_dashboard"), code=303)


@app.route("/admin/delete_result/<int:result_id>", methods=["POST"])
def delete_result(result_id):
    """
    Deletes a result record from the database by its ID.
    """
    if "user_id" not in session or session["role"] != "admin":
        return redirect(url_for("login"))

    conn = get_db()
    conn.execute("DELETE FROM results WHERE id = ?", (result_id,))
    conn.commit()
    conn.close()

    flash("Result deleted successfully.", "success")
    return redirect(url_for("admin_dashboard"), code=303)


@app.route("/admin/delete_student/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    """
    Deletes a student and all their results from the database.
    Also removes the linked user account.
    """
    if "user_id" not in session or session["role"] != "admin":
        return redirect(url_for("login"))

    conn = get_db()
    # Get the student record
    student = conn.execute("SELECT id, user_id FROM students WHERE id = ?", (student_id,)).fetchone()

    if student:
        # Manually delete in order: results → student → user
        # (don't rely solely on CASCADE)
        conn.execute("DELETE FROM results WHERE student_id = ?", (student["id"],))
        conn.execute("DELETE FROM students WHERE id = ?", (student["id"],))
        conn.execute("DELETE FROM users WHERE id = ?", (student["user_id"],))
        conn.commit()
        flash("Student and all their results have been deleted.", "success")
    else:
        flash("Student not found.", "error")

    conn.close()
    return redirect(url_for("admin_dashboard"), code=303)


@app.route("/admin/get_result/<int:result_id>")
def get_result(result_id):
    """
    Returns result data as JSON for the edit modal popup.
    This is called by JavaScript using fetch() when edit button is clicked.
    """
    if "user_id" not in session or session["role"] != "admin":
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db()
    result = conn.execute("SELECT * FROM results WHERE id = ?", (result_id,)).fetchone()
    conn.close()

    if result:
        return jsonify({
            "id":             result["id"],
            "subject":        result["subject"],
            "marks_obtained": result["marks_obtained"],
            "total_marks":    result["total_marks"],
            "semester":       result["semester"]
        })
    return jsonify({"error": "Not found"}), 404


# ──────────────────────────────────────────────
# Student Routes
# ──────────────────────────────────────────────

@app.route("/student")
def student_dashboard():
    """
    Shows the student's own results organized by semester.
    Calculates percentage and pass/fail status for each subject.
    Also shows an overall CGPA-style summary at the top.
    """
    if "user_id" not in session or session["role"] != "student":
        flash("Please log in as a student.", "error")
        return redirect(url_for("login"))

    conn = get_db()

    # Get the student's profile linked to the logged-in user
    student = conn.execute(
        "SELECT * FROM students WHERE user_id = ?",
        (session["user_id"],)
    ).fetchone()

    if not student:
        flash("Student profile not found. Contact admin.", "error")
        conn.close()
        return redirect(url_for("login"))

    # Fetch all results for this student
    raw_results = conn.execute(
        "SELECT * FROM results WHERE student_id = ? ORDER BY semester, subject",
        (student["id"],)
    ).fetchall()

    conn.close()

    # ── Process results: add percentage and pass/fail ──
    semesters = {}  # Dictionary grouping results by semester number

    total_marks_all    = 0
    obtained_marks_all = 0

    for row in raw_results:
        percentage = (row["marks_obtained"] / row["total_marks"]) * 100
        status     = "Pass" if percentage >= 40 else "Fail"

        total_marks_all    += row["total_marks"]
        obtained_marks_all += row["marks_obtained"]

        sem = row["semester"]
        if sem not in semesters:
            semesters[sem] = []

        semesters[sem].append({
            "id":             row["id"],
            "subject":        row["subject"],
            "marks_obtained": row["marks_obtained"],
            "total_marks":    row["total_marks"],
            "percentage":     round(percentage, 2),
            "status":         status
        })

    # Calculate overall percentage across all subjects
    overall_percentage = 0
    if total_marks_all > 0:
        overall_percentage = round((obtained_marks_all / total_marks_all) * 100, 2)

    # Convert overall percentage to a simple 10-point CGPA scale
    cgpa = round(overall_percentage / 9.5, 2) if overall_percentage > 0 else 0
    # Cap CGPA at 10.0 on the 10-point scale
    cgpa = min(cgpa, 10.0)

    return render_template("student_dashboard.html",
                           student=student,
                           semesters=semesters,
                           overall_percentage=overall_percentage,
                           cgpa=cgpa,
                           username=session["username"])


# ──────────────────────────────────────────────
# App Entry Point
# ──────────────────────────────────────────────

if __name__ == "__main__":
    init_db()          # Set up tables and default admin
    app.run(debug=True, port=5001)
