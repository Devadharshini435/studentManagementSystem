from flask import Flask, render_template, request, redirect, url_for, session
from flask_mysqldb import MySQL

app = Flask(__name__)
app.secret_key = "secret123"   # required for session

app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = "Avc@1234"
app.config["MYSQL_DB"] = "student_db"

mysql = MySQL(app)
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM admin WHERE username=%s AND password=%s", (username, password))
        user = cur.fetchone()

        if user:
            session["admin"] = username   # store session
            return redirect(url_for("dashboard"))
        else:
            return "Invalid Login ❌"

    return render_template("login.html")
@app.route("/dashboard")
def dashboard():
    if "admin" not in session:
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()

    # ✅ Total students
    cur.execute("SELECT COUNT(*) FROM students")
    total_students = cur.fetchone()[0]

    # ✅ Students with marks
    cur.execute("SELECT COUNT(*) FROM marks")
    students_with_marks = cur.fetchone()[0]

    return render_template(
        "dashboard.html",
        total_students=total_students,
        students_with_marks=students_with_marks
    )
@app.route("/students")
def students():
    if "admin" not in session:
        return redirect(url_for("login"))

    search = request.args.get("search")
    course = request.args.get("course")

    cur = mysql.connection.cursor()

    query = """
        SELECT s.*, m.total, m.average
        FROM students s
        LEFT JOIN marks m ON s.id = m.student_id
        WHERE 1=1
    """

    values = []

    # 🔍 Search (name/email)
    if search:
        query += " AND (s.name LIKE %s OR s.email LIKE %s)"
        values.append(f"%{search}%")
        values.append(f"%{search}%")

    # 🎯 Filter (course)
    if course:
        query += " AND s.course = %s"
        values.append(course)

    cur.execute(query, tuple(values))
    data = cur.fetchall()

    return render_template("students.html", students=data)

@app.route("/add_student", methods=["GET", "POST"])
def add_student():
    if "admin" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        course = request.form["course"]

        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO students (name, email, phone, course) VALUES (%s, %s, %s, %s)",
            (name, email, phone, course)
        )
        mysql.connection.commit()

        return redirect(url_for("students"))

    return render_template("add_student.html")
@app.route("/delete/<int:id>")
def delete_student(id):
    if "admin" not in session:
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM students WHERE id=%s", (id,))
    mysql.connection.commit()

    return redirect(url_for("students"))

@app.route("/edit_marks/<int:student_id>", methods=["GET", "POST"])
def edit_marks(student_id):
    if "admin" not in session:
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()

    # 🔁 When form submitted
    if request.method == "POST":
        s1 = int(request.form["subject1"])
        s2 = int(request.form["subject2"])
        s3 = int(request.form["subject3"])

        total = s1 + s2 + s3
        average = total / 3

        cur.execute("""
            UPDATE marks
            SET subject1=%s, subject2=%s, subject3=%s, total=%s, average=%s
            WHERE student_id=%s
        """, (s1, s2, s3, total, average, student_id))

        mysql.connection.commit()

        return redirect(url_for("students"))

    # 📥 GET request (load existing marks)
    cur.execute("SELECT * FROM marks WHERE student_id=%s", (student_id,))
    marks = cur.fetchone()

    # ✅ STEP 3 goes HERE
    if not marks:
        return redirect(url_for("add_marks", student_id=student_id))

    return render_template("edit_marks.html", marks=marks)

@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_student(id):
    if "admin" not in session:
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        course = request.form["course"]

        cur.execute("""
            UPDATE students
            SET name=%s, email=%s, phone=%s, course=%s
            WHERE id=%s
        """, (name, email, phone, course, id))

        mysql.connection.commit()
        return redirect(url_for("students"))

    cur.execute("SELECT * FROM students WHERE id=%s", (id,))
    student = cur.fetchone()

    return render_template("edit_student.html", student=student)
@app.route("/add_marks/<int:student_id>", methods=["GET", "POST"])
def add_marks(student_id):
    if "admin" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        subject_count = int(request.form["subject_count"])

        total = 0

        # 🔁 Loop through subjects
        for i in range(1, subject_count + 1):
            mark = int(request.form[f"subject{i}"])
            total += mark

        average = total / subject_count

        # 🎯 Grade
        if average >= 90:
            grade = "A"
        elif average >= 75:
            grade = "B"
        elif average >= 50:
            grade = "C"
        else:
            grade = "Fail"

        # 🎯 GPA
        gpa = round((average / 100) * 10, 2)

        cur = mysql.connection.cursor()

        cur.execute("""
            INSERT INTO marks (student_id, subject_count, total, average, grade, gpa)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (student_id, subject_count, total, average, grade, gpa))

        mysql.connection.commit()

        return redirect(url_for("students"))

    return render_template("add_marks.html")

from flask import send_file
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

@app.route("/report/<int:student_id>")
def generate_report(student_id):

    cur = mysql.connection.cursor()

    cur.execute("""
    SELECT s.name, s.course, m.total, m.average, m.grade, m.gpa
    FROM students s
    JOIN marks m ON s.id = m.student_id
    WHERE s.id=%s
    """, (student_id,))

    data = cur.fetchone()

    if not data:
        return "No data found"

    name, course, total, average, grade, gpa = data

    file_path = f"report_{student_id}.pdf"

    doc = SimpleDocTemplate(file_path)
    styles = getSampleStyleSheet()

    content = []

    content.append(Paragraph("Student Rank Card", styles['Title']))
    content.append(Spacer(1, 20))

    content.append(Paragraph(f"Name: {name}", styles['Normal']))
    content.append(Paragraph(f"Course: {course}", styles['Normal']))
    content.append(Spacer(1, 10))

    content.append(Paragraph(f"Total: {total}", styles['Normal']))
    content.append(Paragraph(f"Average: {average}", styles['Normal']))
    content.append(Paragraph(f"Grade: {grade}", styles['Normal']))
    content.append(Paragraph(f"GPA: {gpa}", styles['Normal']))

    content.append(Spacer(1, 50))

    content.append(Paragraph("Parent Signature: ____________________", styles['Normal']))
    content.append(Spacer(1, 30))
    content.append(Paragraph("Staff Signature: ____________________", styles['Normal']))

    doc.build(content)

    # ✅ DOWNLOAD FILE
    return send_file(file_path, as_attachment=True)
@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("login"))
if __name__ == "__main__":
    app.run(debug=True)