"""Experiment Logbook - Physics and Neuroscience labs (CSAI 202, Project Phase 2).
Flask web application. Every database access goes through db.py with parameterised SQL.
Run:  python app.py   then open http://127.0.0.1:5000"""
import csv, hashlib, hmac, io, math, os, re, secrets, time
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for)
from markupsafe import Markup

import db

app = Flask(__name__)
app.secret_key = db.cfg("app", "secret_key") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(hours=8))
app.teardown_request(db.close)

#helpers
LEVELS = ["Year 1", "Year 2", "Year 3", "Year 4"]
MAJORS = ["Physics", "Neuroscience", "Biomedical Sciences", "Electronics Engineering", "Computer Science", "Biotechnology"]
TITLES = ["Lecturer", "Assistant Professor", "Associate Professor", "Professor"]
CONDITIONS = ["Excellent", "Good", "Needs Repair", "Retired"]
DIFFICULTY = ["Beginner", "Intermediate", "Advanced"]
HOME = {"Admin": "admin_dashboard", "Instructor": "instructor_dashboard", "Student": "student_dashboard"}

def hash_pw(salt, password):
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()

def new_credentials(password):
    salt = secrets.token_hex(16)
    return salt, hash_pw(salt, password)

def policy_error(pw):
    if len(pw) < 8: return "The password must have at least 8 characters."
    if not (re.search(r"[a-z]", pw) and re.search(r"[A-Z]", pw) and re.search(r"\d", pw)):
        return "The password needs an upper case letter, a lower case letter and a digit."
    if len(pw) > 100: return "The password is too long."
    return None

def clean(v, n):
    return re.sub(r"\s+", " ", (v or "")).strip()[:n]

def fnum(v, lo=None, hi=None):
    """Parse a user number; returns None when it is not a finite number inside the limits."""
    try:
        f = float(str(v).strip().replace(",", "."))
    except ValueError:
        return None
    if not math.isfinite(f) or (lo is not None and f < lo) or (hi is not None and f > hi): return None
    return f

def pdate(v):
    if v is None: return None
    if isinstance(v, datetime): return v.date()
    if isinstance(v, date): return v
    return date.fromisoformat(str(v)[:10])

def parse_dt(v):
    if isinstance(v, datetime): return v
    return datetime.fromisoformat(str(v)[:19])

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
@app.template_filter("d")
def f_date(v):
    if v is None or v == "": return "-"
    x = pdate(v); return f"{x.day} {MON[x.month - 1]} {x.year}"
@app.template_filter("dt")
def f_dt(v):
    if v is None or v == "": return "-"
    x = parse_dt(v); return f"{x.day} {MON[x.month - 1]} {x.year}, {x.hour:02d}:{x.minute:02d}"
@app.template_filter("n1")
def f_n1(v): return "-" if v is None else f"{float(v):.1f}"
@app.template_filter("g")
def f_g(v): return "-" if v is None else f"{float(v):g}"
@app.template_filter("val")
def f_val(v): return "-" if v is None else f"{float(v):.4f}".rstrip("0").rstrip(".")
@app.template_filter("steps")
def f_steps(text):
    lines = [re.sub(r"^\s*\d+[.)]\s*", "", ln).strip() for ln in (text or "").replace("\r", "").split("\n")]
    return [ln for ln in lines if ln]
@app.template_filter("initials")
def f_initials(name):
    return "".join(w[0] for w in re.sub(r"^Dr\.\s*", "", name or "").split()[:2]).upper()

ICONS = {
    "home": '<path d="M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18.5 14.5c2 .7 3.5 2.5 3.5 5.5"/>',
    "userplus": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/><path d="M19 8v6M16 11h6"/>',
    "tool": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.5 19a1.5 1.5 0 0 0 1.3 2.2h12.4a1.5 1.5 0 0 0 1.3-2.2L14 9V3"/><path d="M7.5 15h9"/>',
    "book": '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5M8 7h7"/>',
    "clip": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4h6v3H9zM8.5 12h7M8.5 16h5"/>',
    "inbox": '<path d="M4 13l3-8h10l3 8v6H4z"/><path d="M4 13h5l1 2h4l1-2h5"/>',
    "chart": '<path d="M4 20V4M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-7"/>',
    "list": '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    "pencil": '<path d="M4 20l1-4L16.5 4.5a2 2 0 0 1 3 3L8 19z"/><path d="M14 7l3 3"/>',
    "award": '<circle cx="12" cy="9" r="5.5"/><path d="M8.5 14L7 21l5-3 5 3-1.5-7"/>',
    "trend": '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "key": '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/>',
}
NAV = {
    "Admin": [("Overview", [("admin_dashboard", "home", "Dashboard"), ("admin_users", "users", "Manage users"),
                            ("admin_create", "userplus", "Create admin"), ("admin_equipment", "tool", "Equipment")]),
              ("Account", [("change_password", "key", "Change password")])],
    "Instructor": [("Teaching", [("instructor_dashboard", "home", "Dashboard"), ("instructor_classes", "book", "My classes"),
                                 ("instructor_roster", "users", "Class roster")]),
                   ("Experiments", [("instructor_experiments", "flask", "Experiments"), ("instructor_assign", "clip", "Assign experiment")]),
                   ("Grading", [("instructor_reviews", "inbox", "Review reports"), ("instructor_reports", "chart", "Class reports")]),
                   ("Account", [("change_password", "key", "Change password")])],
    "Student": [("My lab work", [("student_dashboard", "home", "Dashboard"), ("student_assignments", "list", "My assignments"),
                                 ("student_record_any", "pencil", "Record data")]),
                ("Results", [("student_grades", "award", "My grades"), ("student_progress", "trend", "My progress")]),
                ("Account", [("change_password", "key", "Change password")])],
}
ACTIVE_ALIAS = {"student_record": "student_record_any", "instructor_experiment": "instructor_experiments",
                "instructor_grade": "instructor_reviews"}

def csrf_token():
    if "csrf" not in session: session["csrf"] = secrets.token_hex(16)
    return session["csrf"]

@app.context_processor
def inject():
    ep = request.endpoint or ""
    return dict(NAV=NAV.get(g.user["role"], []) if g.get("user") else [], ICONS={k: Markup(v) for k, v in ICONS.items()},
                active=ACTIVE_ALIAS.get(ep, ep), csrf=lambda: Markup(f'<input type="hidden" name="_csrf" value="{csrf_token()}">'),
                today_label=f_date(db.today()), show_demo=db.cfg("app", "show_demo_hint", "yes").lower() in ("yes", "true", "1"),
                demo_mode=db.MODE == "demo")

STATUS_BADGE = {"Draft": "b-amber", "Submitted": "b-blue", "Graded": "b-green", "Not started": "b-gray"}
COND_BADGE = {"Excellent": "b-green", "Good": "b-teal", "Needs Repair": "b-red", "Retired": "b-gray"}
ROLE_BADGE = {"Admin": "b-red", "Instructor": "b-violet", "Student": "b-teal"}
LEVEL_BADGE = {"Beginner": "b-green", "Intermediate": "b-blue", "Advanced": "b-violet"}
FIELD_BADGE = {"Physics": "b-blue", "Neuroscience": "b-violet", "Electronics": "b-amber", "Biophysics": "b-green"}
app.jinja_env.globals.update(STATUS_BADGE=STATUS_BADGE, COND_BADGE=COND_BADGE, ROLE_BADGE=ROLE_BADGE, LEVEL_BADGE=LEVEL_BADGE,
                             FIELD_BADGE=FIELD_BADGE, CONDITIONS=CONDITIONS, DIFFICULTY=DIFFICULTY, MAJORS=MAJORS, LEVELS=LEVELS, TITLES=TITLES)

#request hooks and access control
@app.before_request
def load_user():
    g.user = None
    if request.endpoint in (None, "static"): return
    try:
        uid = session.get("uid")
        if uid:
            u = db.q1("SELECT user_id, username, full_name, role, is_active FROM Users WHERE user_id = ?", (uid,))
            if u and u["is_active"]:
                g.user = u
            else:
                session.clear()
    except Exception as e:       # the database is not reachable
        return render_template("dberror.html", error=str(e), mode=db.MODE), 503
    if request.method == "POST":
        sent = request.form.get("_csrf", "")
        if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
            abort(400, "The form expired. Go back, reload the page and try again.")

def login_required(*roles):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **k):
            if not g.user: return redirect(url_for("login", next=request.path))
            if roles and g.user["role"] not in roles: abort(403)
            return f(*a, **k)
        return wrapper
    return deco

@app.errorhandler(400)
def e400(e): return render_template("error.html", code=400, title="Request not accepted", msg=getattr(e, "description", "")), 400
@app.errorhandler(403)
def e403(e): return render_template("error.html", code=403, title="Not allowed", msg="Your account does not have access to this page."), 403
@app.errorhandler(404)
def e404(e): return render_template("error.html", code=404, title="Page not found", msg="The page or record you asked for does not exist."), 404

def back(default, **kw):
    return redirect(request.referrer or url_for(default, **kw))

def ok(msg): flash(msg, "ok")
def bad(msg): flash(msg, "err")

#accounts: sign in, sign up, password
FAILS = {}
LOCK_AFTER, LOCK_SECONDS = 5, 300

@app.route("/")
def index():
    return redirect(url_for(HOME[g.user["role"]]) if g.user else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user: return redirect(url_for(HOME[g.user["role"]]))
    demo = []
    if request.method == "POST":
        username = clean(request.form.get("username"), 50).lower()
        password = request.form.get("password", "")
        f = FAILS.get(username)
        if f and f[0] >= LOCK_AFTER and time.time() - f[1] < LOCK_SECONDS:
            bad("Too many failed attempts. Try again in a few minutes.")
        elif not username or not password:
            bad("Enter your username and password.")
        else:
            u = db.q1("SELECT user_id, username, full_name, role, password_salt, password_hash, is_active FROM Users WHERE username = ?", (username,))
            good = u and hmac.compare_digest(hash_pw(u["password_salt"], password), u["password_hash"].strip())
            if not good:
                FAILS[username] = ((f[0] + 1) if f and time.time() - f[1] < LOCK_SECONDS else 1, time.time())
                bad("Wrong username or password.")
            elif not u["is_active"]:
                bad("This account is suspended. Please contact an administrator.")
            else:
                FAILS.pop(username, None)
                session.clear(); session.permanent = True
                session["uid"] = u["user_id"]; csrf_token()
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for(HOME[u["role"]]))
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    ok("You have been signed out.")
    return redirect(url_for("login"))

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if g.user: return redirect(url_for(HOME[g.user["role"]]))
    form = request.form
    if request.method == "POST":
        role = form.get("role", "Student")
        full = clean(form.get("full_name"), 100); username = clean(form.get("username"), 50).lower(); email = clean(form.get("email"), 100).lower()
        pw, pw2 = form.get("password", ""), form.get("password2", "")
        err = None
        if role not in ("Student", "Instructor"): err = "Choose student or instructor."
        elif len(full) < 3: err = "Enter your full name."
        elif not re.fullmatch(r"[a-z0-9._-]{4,30}", username): err = "The username needs 4-30 letters, digits, dots, dashes or underscores."
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): err = "Enter a valid e-mail address."
        elif policy_error(pw): err = policy_error(pw)
        elif pw != pw2: err = "The two passwords do not match."
        if not err and role == "Student":
            sn = clean(form.get("student_number"), 20); major = form.get("major", ""); level = form.get("study_level", "")
            if not re.fullmatch(r"\d{9}", sn): err = "The student number is 9 digits, for example 202400751."
            elif major not in MAJORS or level not in LEVELS: err = "Choose your major and study level."
            elif db.scalar("SELECT COUNT(*) FROM Student WHERE student_number = ?", (sn,)): err = "That student number is already registered."
        if not err and role == "Instructor":
            dept = clean(form.get("department"), 80); title = form.get("academic_title", "")
            if len(dept) < 2 or title not in TITLES: err = "Enter your department and choose your academic title."
        if not err and db.scalar("SELECT COUNT(*) FROM Users WHERE username = ? OR email = ?", (username, email)):
            err = "That username or e-mail is already used."
        if err:
            bad(err)
        else:
            salt, h = new_credentials(pw)
            try:
                uid = db.insert("Users", "user_id", username=username, full_name=full, email=email, password_salt=salt, password_hash=h, role=role, created_at=db.now_str())
                if role == "Student":
                    db.insert("Student", "user_id", user_id=uid, student_number=sn, major=major, study_level=level)
                else:
                    db.insert("Instructor", "user_id", user_id=uid, department=dept, academic_title=title)
            except db.IntegrityError:
                db.rollback(); bad("That username, e-mail or student number is already used.")
                return render_template("signup.html", form=form)
            ok("Account created. You can sign in now.")
            return redirect(url_for("login"))
    return render_template("signup.html", form=form)

@app.route("/account/password", methods=["GET", "POST"])
@login_required()
def change_password():
    if request.method == "POST":
        cur, new, new2 = request.form.get("current", ""), request.form.get("new", ""), request.form.get("new2", "")
        row = db.q1("SELECT password_salt, password_hash FROM Users WHERE user_id = ?", (g.user["user_id"],))
        if not hmac.compare_digest(hash_pw(row["password_salt"], cur), row["password_hash"].strip()): bad("The current password is not correct.")
        elif policy_error(new): bad(policy_error(new))
        elif new != new2: bad("The two new passwords do not match.")
        elif new == cur: bad("Choose a password different from the current one.")
        else:
            salt, h = new_credentials(new)
            if db.x("UPDATE Users SET password_salt = ?, password_hash = ? WHERE user_id = ? AND password_hash = ?",
                    (salt, h, g.user["user_id"], row["password_hash"])):
                ok("Password changed. Use the new one next time you sign in."); return redirect(url_for(HOME[g.user["role"]]))
            bad("The password could not be changed. Please try again.")
    return render_template("change_password.html")

#ADMIN
@app.route("/admin")
@login_required("Admin")
def admin_dashboard():
    k = db.q1("""SELECT (SELECT COUNT(*) FROM Student) AS students, (SELECT COUNT(*) FROM Instructor) AS instructors,
        (SELECT COUNT(*) FROM Class) AS classes, (SELECT COUNT(*) FROM Experiment) AS experiments,
        (SELECT COUNT(*) FROM Equipment WHERE condition_status <> 'Retired') AS equipment_in_service,
        (SELECT COUNT(*) FROM Submission WHERE status = 'Submitted') AS waiting_for_grading,
        (SELECT AVG(s.grade * 100.0 / a.max_grade) FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
          WHERE s.status = 'Graded') AS average_grade_percent""")
    per_class = db.q("""SELECT c.course_code, c.class_name, u.full_name AS instructor, COUNT(e.student_id) AS students
        FROM Class c JOIN Users u ON u.user_id = c.instructor_id LEFT JOIN Enrollment e ON e.class_id = c.class_id
        GROUP BY c.class_id, c.course_code, c.class_name, u.full_name ORDER BY students DESC, c.course_code""")
    per_field = db.q("""SELECT f.field_name, COUNT(x.experiment_id) AS experiments FROM Field f LEFT JOIN Experiment x ON x.field_id = f.field_id
        GROUP BY f.field_id, f.field_name ORDER BY experiments DESC, f.field_name""")
    bands = db.q("""SELECT band, COUNT(*) AS reports FROM (
        SELECT CASE WHEN pct >= 90 THEN 'A' WHEN pct >= 80 THEN 'B' WHEN pct >= 70 THEN 'C' WHEN pct >= 60 THEN 'D' ELSE 'F' END AS band
        FROM (SELECT s.grade * 100.0 / a.max_grade AS pct FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
              WHERE s.status = 'Graded') AS t) AS b GROUP BY band ORDER BY band""")
    status = db.q("SELECT status, COUNT(*) AS reports FROM Submission GROUP BY status ORDER BY reports DESC")
    top_eq = db.q("""SELECT eq.equipment_name, eq.lab_location, COUNT(DISTINCT a.assignment_id) AS times_needed FROM Equipment eq
        JOIN ExperimentEquipment ee ON ee.equipment_id = eq.equipment_id JOIN Assignment a ON a.experiment_id = ee.experiment_id
        GROUP BY eq.equipment_id, eq.equipment_name, eq.lab_location ORDER BY times_needed DESC, eq.equipment_name""")[:5]
    attention = db.q("""SELECT equipment_name, equipment_type, condition_status, lab_location FROM Equipment
        WHERE condition_status IN ('Needs Repair', 'Retired') ORDER BY condition_status, equipment_name""")
    return render_template("admin_dashboard.html", k=k, per_class=per_class, per_field=per_field, bands=bands, status=status, top_eq=top_eq, attention=attention)

@app.route("/admin/users")
@login_required("Admin")
def admin_users():
    term, role, state = clean(request.args.get("q"), 60), request.args.get("role", ""), request.args.get("state", "")
    sql, par = "SELECT user_id, username, full_name, email, role, is_active, created_at FROM Users WHERE 1 = 1", []
    if term: sql += " AND (full_name LIKE ? OR username LIKE ? OR email LIKE ?)"; par += [f"%{term}%"] * 3
    if role in ROLE_BADGE: sql += " AND role = ?"; par.append(role)
    if state in ("active", "suspended"): sql += " AND is_active = ?"; par.append(1 if state == "active" else 0)
    users = db.q(sql + " ORDER BY role, full_name", par)
    busy = {r["uid"] for r in db.q("""SELECT student_id AS uid FROM Submission UNION SELECT graded_by FROM Submission WHERE graded_by IS NOT NULL
        UNION SELECT instructor_id FROM Class UNION SELECT created_by FROM Experiment""")}
    total = db.scalar("SELECT COUNT(*) FROM Users")
    return render_template("admin_users.html", users=users, busy=busy, total=total, term=term, role=role, state=state)

@app.route("/admin/users/<int:uid>/toggle", methods=["POST"])
@login_required("Admin")
def admin_toggle(uid):
    want = 1 if request.form.get("active") == "1" else 0
    if db.x("UPDATE Users SET is_active = ? WHERE user_id = ? AND user_id <> ?", (want, uid, g.user["user_id"])):
        ok("Account activated." if want else "Account suspended. The user can no longer sign in.")
    else:
        bad("You can not suspend your own account.")
    return back("admin_users")

@app.route("/admin/users/<int:uid>/delete", methods=["POST"])
@login_required("Admin")
def admin_delete(uid):
    n = db.x("""DELETE FROM Users WHERE user_id = ? AND user_id <> ?
        AND NOT EXISTS (SELECT 1 FROM Submission WHERE student_id = ? OR graded_by = ?)
        AND NOT EXISTS (SELECT 1 FROM Class WHERE instructor_id = ?) AND NOT EXISTS (SELECT 1 FROM Experiment WHERE created_by = ?)""",
             (uid, g.user["user_id"], uid, uid, uid, uid))
    ok("Account deleted.") if n else bad("This account has data attached to it (or is yours). Suspend it instead.")
    return back("admin_users")

@app.route("/admin/users/<int:uid>/reset", methods=["POST"])
@login_required("Admin")
def admin_reset(uid):
    u = db.q1("SELECT username FROM Users WHERE user_id = ?", (uid,))
    if not u: abort(404)
    temp = "Tmp-" + secrets.token_hex(3) + "A9"
    salt, h = new_credentials(temp)
    db.x("UPDATE Users SET password_salt = ?, password_hash = ? WHERE user_id = ?", (salt, h, uid))
    flash(f"Temporary password for {u['username']}: {temp}  (shown once; ask the user to change it after signing in)", "ok")
    return back("admin_users")

@app.route("/admin/create-admin", methods=["GET", "POST"])
@login_required("Admin")
def admin_create():
    form = request.form
    if request.method == "POST":
        full = clean(form.get("full_name"), 100); username = clean(form.get("username"), 50).lower(); email = clean(form.get("email"), 100).lower()
        pw, pw2, lvl = form.get("password", ""), form.get("password2", ""), form.get("permission_level", "Full")
        err = None
        if len(full) < 3: err = "Enter the full name."
        elif not re.fullmatch(r"[a-z0-9._-]{4,30}", username): err = "The username needs 4-30 letters, digits, dots, dashes or underscores."
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): err = "Enter a valid e-mail address."
        elif lvl not in ("Full", "Limited"): err = "Choose a permission level."
        elif policy_error(pw): err = policy_error(pw)
        elif pw != pw2: err = "The two passwords do not match."
        elif db.scalar("SELECT COUNT(*) FROM Users WHERE username = ? OR email = ?", (username, email)): err = "That username or e-mail is already used."
        if err: bad(err)
        else:
            salt, h = new_credentials(pw)
            uid = db.insert("Users", "user_id", username=username, full_name=full, email=email, password_salt=salt, password_hash=h, role="Admin", created_at=db.now_str())
            db.insert("Admin", "user_id", user_id=uid, permission_level=lvl)
            ok(f"Administrator account '{username}' created."); return redirect(url_for("admin_users"))
    admins = db.q("SELECT u.full_name, u.username, a.permission_level, u.created_at FROM Admin a JOIN Users u ON u.user_id = a.user_id ORDER BY u.created_at")
    return render_template("admin_create.html", admins=admins, form=form)

@app.route("/admin/equipment", methods=["GET", "POST"])
@login_required("Admin")
def admin_equipment():
    if request.method == "POST":
        eid = request.form.get("equipment_id", "")
        name, typ, loc = clean(request.form.get("equipment_name"), 100), clean(request.form.get("equipment_type"), 50), clean(request.form.get("lab_location"), 60)
        cond = request.form.get("condition_status", "")
        if len(name) < 2 or len(typ) < 2 or len(loc) < 2 or cond not in CONDITIONS:
            bad("Fill in the name, type, location and condition.")
            return redirect(url_for("admin_equipment", edit=eid) if eid else url_for("admin_equipment"))
        if eid.isdigit():
            db.x("UPDATE Equipment SET equipment_name = ?, equipment_type = ?, condition_status = ?, lab_location = ? WHERE equipment_id = ?", (name, typ, cond, loc, int(eid)))
            ok("Equipment updated.")
        else:
            db.insert("Equipment", "equipment_id", equipment_name=name, equipment_type=typ, condition_status=cond, lab_location=loc); ok("Equipment added.")
        return redirect(url_for("admin_equipment"))
    term, cond = clean(request.args.get("q"), 60), request.args.get("condition", "")
    sql, par = """SELECT eq.equipment_id, eq.equipment_name, eq.equipment_type, eq.condition_status, eq.lab_location,
        COUNT(ee.experiment_id) AS used_in_experiments FROM Equipment eq LEFT JOIN ExperimentEquipment ee ON ee.equipment_id = eq.equipment_id WHERE 1 = 1""", []
    if term: sql += " AND eq.equipment_name LIKE ?"; par.append(f"%{term}%")
    if cond in CONDITIONS: sql += " AND eq.condition_status = ?"; par.append(cond)
    items = db.q(sql + " GROUP BY eq.equipment_id, eq.equipment_name, eq.equipment_type, eq.condition_status, eq.lab_location ORDER BY eq.equipment_type, eq.equipment_name", par)
    edit = db.q1("SELECT * FROM Equipment WHERE equipment_id = ?", (int(request.args["edit"]),)) if request.args.get("edit", "").isdigit() else None
    return render_template("admin_equipment.html", items=items, edit=edit, term=term, cond=cond)

@app.route("/admin/equipment/<int:eid>/delete", methods=["POST"])
@login_required("Admin")
def admin_equipment_delete(eid):
    n = db.x("DELETE FROM Equipment WHERE equipment_id = ? AND NOT EXISTS (SELECT 1 FROM ExperimentEquipment WHERE equipment_id = ?)", (eid, eid))
    ok("Equipment deleted.") if n else bad("This item is used by experiments. Set its condition to Retired instead.")
    return redirect(url_for("admin_equipment"))

#INSTRUCTOR
def my_classes(iid):
    return db.q("""SELECT c.class_id, c.course_code, c.class_name, c.semester, c.academic_year,
        COUNT(DISTINCT e.student_id) AS students, COUNT(DISTINCT a.assignment_id) AS assignments
        FROM Class c LEFT JOIN Enrollment e ON e.class_id = c.class_id LEFT JOIN Assignment a ON a.class_id = c.class_id
        WHERE c.instructor_id = ? GROUP BY c.class_id, c.course_code, c.class_name, c.semester, c.academic_year ORDER BY c.course_code""", (iid,))

def own_class_or_404(cid, iid):
    c = db.q1("SELECT class_id, course_code, class_name FROM Class WHERE class_id = ? AND instructor_id = ?", (cid, iid))
    if not c: abort(404)
    return c

def is_late(submitted_at, due):
    return submitted_at is not None and pdate(submitted_at) > pdate(due)

@app.route("/instructor")
@login_required("Instructor")
def instructor_dashboard():
    iid, today = g.user["user_id"], db.today()
    k = db.q1("""SELECT (SELECT COUNT(*) FROM Class WHERE instructor_id = ?) AS my_classes,
        (SELECT COUNT(DISTINCT e.student_id) FROM Enrollment e JOIN Class c ON c.class_id = e.class_id WHERE c.instructor_id = ?) AS my_students,
        (SELECT COUNT(*) FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id JOIN Class c ON c.class_id = a.class_id
          WHERE c.instructor_id = ? AND s.status = 'Submitted') AS waiting_for_grading,
        (SELECT COUNT(*) FROM Assignment a JOIN Class c ON c.class_id = a.class_id WHERE c.instructor_id = ? AND a.due_date >= ? AND a.due_date <= ?) AS due_this_week""",
              (iid, iid, iid, iid, str(today), str(today + timedelta(days=7))))
    waiting = reviews(iid, "Submitted")[:5]
    upcoming = db.q("""SELECT x.title, c.course_code, a.due_date, (SELECT COUNT(*) FROM Submission s WHERE s.assignment_id = a.assignment_id AND s.status IN ('Submitted','Graded')) AS handed_in,
        (SELECT COUNT(*) FROM Enrollment e WHERE e.class_id = a.class_id) AS enrolled
        FROM Assignment a JOIN Class c ON c.class_id = a.class_id JOIN Experiment x ON x.experiment_id = a.experiment_id
        WHERE c.instructor_id = ? AND a.due_date >= ? ORDER BY a.due_date""", (iid, str(today)))[:5]
    return render_template("instructor_dashboard.html", k=k, waiting=waiting, upcoming=upcoming, classes=my_classes(iid))

@app.route("/instructor/classes", methods=["GET", "POST"])
@login_required("Instructor")
def instructor_classes():
    if request.method == "POST":
        code, name = clean(request.form.get("course_code"), 20).upper(), clean(request.form.get("class_name"), 100)
        sem, ay = request.form.get("semester", ""), clean(request.form.get("academic_year"), 9)
        if not re.fullmatch(r"[A-Z]{2,5}\d{3}", code) or len(name) < 4 or sem not in ("Fall", "Spring", "Summer") or not re.fullmatch(r"\d{4}/\d{4}", ay):
            bad("Check the course code (e.g. PHYS310), the class name, the semester and the academic year (e.g. 2026/2027).")
        else:
            db.insert("Class", "class_id", course_code=code, class_name=name, semester=sem, academic_year=ay, instructor_id=g.user["user_id"])
            ok(f"Class {code} created."); return redirect(url_for("instructor_classes"))
    return render_template("instructor_classes.html", classes=my_classes(g.user["user_id"]), default_year=f"{db.today().year}/{db.today().year + 1}")

@app.route("/instructor/roster", methods=["GET", "POST"])
@login_required("Instructor")
def instructor_roster():
    iid = g.user["user_id"]
    classes = my_classes(iid)
    if not classes: return render_template("instructor_roster.html", classes=[], cls=None)
    cid = request.values.get("class_id", type=int) or classes[0]["class_id"]
    own_class_or_404(cid, iid)
    if request.method == "POST":
        sid, act = request.form.get("student_id", type=int), request.form.get("action")
        if act == "enroll":
            n = db.x("""INSERT INTO Enrollment (student_id, class_id, enrolled_date) SELECT ?, c.class_id, ? FROM Class c
                WHERE c.class_id = ? AND c.instructor_id = ? AND NOT EXISTS (SELECT 1 FROM Enrollment e WHERE e.student_id = ? AND e.class_id = ?)""",
                     (sid, str(db.today()), cid, iid, sid, cid))
            ok("Student enrolled.") if n else bad("The student is already in this class.")
        elif act == "remove":
            n = db.x("""DELETE FROM Enrollment WHERE student_id = ? AND class_id = ? AND EXISTS (SELECT 1 FROM Class c WHERE c.class_id = ? AND c.instructor_id = ?)
                AND NOT EXISTS (SELECT 1 FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id WHERE s.student_id = ? AND a.class_id = ?)""",
                     (sid, cid, cid, iid, sid, cid))
            ok("Student removed from the class.") if n else bad("This student already has reports in the class, so he or she can not be removed.")
        return redirect(url_for("instructor_roster", class_id=cid))
    cls = next(c for c in classes if c["class_id"] == cid)
    roster = db.q("""SELECT u.user_id, u.full_name, s.student_number, s.major, s.study_level, e.enrolled_date,
        (SELECT AVG(sb.grade * 100.0 / a.max_grade) FROM Submission sb JOIN Assignment a ON a.assignment_id = sb.assignment_id
          WHERE sb.student_id = e.student_id AND a.class_id = e.class_id AND sb.status = 'Graded') AS average
        FROM Enrollment e JOIN Student s ON s.user_id = e.student_id JOIN Users u ON u.user_id = s.user_id WHERE e.class_id = ? ORDER BY u.full_name""", (cid,))
    term = clean(request.args.get("q"), 40)
    cand = []
    if term:
        cand = db.q("""SELECT u.user_id, u.full_name, s.student_number, s.major FROM Student s JOIN Users u ON u.user_id = s.user_id
            WHERE u.is_active = 1 AND NOT EXISTS (SELECT 1 FROM Enrollment e WHERE e.student_id = s.user_id AND e.class_id = ?)
            AND (u.full_name LIKE ? OR s.student_number LIKE ?) ORDER BY u.full_name""", (cid, f"%{term}%", f"%{term}%"))[:8]
    return render_template("instructor_roster.html", classes=classes, cls=cls, roster=roster, term=term, cand=cand)

@app.route("/instructor/experiments", methods=["GET", "POST"])
@login_required("Instructor")
def instructor_experiments():
    iid = g.user["user_id"]
    fields = db.q("SELECT field_id, field_name FROM Field ORDER BY field_name")
    equip = db.q("SELECT equipment_id, equipment_name, equipment_type, lab_location FROM Equipment WHERE condition_status <> 'Retired' ORDER BY equipment_type, equipment_name")
    if request.method == "POST":
        f = request.form
        title, desc, proc = clean(f.get("title"), 120), clean(f.get("description"), 500), (f.get("procedure_text") or "").strip()[:4000]
        fid, lvl = f.get("field_id", type=int), f.get("difficulty_level", "")
        chosen = []
        for e in equip:
            if f.get(f"eq_{e['equipment_id']}"):
                qty = f.get(f"qty_{e['equipment_id']}", type=int) or 1
                chosen.append((e["equipment_id"], max(1, min(qty, 99))))
        if len(title) < 4 or len(desc) < 10 or len(proc) < 10 or lvl not in DIFFICULTY or fid not in {x["field_id"] for x in fields}:
            bad("Fill in the title, description, procedure, field and difficulty.")
        elif not chosen:
            bad("Choose at least one piece of equipment.")
        else:
            xid = db.insert("Experiment", "experiment_id", title=title, description=desc, procedure_text=proc, difficulty_level=lvl,
                            created_at=db.now_str(), field_id=fid, created_by=iid)
            for eid, qty in chosen:
                db.insert("ExperimentEquipment", "experiment_id", experiment_id=xid, equipment_id=eid, quantity_needed=qty)
            ok("Experiment created."); return redirect(url_for("instructor_experiment", xid=xid))
    term, fid = clean(request.args.get("q"), 60), request.args.get("field_id", type=int)
    sql, par = """SELECT x.experiment_id, x.title, f.field_name, x.difficulty_level, u.full_name AS created_by, x.created_by AS creator_id,
        COUNT(DISTINCT ee.equipment_id) AS equipment_items, COUNT(DISTINCT a.assignment_id) AS times_assigned
        FROM Experiment x JOIN Field f ON f.field_id = x.field_id JOIN Users u ON u.user_id = x.created_by
        LEFT JOIN ExperimentEquipment ee ON ee.experiment_id = x.experiment_id LEFT JOIN Assignment a ON a.experiment_id = x.experiment_id WHERE 1 = 1""", []
    if term: sql += " AND x.title LIKE ?"; par.append(f"%{term}%")
    if fid: sql += " AND x.field_id = ?"; par.append(fid)
    exps = db.q(sql + " GROUP BY x.experiment_id, x.title, f.field_name, x.difficulty_level, u.full_name, x.created_by ORDER BY f.field_name, x.title", par)
    return render_template("instructor_experiments.html", exps=exps, fields=fields, equip=equip, term=term, fid=fid, form=request.form)

@app.route("/instructor/experiments/<int:xid>", methods=["GET", "POST"])
@login_required("Instructor")
def instructor_experiment(xid):
    x = db.q1("""SELECT x.experiment_id, x.title, x.description, x.procedure_text, x.difficulty_level, x.created_by, f.field_name, u.full_name AS author
        FROM Experiment x JOIN Field f ON f.field_id = x.field_id JOIN Users u ON u.user_id = x.created_by WHERE x.experiment_id = ?""", (xid,))
    if not x: abort(404)
    mine = x["created_by"] == g.user["user_id"]
    if request.method == "POST":
        eid, qty = request.form.get("equipment_id", type=int), request.form.get("quantity_needed", type=int) or 1
        if not mine: abort(403)
        n = db.x("""INSERT INTO ExperimentEquipment (experiment_id, equipment_id, quantity_needed)
            SELECT x.experiment_id, ?, ? FROM Experiment x WHERE x.experiment_id = ? AND x.created_by = ?
            AND EXISTS (SELECT 1 FROM Equipment WHERE equipment_id = ? AND condition_status <> 'Retired')
            AND NOT EXISTS (SELECT 1 FROM ExperimentEquipment ee WHERE ee.experiment_id = ? AND ee.equipment_id = ?)""",
                 (eid, max(1, min(qty, 99)), xid, g.user["user_id"], eid, xid, eid))
        ok("Equipment added to the experiment.") if n else bad("That equipment is already listed or not available.")
        return redirect(url_for("instructor_experiment", xid=xid))
    equip = db.q("""SELECT eq.equipment_name, eq.equipment_type, eq.lab_location, eq.condition_status, ee.quantity_needed FROM ExperimentEquipment ee
        JOIN Equipment eq ON eq.equipment_id = ee.equipment_id WHERE ee.experiment_id = ? ORDER BY eq.equipment_name""", (xid,))
    free = db.q("""SELECT equipment_id, equipment_name FROM Equipment WHERE condition_status <> 'Retired'
        AND NOT EXISTS (SELECT 1 FROM ExperimentEquipment ee WHERE ee.equipment_id = Equipment.equipment_id AND ee.experiment_id = ?) ORDER BY equipment_name""", (xid,)) if mine else []
    assigned = db.q("""SELECT c.course_code, a.assigned_date, a.due_date FROM Assignment a JOIN Class c ON c.class_id = a.class_id WHERE a.experiment_id = ? ORDER BY a.due_date""", (xid,))
    return render_template("instructor_experiment.html", x=x, mine=mine, equip=equip, free=free, assigned=assigned)

@app.route("/instructor/assign", methods=["GET", "POST"])
@login_required("Instructor")
def instructor_assign():
    iid = g.user["user_id"]
    classes = my_classes(iid)
    if not classes: return render_template("instructor_assign.html", classes=[])
    cid = request.values.get("class_id", type=int) or classes[0]["class_id"]
    own_class_or_404(cid, iid)
    if request.method == "POST":
        xid, ad, dd, mg = request.form.get("experiment_id", type=int), request.form.get("assigned_date", ""), request.form.get("due_date", ""), fnum(request.form.get("max_grade"), 1, 999)
        try: a, d = date.fromisoformat(ad), date.fromisoformat(dd)
        except ValueError: a = d = None
        if not a or d < a: bad("Enter valid dates. The due date can not be before the assigned date.")
        elif mg is None: bad("The maximum grade must be a number between 1 and 999.")
        else:
            n = db.x("""INSERT INTO Assignment (experiment_id, class_id, assigned_date, due_date, max_grade) SELECT ?, c.class_id, ?, ?, ? FROM Class c
                WHERE c.class_id = ? AND c.instructor_id = ? AND EXISTS (SELECT 1 FROM Experiment WHERE experiment_id = ?)
                AND NOT EXISTS (SELECT 1 FROM Assignment a WHERE a.experiment_id = ? AND a.class_id = ?)""", (xid, ad, dd, mg, cid, iid, xid, xid, cid))
            if n: ok("Experiment assigned to the class."); return redirect(url_for("instructor_assign", class_id=cid))
            bad("This experiment is already assigned to the class.")
    cls = next(c for c in classes if c["class_id"] == cid)
    avail = db.q("""SELECT x.experiment_id, x.title, x.description, x.difficulty_level, f.field_name FROM Experiment x JOIN Field f ON f.field_id = x.field_id
        WHERE NOT EXISTS (SELECT 1 FROM Assignment a WHERE a.experiment_id = x.experiment_id AND a.class_id = ?) ORDER BY f.field_name, x.title""", (cid,))
    eqs = {}
    for r in db.q("""SELECT ee.experiment_id, eq.equipment_name, ee.quantity_needed FROM ExperimentEquipment ee JOIN Equipment eq ON eq.equipment_id = ee.equipment_id"""):
        eqs.setdefault(r["experiment_id"], []).append(f"{r['equipment_name']} × {r['quantity_needed']}")
    pv = {str(e["experiment_id"]): dict(title=e["title"], field=e["field_name"], level=e["difficulty_level"], desc=e["description"], equip=eqs.get(e["experiment_id"], [])) for e in avail}
    done = db.q("""SELECT a.assignment_id, x.title, a.assigned_date, a.due_date, a.max_grade,
        (SELECT COUNT(*) FROM Enrollment e WHERE e.class_id = a.class_id) AS enrolled,
        (SELECT COUNT(*) FROM Submission s WHERE s.assignment_id = a.assignment_id AND s.status IN ('Submitted','Graded')) AS handed_in
        FROM Assignment a JOIN Experiment x ON x.experiment_id = a.experiment_id WHERE a.class_id = ? ORDER BY a.due_date""", (cid,))
    return render_template("instructor_assign.html", classes=classes, cls=cls, avail=avail, pv=pv, done=done, today=str(db.today()),
                           due=str(db.today() + timedelta(days=14)))

def reviews(iid, status=None, cid=None):
    sql = """SELECT s.submission_id, u.full_name AS student, c.course_code, x.title, s.status, s.submitted_at, a.due_date, s.grade, a.max_grade
        FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id JOIN Class c ON c.class_id = a.class_id
        JOIN Experiment x ON x.experiment_id = a.experiment_id JOIN Users u ON u.user_id = s.student_id
        WHERE c.instructor_id = ? AND s.status IN ('Submitted', 'Graded')"""
    par = [iid]
    if status in ("Submitted", "Graded"): sql += " AND s.status = ?"; par.append(status)
    if cid: sql += " AND c.class_id = ?"; par.append(cid)
    rows = db.q(sql + " ORDER BY s.submitted_at", par)
    for r in rows: r["late"] = is_late(r["submitted_at"], r["due_date"])
    return rows

@app.route("/instructor/reviews")
@login_required("Instructor")
def instructor_reviews():
    iid = g.user["user_id"]
    status, cid = request.args.get("status", "Submitted"), request.args.get("class_id", type=int)
    rows = reviews(iid, None if status == "all" else status, cid)
    counts = {"Submitted": len(reviews(iid, "Submitted", cid)), "Graded": len(reviews(iid, "Graded", cid))}
    return render_template("instructor_reviews.html", rows=rows, status=status, cid=cid, classes=my_classes(iid), counts=counts)

def trials_of(sid):
    return db.q("SELECT measurement_id, trial_number, variable_name, measured_value, unit, recorded_at FROM Measurement WHERE submission_id = ? ORDER BY trial_number", (sid,))

def mean_se(values):
    n = len(values)
    if not n: return None, None
    m = sum(values) / n
    if n < 2: return m, None
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1))
    return m, sd / math.sqrt(n)

@app.route("/instructor/grade/<int:sid>", methods=["GET", "POST"])
@login_required("Instructor")
def instructor_grade(sid):
    iid = g.user["user_id"]
    r = db.q1("""SELECT s.submission_id, u.full_name AS student, st.student_number, c.course_code, x.title, x.procedure_text, s.report_text, s.mean_value, s.error_value,
        s.status, s.submitted_at, a.due_date, a.max_grade, s.grade, s.feedback
        FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id JOIN Class c ON c.class_id = a.class_id JOIN Experiment x ON x.experiment_id = a.experiment_id
        JOIN Users u ON u.user_id = s.student_id JOIN Student st ON st.user_id = s.student_id WHERE s.submission_id = ? AND c.instructor_id = ?""", (sid, iid))
    if not r: abort(404)
    if request.method == "POST":
        grade, fb = fnum(request.form.get("grade"), 0, r["max_grade"]), clean(request.form.get("feedback"), 500)
        if grade is None: bad(f"The grade must be a number between 0 and {r['max_grade']:g}.")
        elif r["status"] == "Draft": bad("The student has not submitted this report yet.")
        else:
            n = db.x("""UPDATE Submission SET status = 'Graded', grade = ?, feedback = ?, graded_at = ?, graded_by = ? WHERE submission_id = ? AND status IN ('Submitted', 'Graded')
                AND EXISTS (SELECT 1 FROM Assignment a JOIN Class c ON c.class_id = a.class_id WHERE a.assignment_id = Submission.assignment_id AND c.instructor_id = ? AND ? BETWEEN 0 AND a.max_grade)""",
                     (grade, fb, db.now_str(), iid, sid, iid, grade))
            if n: ok("Grade saved. The student can see it now."); return redirect(url_for("instructor_reviews"))
            bad("The grade could not be saved.")
    return render_template("instructor_grade.html", r=r, trials=trials_of(sid), late=is_late(r["submitted_at"], r["due_date"]))

def class_report(cid, iid):
    own_class_or_404(cid, iid)
    per_exp = db.q("""SELECT a.assignment_id, x.title, a.due_date, COUNT(s.submission_id) AS reports_started,
        SUM(CASE WHEN s.status IN ('Submitted', 'Graded') THEN 1 ELSE 0 END) AS handed_in,
        AVG(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END) AS average_percent,
        MIN(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END) AS lowest_percent,
        MAX(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END) AS highest_percent
        FROM Assignment a JOIN Experiment x ON x.experiment_id = a.experiment_id LEFT JOIN Submission s ON s.assignment_id = a.assignment_id
        WHERE a.class_id = ? GROUP BY a.assignment_id, x.title, a.due_date ORDER BY a.due_date""", (cid,))
    per_stu = db.q("""SELECT e.student_id, u.full_name AS student, st.student_number,
        SUM(CASE WHEN s.status = 'Graded' THEN 1 ELSE 0 END) AS graded_reports,
        AVG(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END) AS average_percent
        FROM Enrollment e JOIN Users u ON u.user_id = e.student_id JOIN Student st ON st.user_id = e.student_id
        LEFT JOIN Assignment a ON a.class_id = e.class_id LEFT JOIN Submission s ON s.assignment_id = a.assignment_id AND s.student_id = e.student_id
        WHERE e.class_id = ? GROUP BY e.student_id, u.full_name, st.student_number""", (cid,))
    per_stu.sort(key=lambda r: (-(r["average_percent"] if r["average_percent"] is not None else -1), r["student"]))
    late_a, late_s = {}, {}
    for r in db.q("""SELECT s.assignment_id, s.student_id, s.submitted_at, a.due_date FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
                     WHERE a.class_id = ? AND s.submitted_at IS NOT NULL""", (cid,)):
        if is_late(r["submitted_at"], r["due_date"]):
            late_a[r["assignment_id"]] = late_a.get(r["assignment_id"], 0) + 1; late_s[r["student_id"]] = late_s.get(r["student_id"], 0) + 1
    n_students = db.scalar("SELECT COUNT(*) FROM Enrollment WHERE class_id = ?", (cid,))
    for r in per_exp:
        r["late"] = late_a.get(r["assignment_id"], 0); r["handed_pct"] = (100.0 * r["handed_in"] / n_students) if n_students else 0
    for r in per_stu: r["late"] = late_s.get(r["student_id"], 0)
    graded = db.q("SELECT s.grade * 100.0 / a.max_grade AS p FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id WHERE a.class_id = ? AND s.status = 'Graded'", (cid,))
    summary = dict(avg=(sum(r["p"] for r in graded) / len(graded)) if graded else None, graded=len(graded), handed=sum(r["handed_in"] for r in per_exp),
                   expected=n_students * len(per_exp), late=sum(late_a.values()), students=n_students, experiments=len(per_exp))
    return per_exp, per_stu, summary

@app.route("/instructor/reports")
@login_required("Instructor")
def instructor_reports():
    iid = g.user["user_id"]
    classes = my_classes(iid)
    if not classes: return render_template("instructor_reports.html", classes=[])
    cid = request.args.get("class_id", type=int) or classes[0]["class_id"]
    per_exp, per_stu, summary = class_report(cid, iid)
    return render_template("instructor_reports.html", classes=classes, cid=cid, cls=next(c for c in classes if c["class_id"] == cid), per_exp=per_exp, per_stu=per_stu, s=summary)

@app.route("/instructor/reports.csv")
@login_required("Instructor")
def instructor_reports_csv():
    cid = request.args.get("class_id", type=int) or abort(404)
    per_exp, per_stu, s = class_report(cid, g.user["user_id"])
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["Experiment", "Due", "Handed in", "Average %", "Lowest %", "Highest %", "Late"])
    for r in per_exp: w.writerow([r["title"], str(pdate(r["due_date"])), r["handed_in"], f_n1(r["average_percent"]), f_n1(r["lowest_percent"]), f_n1(r["highest_percent"]), r["late"]])
    w.writerow([]); w.writerow(["Student", "Student number", "Graded reports", "Average %", "Late reports"])
    for r in per_stu: w.writerow([r["student"], r["student_number"], r["graded_reports"], f_n1(r["average_percent"]), r["late"]])
    return Response("﻿" + buf.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename=class_{cid}_report.csv"})

#STUDENT
def my_assignments(sid, status=None):
    rows = db.q("""SELECT a.assignment_id, c.course_code, x.title, f.field_name, a.due_date, a.max_grade, COALESCE(s.status, 'Not started') AS my_status, s.submission_id, s.grade
        FROM Enrollment e JOIN Assignment a ON a.class_id = e.class_id JOIN Class c ON c.class_id = a.class_id JOIN Experiment x ON x.experiment_id = a.experiment_id
        JOIN Field f ON f.field_id = x.field_id LEFT JOIN Submission s ON s.assignment_id = a.assignment_id AND s.student_id = e.student_id WHERE e.student_id = ?""", (sid,))
    rows.sort(key=lambda r: (0 if r["my_status"] in ("Not started", "Draft") else 1, str(pdate(r["due_date"]))))
    for r in rows: r["overdue"] = r["my_status"] in ("Not started", "Draft") and pdate(r["due_date"]) < db.today()
    return rows if not status else [r for r in rows if r["my_status"] == status]

@app.route("/student")
@login_required("Student")
def student_dashboard():
    sid = g.user["user_id"]
    k = db.q1("""SELECT (SELECT COUNT(*) FROM Enrollment WHERE student_id = ?) AS my_classes,
        (SELECT COUNT(*) FROM Submission WHERE student_id = ? AND status = 'Submitted') AS waiting_for_grade,
        (SELECT AVG(s.grade * 100.0 / a.max_grade) FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id WHERE s.student_id = ? AND s.status = 'Graded') AS average_percent,
        (SELECT COUNT(*) FROM Submission WHERE student_id = ? AND status = 'Graded') AS graded""", (sid, sid, sid, sid))
    mine = my_assignments(sid)
    openw = [r for r in mine if r["my_status"] in ("Not started", "Draft")]
    latest = db.q("""SELECT x.title, s.grade, a.max_grade, s.feedback FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id
        JOIN Experiment x ON x.experiment_id = a.experiment_id WHERE s.student_id = ? AND s.status = 'Graded' ORDER BY s.graded_at DESC""", (sid,))[:3]
    classes = db.q("""SELECT c.course_code, c.class_name, u.full_name AS instructor FROM Enrollment e JOIN Class c ON c.class_id = e.class_id JOIN Users u ON u.user_id = c.instructor_id
        WHERE e.student_id = ? ORDER BY c.course_code""", (sid,))
    return render_template("student_dashboard.html", k=k, open=openw, latest=latest, classes=classes)

@app.route("/student/assignments")
@login_required("Student")
def student_assignments():
    allr = my_assignments(g.user["user_id"])
    status = request.args.get("status", "")
    counts = {s: sum(1 for r in allr if r["my_status"] == s) for s in ("Not started", "Draft", "Submitted", "Graded")}
    rows = [r for r in allr if not status or r["my_status"] == status]
    return render_template("student_assignments.html", rows=rows, counts=counts, total=len(allr), status=status)

@app.route("/student/record")
@login_required("Student")
def student_record_any():
    rows = my_assignments(g.user["user_id"])
    first = next((r for r in rows if r["my_status"] in ("Draft", "Not started")), rows[0] if rows else None)
    if not first:
        bad("You have no assignments yet."); return redirect(url_for("student_assignments"))
    return redirect(url_for("student_record", aid=first["assignment_id"]))

def my_assignment_or_404(aid, sid):
    a = db.q1("""SELECT a.assignment_id, c.course_code, x.experiment_id, x.title, x.description, x.procedure_text, x.difficulty_level, a.assigned_date, a.due_date, a.max_grade
        FROM Assignment a JOIN Class c ON c.class_id = a.class_id JOIN Experiment x ON x.experiment_id = a.experiment_id
        JOIN Enrollment e ON e.class_id = a.class_id AND e.student_id = ? WHERE a.assignment_id = ?""", (sid, aid))
    if not a: abort(404)
    return a

@app.route("/student/record/<int:aid>")
@login_required("Student")
def student_record(aid):
    sid = g.user["user_id"]
    a = my_assignment_or_404(aid, sid)
    sub = db.q1("SELECT submission_id, status, report_text, mean_value, error_value, submitted_at, grade, feedback FROM Submission WHERE assignment_id = ? AND student_id = ?", (aid, sid))
    trials = trials_of(sub["submission_id"]) if sub else []
    equip = db.q("""SELECT eq.equipment_name, eq.equipment_type, eq.lab_location, eq.condition_status, ee.quantity_needed FROM ExperimentEquipment ee
        JOIN Equipment eq ON eq.equipment_id = ee.equipment_id WHERE ee.experiment_id = ? ORDER BY eq.equipment_name""", (a["experiment_id"],))
    mine = my_assignments(sid)
    return render_template("student_record.html", a=a, sub=sub, trials=trials, equip=equip, mine=mine,
                           editable=bool(sub and sub["status"] == "Draft"), late=db.today() > pdate(a["due_date"]))

def draft_or_back(aid, sid):
    my_assignment_or_404(aid, sid)
    sub = db.q1("SELECT submission_id, status FROM Submission WHERE assignment_id = ? AND student_id = ?", (aid, sid))
    return sub if sub and sub["status"] == "Draft" else None

@app.route("/student/record/<int:aid>/<action>", methods=["POST"])
@login_required("Student")
def student_record_action(aid, action):
    sid, f = g.user["user_id"], request.form
    url = url_for("student_record", aid=aid)
    my_assignment_or_404(aid, sid)
    if action == "start":
        n = db.x("""INSERT INTO Submission (assignment_id, student_id, status) SELECT a.assignment_id, ?, 'Draft' FROM Assignment a
            JOIN Enrollment e ON e.class_id = a.class_id AND e.student_id = ? WHERE a.assignment_id = ?
            AND NOT EXISTS (SELECT 1 FROM Submission s WHERE s.assignment_id = ? AND s.student_id = ?)""", (sid, sid, aid, aid, sid))
        ok("Your draft report is ready. Record your trials below.") if n else bad("You already started this experiment.")
        return redirect(url)
    sub = draft_or_back(aid, sid)
    if not sub:
        bad("This report is already submitted, so it can no longer be changed."); return redirect(url)
    sub_id = sub["submission_id"]
    if action == "add":
        have = trials_of(sub_id)
        var = have[0]["variable_name"] if have else clean(f.get("variable_name"), 60)
        unit = have[0]["unit"] if have else clean(f.get("unit"), 20)
        val = fnum(f.get("measured_value"), -1e12, 1e12)
        if not var or not unit: bad("Enter the variable name and its unit.")
        elif val is None: bad("Enter the measured value as a number.")
        elif len(have) >= 30: bad("A report can hold at most 30 trials.")
        else:
            nxt = max((t["trial_number"] for t in have), default=0) + 1
            n = db.x("""INSERT INTO Measurement (submission_id, variable_name, measured_value, unit, trial_number, recorded_at) SELECT s.submission_id, ?, ?, ?, ?, ?
                FROM Submission s WHERE s.submission_id = ? AND s.student_id = ? AND s.status = 'Draft'""", (var, val, unit, nxt, db.now_str(), sub_id, sid))
            ok(f"Trial {nxt} recorded.") if n else bad("The trial could not be saved.")
    elif action in ("edit", "delete"):
        mid = f.get("measurement_id", type=int)
        if action == "edit":
            val = fnum(f.get("measured_value"), -1e12, 1e12)
            if val is None: bad("Enter the measured value as a number.")
            else:
                n = db.x("""UPDATE Measurement SET measured_value = ? WHERE measurement_id = ? AND EXISTS (SELECT 1 FROM Submission s
                    WHERE s.submission_id = Measurement.submission_id AND s.student_id = ? AND s.status = 'Draft')""", (val, mid, sid))
                ok("Trial updated.") if n else bad("That trial could not be changed.")
        else:
            row = db.q1("SELECT trial_number, submission_id FROM Measurement WHERE measurement_id = ?", (mid,))
            n = db.x("""DELETE FROM Measurement WHERE measurement_id = ? AND EXISTS (SELECT 1 FROM Submission s
                WHERE s.submission_id = Measurement.submission_id AND s.student_id = ? AND s.status = 'Draft')""", (mid, sid))
            if n:
                db.x("UPDATE Measurement SET trial_number = trial_number - 1 WHERE submission_id = ? AND trial_number > ?", (row["submission_id"], row["trial_number"]))
                ok("Trial deleted.")
            else: bad("That trial could not be deleted.")
    elif action in ("save", "submit"):
        text = (f.get("report_text") or "").strip()[:4000]
        if action == "save":
            db.x("UPDATE Submission SET report_text = ? WHERE submission_id = ? AND student_id = ? AND status = 'Draft'", (text, sub_id, sid)); ok("Draft saved.")
        elif len(text) < 10: bad("Write a short conclusion (at least 10 characters) before submitting.")
        else:
            n = db.x("""UPDATE Submission SET report_text = ?, mean_value = (SELECT AVG(measured_value) FROM Measurement WHERE submission_id = ?),
                error_value = (SELECT STDEV(measured_value) / SQRT(COUNT(*)) FROM Measurement WHERE submission_id = ?), status = 'Submitted', submitted_at = ?
                WHERE submission_id = ? AND student_id = ? AND status = 'Draft' AND (SELECT COUNT(*) FROM Measurement WHERE submission_id = ?) >= 3""",
                     (text, sub_id, sub_id, db.now_str(), sub_id, sid, sub_id))
            if n: ok("Report submitted. Your instructor will grade it soon.")
            else:
                db.x("UPDATE Submission SET report_text = ? WHERE submission_id = ? AND student_id = ? AND status = 'Draft'", (text, sub_id, sid))
                bad("Record at least 3 trials before you submit. Your text was saved as a draft.")
    else:
        abort(404)
    return redirect(url)

@app.route("/student/grades")
@login_required("Student")
def student_grades():
    sid = g.user["user_id"]
    rows = db.q("""SELECT c.course_code, x.title, s.submitted_at, s.grade, a.max_grade, s.grade * 100.0 / a.max_grade AS grade_percent, s.feedback, g.full_name AS graded_by, s.graded_at,
        (SELECT AVG(s2.grade) * 100.0 / a.max_grade FROM Submission s2 WHERE s2.assignment_id = a.assignment_id AND s2.status = 'Graded') AS class_avg
        FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id JOIN Class c ON c.class_id = a.class_id JOIN Experiment x ON x.experiment_id = a.experiment_id
        LEFT JOIN Users g ON g.user_id = s.graded_by WHERE s.student_id = ? AND s.status = 'Graded' ORDER BY s.graded_at DESC""", (sid,))
    avg = sum(r["grade_percent"] for r in rows) / len(rows) if rows else None
    return render_template("student_grades.html", rows=rows, avg=avg)

@app.route("/student/progress")
@login_required("Student")
def student_progress():
    sid = g.user["user_id"]
    per_class = db.q("""SELECT c.course_code, c.class_name, COUNT(DISTINCT a.assignment_id) AS assignments,
        SUM(CASE WHEN s.status IN ('Submitted', 'Graded') THEN 1 ELSE 0 END) AS submitted, SUM(CASE WHEN s.status = 'Graded' THEN 1 ELSE 0 END) AS graded,
        AVG(CASE WHEN s.status = 'Graded' THEN s.grade * 100.0 / a.max_grade END) AS average_percent
        FROM Enrollment e JOIN Class c ON c.class_id = e.class_id JOIN Assignment a ON a.class_id = c.class_id
        LEFT JOIN Submission s ON s.assignment_id = a.assignment_id AND s.student_id = e.student_id WHERE e.student_id = ?
        GROUP BY c.class_id, c.course_code, c.class_name ORDER BY c.course_code""", (sid,))
    cmp_ = db.q("""SELECT x.title, c.course_code, a.due_date, s.grade * 100.0 / a.max_grade AS my_percent,
        (SELECT AVG(s2.grade) * 100.0 / a.max_grade FROM Submission s2 WHERE s2.assignment_id = a.assignment_id AND s2.status = 'Graded') AS class_average_percent
        FROM Submission s JOIN Assignment a ON a.assignment_id = s.assignment_id JOIN Class c ON c.class_id = a.class_id JOIN Experiment x ON x.experiment_id = a.experiment_id
        WHERE s.student_id = ? AND s.status = 'Graded' ORDER BY a.due_date""", (sid,))
    return render_template("student_progress.html", per_class=per_class, cmp=cmp_)

if __name__ == "__main__":
    host = os.environ.get("LOGBOOK_HOST", "127.0.0.1")
    app.run(host=host, port=int(os.environ.get("LOGBOOK_PORT", "5000")), debug=False)
