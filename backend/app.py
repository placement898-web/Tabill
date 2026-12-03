from datetime import date, datetime, timedelta
from decimal import Decimal
import os
from flask import Flask, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix
from auth import current_user, login_required, verify_password
from calculations import (
    _round2,
    _to_float,
    amount_to_indian_words,
    calculate_distance_km,
    calculate_journey_row,
    get_approved_default_rate_per_km,
    suggest_locations,
)
from config import Config
from db import get_connection, init_database
from pdf_generator import generate_ta_bill_pdf

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

app = Flask(
    __name__,
    template_folder=os.path.join(FRONTEND_DIR, "templates"),
    static_folder=os.path.join(FRONTEND_DIR, "static"),
)
app.config.from_object(Config)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


def _fmt_date(val):
    if val is None:
        return ""
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, date):
        return val.strftime("%Y-%m-%d")
    return str(val)


def _fmt_datetime(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    return str(val)


def _fmt_time(val):
    if val is None:
        return ""
    if isinstance(val, timedelta):
        total_secs = int(val.total_seconds())
        hours = (total_secs // 3600) % 24
        minutes = (total_secs % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"
    s = str(val)
    return s[:5] if len(s) >= 5 else s


def _num(val):
    if val is None:
        return 0.0
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _serialize_rate(r):
    return {
        "id": r["id"],
        "rate_key": r["rate_key"],
        "mode_name": r["mode_name"],
        "category": r["category"],
        "rate_value": _num(r["rate_value"]),
        "min_basic_pay": _num(r["min_basic_pay"]),
        "max_basic_pay": _num(r["max_basic_pay"]),
        "min_hours": _num(r["min_hours"]),
        "max_hours": _num(r["max_hours"]),
        "description": r["description"],
        "is_active": bool(r["is_active"]),
        "updated_at": _fmt_datetime(r.get("updated_at")),
    }


def _serialize_teacher(t):
    return {
        "id": t["id"],
        "user_id": t.get("user_id"),
        "employee_id": t["employee_id"],
        "teacher_name": t["teacher_name"],
        "name_capital": t["name_capital"],
        "designation": t["designation"],
        "department": t["department"],
        "institution_name": t["institution_name"],
        "course_title": t["course_title"],
        "course_code": t["course_code"],
        "head_quarters": t["head_quarters"],
        "address": t["address"],
        "basic_pay": _num(t["basic_pay"]),
        "allowance": _num(t["allowance"]),
        "ac_ifsc": t["ac_ifsc"],
        "bank_branch": t["bank_branch"],
        "updated_at": _fmt_datetime(t.get("updated_at")),
    }


def _serialize_journey(j):
    return {
        "id": j["id"],
        "bill_id": j["bill_id"],
        "row_order": j["row_order"],
        "departure_station": j["departure_station"],
        "departure_date": _fmt_date(j["departure_date"]),
        "departure_time": _fmt_time(j["departure_time"]),
        "arrival_station": j["arrival_station"],
        "arrival_date": _fmt_date(j["arrival_date"]),
        "arrival_time": _fmt_time(j["arrival_time"]),
        "trip_type": j.get("trip_type") or "one_way",
        "one_way_km": _num(j.get("one_way_km") if j.get("one_way_km") is not None else j["distance_km"]),
        "distance_km": _num(j["distance_km"]),
        "distance_source": j.get("distance_source") or "manual",
        "mode_of_journey": j["mode_of_journey"],
        "no_of_journeys": _num(j["no_of_journeys"]),
        "fare_amount": _num(j["fare_amount"]),
        "fare_manual_override": bool(j["fare_manual_override"]),
        "incidental_expenses": _num(j["incidental_expenses"]),
        "da_for_halt": _num(j["da_for_halt"]),
        "da_manual_override": bool(j["da_manual_override"]),
        "total_amount": _num(j["total_amount"]),
        "purpose_of_journey": j["purpose_of_journey"],
        "remarks": j["remarks"],
    }


def _serialize_allowance(a):
    return {
        "id": a["id"],
        "bill_id": a["bill_id"],
        "item_type": a["item_type"],
        "title": a["title"],
        "amount": _num(a["amount"]),
        "remarks": a.get("remarks") or "",
    }


def _serialize_bill(b, journeys=None, allowances=None, approvals=None):
    data = {
        "id": b["id"],
        "bill_number": b["bill_number"],
        "user_id": b["user_id"],
        "teacher_id": b.get("teacher_id"),
        "teacher_username": b.get("teacher_username", ""),
        "teacher_full_name": b.get("teacher_full_name", ""),
        "employee_id": b.get("employee_id", ""),
        "department": b.get("department", ""),
        "institution_name": b.get("institution_name", Config.DEFAULT_ORIGIN),
        "course_title": b["course_title"],
        "course_code": b["course_code"],
        "head_quarters": b["head_quarters"],
        "name_capital": b["name_capital"],
        "designation": b["designation"],
        "address": b["address"],
        "basic_pay": _num(b["basic_pay"]),
        "allowance": _num(b["allowance"]),
        "ac_ifsc": b["ac_ifsc"],
        "bank_branch": b["bank_branch"],
        "performed_from_1": b["performed_from_1"],
        "performed_to_1": b["performed_to_1"],
        "performed_by_1": b["performed_by_1"],
        "performed_from_2": b["performed_from_2"],
        "performed_to_2": b["performed_to_2"],
        "performed_by_2": b["performed_by_2"],
        "will_perform_from_1": b["will_perform_from_1"],
        "will_perform_to_1": b["will_perform_to_1"],
        "will_perform_by_1": b["will_perform_by_1"],
        "will_perform_from_2": b["will_perform_from_2"],
        "will_perform_to_2": b["will_perform_to_2"],
        "will_perform_by_2": b["will_perform_by_2"],
        "total_distance": _num(b["total_distance"]),
        "approved_rate_per_km": _num(b.get("approved_rate_per_km")),
        "total_fare": _num(b["total_fare"]),
        "total_incidental": _num(b["total_incidental"]),
        "total_da": _num(b["total_da"]),
        "other_allowances": _num(b.get("other_allowances")),
        "deductions": _num(b.get("deductions")),
        "grand_total": _num(b["grand_total"]),
        "final_payable_amount": _num(b.get("final_payable_amount") or b["grand_total"]),
        "amount_in_words": b["amount_in_words"],
        "bill_date": _fmt_date(b.get("bill_date")) or (_fmt_datetime(b.get("created_at")) or "")[:10],
        "status": b["status"],
        "admin_remarks": b.get("admin_remarks") or "",
        "submitted_at": _fmt_datetime(b.get("submitted_at")),
        "reviewed_at": _fmt_datetime(b.get("reviewed_at")),
        "created_at": _fmt_datetime(b.get("created_at")),
        "updated_at": _fmt_datetime(b.get("updated_at")),
    }
    if journeys is not None:
        data["journeys"] = [_serialize_journey(j) for j in journeys]
    if allowances is not None:
        data["allowances"] = [_serialize_allowance(a) for a in allowances]
    if approvals is not None:
        data["approvals"] = [
            {
                "id": a["id"],
                "action": a["action"],
                "acted_by": a["acted_by"],
                "acted_by_name": a.get("acted_by_name", ""),
                "remarks": a.get("remarks") or "",
                "created_at": _fmt_datetime(a.get("created_at")),
            }
            for a in approvals
        ]
    return data


def _generate_bill_number(cur):
    year = datetime.now().year
    prefix = f"SITTTR/TA/{year}/"
    cur.execute(
        "SELECT bill_number FROM ta_bills WHERE bill_number LIKE %s ORDER BY id DESC LIMIT 1",
        (f"{prefix}%",),
    )
    last = cur.fetchone()
    next_seq = 1
    if last and last.get("bill_number"):
        tail = last["bill_number"].split("/")[-1]
        if tail.isdigit():
            next_seq = int(tail) + 1
    return f"{prefix}{next_seq:04d}"


def _fetch_active_rates(cur):
    cur.execute("SELECT * FROM ta_da_rates WHERE is_active = 1 ORDER BY category, id")
    return [_serialize_rate(r) for r in cur.fetchall()]


def _load_bill_bundle(cur, bill_id):
    cur.execute(
        """
        SELECT b.*, u.username AS teacher_username, u.full_name AS teacher_full_name
        FROM ta_bills b
        JOIN users u ON u.id = b.user_id
        WHERE b.id = %s
        """,
        (bill_id,),
    )
    bill = cur.fetchone()
    if not bill:
        return None, [], [], []
    cur.execute("SELECT * FROM travel_details WHERE bill_id = %s ORDER BY row_order ASC, id ASC", (bill_id,))
    journeys = cur.fetchall()
    cur.execute("SELECT * FROM allowances WHERE bill_id = %s ORDER BY id ASC", (bill_id,))
    allowances = cur.fetchall()
    cur.execute(
        """
        SELECT a.*, u.full_name AS acted_by_name
        FROM approval_history a
        JOIN users u ON u.id = a.acted_by
        WHERE a.bill_id = %s
        ORDER BY a.created_at DESC, a.id DESC
        """,
        (bill_id,),
    )
    approvals = cur.fetchall()
    return bill, journeys, allowances, approvals


def _validate_bill_payload(payload, require_journeys=False):
    errors = []
    if require_journeys:
        required_fields = [
            ("course_title", "Course Title"),
            ("course_code", "Course Code"),
            ("head_quarters", "Head Quarters"),
            ("name_capital", "Name in Capital Letters"),
            ("designation", "Designation"),
            ("address", "Address"),
            ("ac_ifsc", "A/C No. & IFSC Code"),
            ("bank_branch", "Bank/Branch"),
        ]
        for key, label in required_fields:
            if not str(payload.get(key) or "").strip():
                errors.append(f"{label} is required.")

    journeys = payload.get("journeys")
    if journeys is None:
        journeys = []
    if not isinstance(journeys, list):
        errors.append("Journeys must be a list.")
        return errors, [], []

    if require_journeys and len(journeys) == 0:
        errors.append("At least one journey entry is required before submitting.")

    for idx, j in enumerate(journeys, start=1):
        for field, label in [
            ("departure_station", "Departure Station"),
            ("departure_date", "Departure Date"),
            ("departure_time", "Departure Time"),
            ("arrival_station", "Arrival Station"),
            ("arrival_date", "Arrival Date"),
            ("arrival_time", "Arrival Time"),
            ("mode_of_journey", "Mode of Journey"),
        ]:
            if not str(j.get(field) or "").strip():
                errors.append(f"Journey row #{idx}: {label} is required.")
        if _to_float(j.get("one_way_km"), 0.0) < 0 or _to_float(j.get("distance_km"), 0.0) < 0:
            errors.append(f"Journey row #{idx}: Distance cannot be negative.")
        if _to_float(j.get("fare_amount"), 0.0) < 0:
            errors.append(f"Journey row #{idx}: Fare cannot be negative.")
        if _to_float(j.get("incidental_expenses"), 0.0) < 0:
            errors.append(f"Journey row #{idx}: Incidental expenses cannot be negative.")
        if _to_float(j.get("da_for_halt"), 0.0) < 0:
            errors.append(f"Journey row #{idx}: DA for halt cannot be negative.")

    allowances = payload.get("allowances") or []
    if not isinstance(allowances, list):
        errors.append("Allowances must be a list.")
        return errors, journeys, []

    clean_allowances = []
    for idx, item in enumerate(allowances, start=1):
        title = str(item.get("title") or "").strip()
        item_type = "deduction" if str(item.get("item_type") or "").lower() == "deduction" else "allowance"
        amount = _round2(_to_float(item.get("amount"), 0.0))
        if amount < 0:
            errors.append(f"Allowance/Deduction row #{idx}: Amount cannot be negative.")
        if title:
            clean_allowances.append({
                "item_type": item_type,
                "title": title[:150],
                "amount": max(0.0, amount),
                "remarks": str(item.get("remarks") or "").strip()[:255],
            })

    return errors, journeys, clean_allowances


# ---------------------------------------------------------------------------
# HTML Page Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return redirect(url_for("dashboard_page"))


@app.route("/admin/login")
def admin_login_page():
    user = current_user()
    if user and user.get("is_authenticated_admin"):
        return redirect(url_for("dashboard_page"))
    return render_template("admin_login.html")


@app.route("/logout")
def logout_page():
    session.clear()
    return redirect(url_for("dashboard_page"))


@app.route("/dashboard")
@login_required()
def dashboard_page():
    return render_template("dashboard.html", user=current_user(), active_page="dashboard")


@app.route("/teachers")
@login_required()
def teachers_page():
    return render_template("teachers.html", user=current_user(), active_page="teachers", default_origin=Config.DEFAULT_ORIGIN)


@app.route("/teacher/profile")
@login_required()
def teacher_profile_page():
    return redirect(url_for("teachers_page"))


@app.route("/bills")
@login_required()
def bills_list_page():
    return render_template("bills_list.html", user=current_user(), active_page="bills")


@app.route("/bills/new")
@login_required()
def bill_new_page():
    teacher_id = request.args.get("teacher_id", "")
    return render_template(
        "bill_editor.html",
        user=current_user(),
        active_page="new_bill",
        bill_id=None,
        preselect_teacher_id=teacher_id,
        default_origin=Config.DEFAULT_ORIGIN,
    )


@app.route("/bills/<int:bill_id>/edit")
@login_required()
def bill_edit_page(bill_id):
    return render_template(
        "bill_editor.html",
        user=current_user(),
        active_page="bills",
        bill_id=bill_id,
        preselect_teacher_id="",
        default_origin=Config.DEFAULT_ORIGIN,
    )


@app.route("/bills/<int:bill_id>/view")
@login_required()
def bill_view_page(bill_id):
    user = current_user()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            bill, journeys, allowances, approvals = _load_bill_bundle(cur, bill_id)
            if not bill:
                return "Bill not found", 404
            if user["role"] != "admin" and bill["user_id"] != user["id"]:
                return "Forbidden", 403
            serialized = _serialize_bill(bill, journeys, allowances, approvals)
    finally:
        conn.close()
    return render_template("bill_view.html", user=user, active_page="bills", bill=serialized)


@app.route("/admin/rates")
@login_required(role="admin")
def admin_rates_page():
    return render_template("admin_rates.html", user=current_user(), active_page="rates")


# ---------------------------------------------------------------------------
# Authentication APIs (Admin Only)
# ---------------------------------------------------------------------------

@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM users WHERE username = %s AND role = 'admin' AND is_active = 1 LIMIT 1",
                (username,),
            )
            user = cur.fetchone()
    finally:
        conn.close()

    if not user or not verify_password(password, user["password_hash"]):
        return jsonify({"error": "Invalid admin username or password."}), 401

    session.clear()
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["full_name"] = user["full_name"]
    session["role"] = "admin"
    session["email"] = user["email"]

    return jsonify({
        "message": "Admin login successful",
        "user": current_user(),
        "redirect": url_for("dashboard_page"),
    })


@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"message": "Admin signed out"})


@app.route("/api/auth/me", methods=["GET"])
def api_me():
    return jsonify({"user": current_user()})


# ---------------------------------------------------------------------------
# Dashboard Stats & Monthly Expenditure API
# ---------------------------------------------------------------------------

@app.route("/api/dashboard/stats", methods=["GET"])
@login_required()
def api_dashboard_stats():
    user = current_user()
    is_admin = user["role"] == "admin"
    where_clause = "" if is_admin else "WHERE user_id = %s"
    params = () if is_admin else (user["id"],)
    current_month = datetime.now().strftime("%Y-%m")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                  COUNT(*) AS total_bills,
                  SUM(CASE WHEN status = 'submitted' THEN 1 ELSE 0 END) AS pending_bills,
                  SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved_bills,
                  SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected_bills,
                  SUM(CASE WHEN status = 'draft' THEN 1 ELSE 0 END) AS draft_bills,
                  COALESCE(SUM(CASE WHEN status != 'rejected' THEN final_payable_amount ELSE 0 END), 0) AS total_amount,
                  COALESCE(SUM(CASE WHEN status = 'approved' THEN final_payable_amount ELSE 0 END), 0) AS approved_amount,
                  COALESCE(SUM(
                    CASE WHEN status != 'rejected'
                      AND DATE_FORMAT(COALESCE(bill_date, DATE(created_at)), '%%Y-%%m') = %s
                    THEN final_payable_amount ELSE 0 END
                  ), 0) AS monthly_expenditure
                FROM ta_bills
                {where_clause}
                """,
                (current_month, *params),
            )
            stats = cur.fetchone()

            cur.execute(
                f"""
                SELECT
                  DATE_FORMAT(COALESCE(bill_date, DATE(created_at)), '%%Y-%%m') AS month_key,
                  COUNT(*) AS bill_count,
                  COALESCE(SUM(CASE WHEN status != 'rejected' THEN final_payable_amount ELSE 0 END), 0) AS total_expenditure
                FROM ta_bills
                {where_clause}
                GROUP BY month_key
                ORDER BY month_key DESC
                LIMIT 6
                """,
                params,
            )
            monthly_rows = cur.fetchall()

            recent_where = "" if is_admin else "WHERE b.user_id = %s"
            cur.execute(
                f"""
                SELECT b.*, u.username AS teacher_username, u.full_name AS teacher_full_name
                FROM ta_bills b
                JOIN users u ON u.id = b.user_id
                {recent_where}
                ORDER BY b.updated_at DESC
                LIMIT 10
                """,
                params,
            )
            recent = cur.fetchall()
    finally:
        conn.close()

    return jsonify({
        "stats": {
            "total_bills": int(stats["total_bills"] or 0),
            "pending_bills": int(stats["pending_bills"] or 0),
            "approved_bills": int(stats["approved_bills"] or 0),
            "rejected_bills": int(stats["rejected_bills"] or 0),
            "draft_bills": int(stats["draft_bills"] or 0),
            "total_amount": _num(stats["total_amount"]),
            "approved_amount": _num(stats["approved_amount"]),
            "monthly_expenditure": _num(stats["monthly_expenditure"]),
            "current_month": current_month,
        },
        "monthly_breakdown": [
            {
                "month": r["month_key"],
                "bill_count": int(r["bill_count"] or 0),
                "total_expenditure": _num(r["total_expenditure"]),
            }
            for r in monthly_rows
        ],
        "recent_bills": [_serialize_bill(b) for b in recent],
    })


# ---------------------------------------------------------------------------
# Teachers Management CRUD API
# ---------------------------------------------------------------------------

@app.route("/api/teachers", methods=["GET", "POST"])
@login_required()
def api_teachers():
    user = current_user()
    conn = get_connection()
    try:
        if request.method == "GET":
            q = (request.args.get("q") or "").strip()
            with conn.cursor() as cur:
                if q:
                    like = f"%{q}%"
                    cur.execute(
                        """
                        SELECT * FROM teachers
                        WHERE teacher_name LIKE %s OR employee_id LIKE %s OR department LIKE %s
                        ORDER BY teacher_name ASC
                        """,
                        (like, like, like),
                    )
                else:
                    cur.execute("SELECT * FROM teachers ORDER BY teacher_name ASC, id DESC")
                rows = cur.fetchall()
            return jsonify({"teachers": [_serialize_teacher(t) for t in rows]})

        data = request.get_json(silent=True) or {}
        employee_id = (data.get("employee_id") or "").strip()
        teacher_name = (data.get("teacher_name") or "").strip()
        designation = (data.get("designation") or "").strip()
        department = (data.get("department") or "").strip()
        institution_name = (data.get("institution_name") or Config.DEFAULT_ORIGIN).strip()

        if not employee_id or not teacher_name or not designation or not department:
            return jsonify({"error": "Employee ID, Teacher Name, Designation, and Department are required."}), 400

        basic_pay = max(0.0, _round2(_to_float(data.get("basic_pay"), 0.0)))
        allowance = max(0.0, _round2(_to_float(data.get("allowance"), 0.0)))
        name_capital = (data.get("name_capital") or teacher_name).strip().upper()

        with conn.cursor() as cur:
            cur.execute("SELECT id FROM teachers WHERE employee_id = %s", (employee_id,))
            if cur.fetchone():
                return jsonify({"error": f"Employee ID '{employee_id}' already exists."}), 409

            cur.execute(
                """
                INSERT INTO teachers (
                    user_id, employee_id, teacher_name, name_capital, designation, department,
                    institution_name, course_title, course_code, head_quarters, address,
                    basic_pay, allowance, ac_ifsc, bank_branch
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user["id"],
                    employee_id,
                    teacher_name,
                    name_capital,
                    designation,
                    department,
                    institution_name,
                    (data.get("course_title") or "").strip(),
                    (data.get("course_code") or "").strip(),
                    (data.get("head_quarters") or "Palakkad").strip(),
                    (data.get("address") or "").strip(),
                    basic_pay,
                    allowance,
                    (data.get("ac_ifsc") or "").strip(),
                    (data.get("bank_branch") or "").strip(),
                ),
            )
            new_id = cur.lastrowid
        conn.commit()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM teachers WHERE id = %s", (new_id,))
            created = cur.fetchone()
    finally:
        conn.close()
    return jsonify({"message": "Teacher profile created.", "teacher": _serialize_teacher(created)}), 201


@app.route("/api/teachers/<int:teacher_id>", methods=["GET", "PUT", "DELETE"])
@login_required()
def api_teacher_detail(teacher_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM teachers WHERE id = %s", (teacher_id,))
            existing = cur.fetchone()
            if not existing:
                return jsonify({"error": "Teacher profile not found."}), 404

            if request.method == "GET":
                return jsonify({"teacher": _serialize_teacher(existing)})

            if request.method == "DELETE":
                cur.execute("DELETE FROM teachers WHERE id = %s", (teacher_id,))
                conn.commit()
                return jsonify({"message": "Teacher profile deleted."})

            data = request.get_json(silent=True) or {}
            employee_id = (data.get("employee_id") or existing["employee_id"]).strip()
            teacher_name = (data.get("teacher_name") or existing["teacher_name"]).strip()
            designation = (data.get("designation") or existing["designation"]).strip()
            department = (data.get("department") or existing["department"]).strip()
            institution_name = (data.get("institution_name") or existing["institution_name"]).strip()
            if not employee_id or not teacher_name or not designation or not department:
                return jsonify({"error": "Employee ID, Teacher Name, Designation, and Department are required."}), 400

            cur.execute("SELECT id FROM teachers WHERE employee_id = %s AND id != %s", (employee_id, teacher_id))
            if cur.fetchone():
                return jsonify({"error": f"Employee ID '{employee_id}' is assigned to another teacher."}), 409

            basic_pay = max(0.0, _round2(_to_float(data.get("basic_pay"), existing["basic_pay"])))
            allowance = max(0.0, _round2(_to_float(data.get("allowance"), existing["allowance"])))
            name_capital = (data.get("name_capital") or teacher_name).strip().upper()

            cur.execute(
                """
                UPDATE teachers
                SET employee_id = %s, teacher_name = %s, name_capital = %s,
                    designation = %s, department = %s, institution_name = %s,
                    course_title = %s, course_code = %s, head_quarters = %s,
                    address = %s, basic_pay = %s, allowance = %s,
                    ac_ifsc = %s, bank_branch = %s
                WHERE id = %s
                """,
                (
                    employee_id,
                    teacher_name,
                    name_capital,
                    designation,
                    department,
                    institution_name,
                    (data.get("course_title") if "course_title" in data else existing["course_title"]).strip(),
                    (data.get("course_code") if "course_code" in data else existing["course_code"]).strip(),
                    (data.get("head_quarters") if "head_quarters" in data else existing["head_quarters"]).strip(),
                    (data.get("address") if "address" in data else existing["address"]).strip(),
                    basic_pay,
                    allowance,
                    (data.get("ac_ifsc") if "ac_ifsc" in data else existing["ac_ifsc"]).strip(),
                    (data.get("bank_branch") if "bank_branch" in data else existing["bank_branch"]).strip(),
                    teacher_id,
                ),
            )
            conn.commit()
            cur.execute("SELECT * FROM teachers WHERE id = %s", (teacher_id,))
            updated = cur.fetchone()
    finally:
        conn.close()
    return jsonify({"message": "Teacher profile updated.", "teacher": _serialize_teacher(updated)})


# ---------------------------------------------------------------------------
# Configurable TA/DA Rates API (Admin Managed)
# ---------------------------------------------------------------------------

@app.route("/api/rates", methods=["GET"])
@login_required()
def api_get_rates():
    user = current_user()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if user["role"] == "admin":
                cur.execute("SELECT * FROM ta_da_rates ORDER BY category, id")
            else:
                cur.execute("SELECT * FROM ta_da_rates WHERE is_active = 1 ORDER BY category, id")
            rows = cur.fetchall()
    finally:
        conn.close()
    return jsonify({"rates": [_serialize_rate(r) for r in rows]})


@app.route("/api/rates", methods=["POST"])
@login_required(role="admin")
def api_create_rate():
    user = current_user()
    data = request.get_json(silent=True) or {}
    rate_key = (data.get("rate_key") or "").strip().upper()
    mode_name = (data.get("mode_name") or "").strip()
    category = (data.get("category") or "").strip()
    if not rate_key or not mode_name or category not in ("fare_per_km", "incidental_per_km", "da_slab", "general"):
        return jsonify({"error": "Valid rate_key, mode_name, and category are required."}), 400

    rate_value = max(0.0, _round2(_to_float(data.get("rate_value"), 0.0)))
    min_pay = max(0.0, _round2(_to_float(data.get("min_basic_pay"), 0.0)))
    max_pay = max(min_pay, _round2(_to_float(data.get("max_basic_pay"), 9999999.99)))
    min_hrs = max(0.0, _round2(_to_float(data.get("min_hours"), 0.0)))
    max_hrs = max(min_hrs, _round2(_to_float(data.get("max_hours"), 9999.0)))
    is_active = 1 if data.get("is_active", True) else 0

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM ta_da_rates WHERE rate_key = %s", (rate_key,))
            if cur.fetchone():
                return jsonify({"error": "Rate key already exists."}), 409
            cur.execute(
                """
                INSERT INTO ta_da_rates (
                    rate_key, mode_name, category, rate_value, min_basic_pay,
                    max_basic_pay, min_hours, max_hours, description, is_active, updated_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    rate_key, mode_name, category, rate_value, min_pay, max_pay,
                    min_hrs, max_hrs, (data.get("description") or "").strip(), is_active, user["id"],
                ),
            )
            new_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Rate created", "id": new_id}), 201


@app.route("/api/rates/<int:rate_id>", methods=["PUT", "DELETE"])
@login_required(role="admin")
def api_manage_rate(rate_id):
    user = current_user()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ta_da_rates WHERE id = %s", (rate_id,))
            existing = cur.fetchone()
            if not existing:
                return jsonify({"error": "Rate not found"}), 404

            if request.method == "DELETE":
                cur.execute("DELETE FROM ta_da_rates WHERE id = %s", (rate_id,))
                conn.commit()
                return jsonify({"message": "Rate deleted"})

            data = request.get_json(silent=True) or {}
            mode_name = (data.get("mode_name") or existing["mode_name"]).strip()
            category = (data.get("category") or existing["category"]).strip()
            if category not in ("fare_per_km", "incidental_per_km", "da_slab", "general"):
                return jsonify({"error": "Invalid category"}), 400
            rate_value = max(0.0, _round2(_to_float(data.get("rate_value"), existing["rate_value"])))
            min_pay = max(0.0, _round2(_to_float(data.get("min_basic_pay"), existing["min_basic_pay"])))
            max_pay = max(min_pay, _round2(_to_float(data.get("max_basic_pay"), existing["max_basic_pay"])))
            min_hrs = max(0.0, _round2(_to_float(data.get("min_hours"), existing["min_hours"])))
            max_hrs = max(min_hrs, _round2(_to_float(data.get("max_hours"), existing["max_hours"])))
            description = (data.get("description") if "description" in data else existing["description"]).strip()
            is_active = 1 if data.get("is_active", existing["is_active"]) else 0

            cur.execute(
                """
                UPDATE ta_da_rates
                SET mode_name = %s, category = %s, rate_value = %s,
                    min_basic_pay = %s, max_basic_pay = %s, min_hours = %s,
                    max_hours = %s, description = %s, is_active = %s, updated_by = %s
                WHERE id = %s
                """,
                (mode_name, category, rate_value, min_pay, max_pay, min_hrs, max_hrs, description, is_active, user["id"], rate_id),
            )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Rate updated successfully"})


# ---------------------------------------------------------------------------
# Geocode Suggest, Distance & Row Calculation APIs
# ---------------------------------------------------------------------------

@app.route("/api/geocode/suggest", methods=["GET"])
@login_required()
def api_geocode_suggest():
    q = request.args.get("q", "")
    return jsonify({"suggestions": suggest_locations(q)})


@app.route("/api/calculate-distance", methods=["POST"])
@login_required()
def api_calculate_distance():
    data = request.get_json(silent=True) or {}
    result = calculate_distance_km(
        data.get("departure_station") or Config.DEFAULT_ORIGIN,
        data.get("arrival_station"),
        data.get("trip_type") or "one_way",
    )
    return jsonify(result)


@app.route("/api/calculate-row", methods=["POST"])
@login_required()
def api_calculate_row():
    data = request.get_json(silent=True) or {}
    basic_pay = max(0.0, _to_float(data.get("basic_pay"), 0.0))
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            rates = _fetch_active_rates(cur)
    finally:
        conn.close()
    computed = calculate_journey_row(data, rates, basic_pay)
    return jsonify({"row": computed})


# ---------------------------------------------------------------------------
# TA/DA Bills CRUD & Approval Workflow APIs
# ---------------------------------------------------------------------------

@app.route("/api/bills", methods=["GET", "POST"])
@login_required()
def api_bills():
    user = current_user()
    conn = get_connection()
    try:
        if request.method == "GET":
            q = (request.args.get("q") or "").strip()
            status = (request.args.get("status") or "").strip().lower()
            month = (request.args.get("month") or "").strip()
            from_date = (request.args.get("from_date") or "").strip()
            to_date = (request.args.get("to_date") or "").strip()

            clauses = []
            params = []

            if user["role"] != "admin":
                clauses.append("b.user_id = %s")
                params.append(user["id"])

            if status in ("draft", "submitted", "approved", "rejected"):
                clauses.append("b.status = %s")
                params.append(status)

            if month and len(month) == 7:
                clauses.append("DATE_FORMAT(COALESCE(b.bill_date, DATE(b.created_at)), '%%Y-%%m') = %s")
                params.append(month)

            if from_date:
                clauses.append("COALESCE(b.bill_date, DATE(b.created_at)) >= %s")
                params.append(from_date)

            if to_date:
                clauses.append("COALESCE(b.bill_date, DATE(b.created_at)) <= %s")
                params.append(to_date)

            if q:
                clauses.append(
                    "(b.bill_number LIKE %s OR b.name_capital LIKE %s OR b.employee_id LIKE %s OR u.full_name LIKE %s OR b.course_title LIKE %s)"
                )
                like = f"%{q}%"
                params.extend([like, like, like, like, like])

            where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT b.*, u.username AS teacher_username, u.full_name AS teacher_full_name
                    FROM ta_bills b
                    JOIN users u ON u.id = b.user_id
                    {where_sql}
                    ORDER BY b.updated_at DESC, b.id DESC
                    """,
                    tuple(params),
                )
                rows = cur.fetchall()
            return jsonify({"bills": [_serialize_bill(r) for r in rows]})

        # POST: Create new bill (draft or submitted)
        payload = request.get_json(silent=True) or {}
        target_status = "submitted" if payload.get("action") == "submit" else "draft"
        errors, raw_journeys, clean_allowances = _validate_bill_payload(
            payload, require_journeys=(target_status == "submitted")
        )
        if errors:
            return jsonify({"error": " ".join(errors), "errors": errors}), 400

        basic_pay = max(0.0, _round2(_to_float(payload.get("basic_pay"), 0.0)))
        allowance = max(0.0, _round2(_to_float(payload.get("allowance"), 0.0)))
        teacher_id = payload.get("teacher_id") or None
        bill_date = (payload.get("bill_date") or "").strip() or datetime.now().strftime("%Y-%m-%d")

        with conn.cursor() as cur:
            rates = _fetch_active_rates(cur)
            approved_rate = get_approved_default_rate_per_km(rates)
            computed_rows = [calculate_journey_row(j, rates, basic_pay) for j in raw_journeys]

            total_distance = _round2(sum(r["distance_km"] for r in computed_rows))
            total_fare = _round2(sum(r["fare_amount"] for r in computed_rows))
            total_incidental = _round2(sum(r["incidental_expenses"] for r in computed_rows))
            total_da = _round2(sum(r["da_for_halt"] for r in computed_rows))
            other_allowances = _round2(sum(a["amount"] for a in clean_allowances if a["item_type"] == "allowance"))
            deductions = _round2(sum(a["amount"] for a in clean_allowances if a["item_type"] == "deduction"))
            grand_total = _round2(total_fare + total_incidental + total_da)
            final_payable = max(0.0, _round2(grand_total + other_allowances - deductions))
            words = amount_to_indian_words(final_payable)
            bill_number = _generate_bill_number(cur)
            submitted_at = datetime.now() if target_status == "submitted" else None

            cur.execute(
                """
                INSERT INTO ta_bills (
                    bill_number, user_id, teacher_id, employee_id, department, institution_name,
                    course_title, course_code, head_quarters,
                    name_capital, designation, address, basic_pay, allowance, ac_ifsc, bank_branch,
                    performed_from_1, performed_to_1, performed_by_1,
                    performed_from_2, performed_to_2, performed_by_2,
                    will_perform_from_1, will_perform_to_1, will_perform_by_1,
                    will_perform_from_2, will_perform_to_2, will_perform_by_2,
                    total_distance, approved_rate_per_km, total_fare, total_incidental, total_da,
                    other_allowances, deductions, grand_total, final_payable_amount,
                    amount_in_words, bill_date, status, submitted_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    bill_number,
                    user["id"],
                    teacher_id,
                    (payload.get("employee_id") or "").strip(),
                    (payload.get("department") or "").strip(),
                    (payload.get("institution_name") or Config.DEFAULT_ORIGIN).strip(),
                    (payload.get("course_title") or "").strip(),
                    (payload.get("course_code") or "").strip(),
                    (payload.get("head_quarters") or "").strip(),
                    (payload.get("name_capital") or "").strip().upper(),
                    (payload.get("designation") or "").strip(),
                    (payload.get("address") or "").strip(),
                    basic_pay,
                    allowance,
                    (payload.get("ac_ifsc") or "").strip(),
                    (payload.get("bank_branch") or "").strip(),
                    (payload.get("performed_from_1") or "").strip(),
                    (payload.get("performed_to_1") or "").strip(),
                    (payload.get("performed_by_1") or "").strip(),
                    (payload.get("performed_from_2") or "").strip(),
                    (payload.get("performed_to_2") or "").strip(),
                    (payload.get("performed_by_2") or "").strip(),
                    (payload.get("will_perform_from_1") or "").strip(),
                    (payload.get("will_perform_to_1") or "").strip(),
                    (payload.get("will_perform_by_1") or "").strip(),
                    (payload.get("will_perform_from_2") or "").strip(),
                    (payload.get("will_perform_to_2") or "").strip(),
                    (payload.get("will_perform_by_2") or "").strip(),
                    total_distance,
                    approved_rate,
                    total_fare,
                    total_incidental,
                    total_da,
                    other_allowances,
                    deductions,
                    grand_total,
                    final_payable,
                    words,
                    bill_date,
                    target_status,
                    submitted_at,
                ),
            )
            bill_id = cur.lastrowid

            for idx, r in enumerate(computed_rows, start=1):
                cur.execute(
                    """
                    INSERT INTO travel_details (
                        bill_id, row_order, departure_station, departure_date, departure_time,
                        arrival_station, arrival_date, arrival_time, trip_type, one_way_km,
                        distance_km, distance_source, mode_of_journey,
                        no_of_journeys, fare_amount, fare_manual_override, incidental_expenses,
                        da_for_halt, da_manual_override, total_amount, purpose_of_journey, remarks
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        bill_id, idx,
                        r["departure_station"], r["departure_date"], r["departure_time"],
                        r["arrival_station"], r["arrival_date"], r["arrival_time"],
                        r["trip_type"], r["one_way_km"],
                        r["distance_km"], r["distance_source"], r["mode_of_journey"], r["no_of_journeys"],
                        r["fare_amount"], r["fare_manual_override"], r["incidental_expenses"],
                        r["da_for_halt"], r["da_manual_override"], r["total_amount"],
                        r["purpose_of_journey"], r["remarks"],
                    ),
                )

            for item in clean_allowances:
                cur.execute(
                    """
                    INSERT INTO allowances (bill_id, item_type, title, amount, remarks)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (bill_id, item["item_type"], item["title"], item["amount"], item["remarks"]),
                )

            cur.execute(
                "INSERT INTO approval_history (bill_id, action, acted_by, remarks) VALUES (%s, %s, %s, %s)",
                (bill_id, "submitted" if target_status == "submitted" else "created", user["id"], "Bill created"),
            )
        conn.commit()
        with conn.cursor() as cur:
            bill, journeys, allowances_rows, approvals = _load_bill_bundle(cur, bill_id)
            serialized = _serialize_bill(bill, journeys, allowances_rows, approvals)
    finally:
        conn.close()

    return jsonify({"message": f"Bill {bill_number} saved.", "bill": serialized}), 201


@app.route("/api/bills/<int:bill_id>", methods=["GET", "PUT", "DELETE"])
@login_required()
def api_bill_detail(bill_id):
    user = current_user()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            bill, journeys, allowances_rows, approvals = _load_bill_bundle(cur, bill_id)
            if not bill:
                return jsonify({"error": "Bill not found"}), 404
            if user["role"] != "admin" and bill["user_id"] != user["id"]:
                return jsonify({"error": "Forbidden"}), 403

            if request.method == "GET":
                return jsonify({"bill": _serialize_bill(bill, journeys, allowances_rows, approvals)})

            if request.method == "DELETE":
                if user["role"] != "admin" and bill["status"] not in ("draft", "rejected"):
                    return jsonify({"error": "Only draft or rejected bills can be deleted by teacher."}), 403
                cur.execute("DELETE FROM ta_bills WHERE id = %s", (bill_id,))
                conn.commit()
                return jsonify({"message": f"Bill {bill['bill_number']} deleted."})

            # PUT: Update bill
            if user["role"] != "admin" and bill["status"] not in ("draft", "rejected"):
                return jsonify({"error": "Submitted or approved bills cannot be edited."}), 403

            payload = request.get_json(silent=True) or {}
            action = payload.get("action")
            target_status = bill["status"]
            if action == "submit":
                target_status = "submitted"
            elif bill["status"] == "rejected" and user["role"] != "admin":
                target_status = "draft" if action != "submit" else "submitted"

            errors, raw_journeys, clean_allowances = _validate_bill_payload(
                payload, require_journeys=(target_status == "submitted")
            )
            if errors:
                return jsonify({"error": " ".join(errors), "errors": errors}), 400

            basic_pay = max(0.0, _round2(_to_float(payload.get("basic_pay"), 0.0)))
            allowance = max(0.0, _round2(_to_float(payload.get("allowance"), 0.0)))
            teacher_id = payload.get("teacher_id") if "teacher_id" in payload else bill.get("teacher_id")
            bill_date = (payload.get("bill_date") or "").strip() or _fmt_date(bill.get("bill_date")) or datetime.now().strftime("%Y-%m-%d")

            rates = _fetch_active_rates(cur)
            approved_rate = get_approved_default_rate_per_km(rates)
            computed_rows = [calculate_journey_row(j, rates, basic_pay) for j in raw_journeys]

            total_distance = _round2(sum(r["distance_km"] for r in computed_rows))
            total_fare = _round2(sum(r["fare_amount"] for r in computed_rows))
            total_incidental = _round2(sum(r["incidental_expenses"] for r in computed_rows))
            total_da = _round2(sum(r["da_for_halt"] for r in computed_rows))
            other_allowances = _round2(sum(a["amount"] for a in clean_allowances if a["item_type"] == "allowance"))
            deductions = _round2(sum(a["amount"] for a in clean_allowances if a["item_type"] == "deduction"))
            grand_total = _round2(total_fare + total_incidental + total_da)
            final_payable = max(0.0, _round2(grand_total + other_allowances - deductions))
            words = amount_to_indian_words(final_payable)
            submitted_at = datetime.now() if target_status == "submitted" else bill.get("submitted_at")

            cur.execute(
                """
                UPDATE ta_bills
                SET teacher_id = %s, employee_id = %s, department = %s, institution_name = %s,
                    course_title = %s, course_code = %s, head_quarters = %s,
                    name_capital = %s, designation = %s, address = %s,
                    basic_pay = %s, allowance = %s, ac_ifsc = %s, bank_branch = %s,
                    performed_from_1 = %s, performed_to_1 = %s, performed_by_1 = %s,
                    performed_from_2 = %s, performed_to_2 = %s, performed_by_2 = %s,
                    will_perform_from_1 = %s, will_perform_to_1 = %s, will_perform_by_1 = %s,
                    will_perform_from_2 = %s, will_perform_to_2 = %s, will_perform_by_2 = %s,
                    total_distance = %s, approved_rate_per_km = %s,
                    total_fare = %s, total_incidental = %s, total_da = %s,
                    other_allowances = %s, deductions = %s,
                    grand_total = %s, final_payable_amount = %s, amount_in_words = %s,
                    bill_date = %s, status = %s, submitted_at = %s
                WHERE id = %s
                """,
                (
                    teacher_id,
                    (payload.get("employee_id") or "").strip(),
                    (payload.get("department") or "").strip(),
                    (payload.get("institution_name") or Config.DEFAULT_ORIGIN).strip(),
                    (payload.get("course_title") or "").strip(),
                    (payload.get("course_code") or "").strip(),
                    (payload.get("head_quarters") or "").strip(),
                    (payload.get("name_capital") or "").strip().upper(),
                    (payload.get("designation") or "").strip(),
                    (payload.get("address") or "").strip(),
                    basic_pay,
                    allowance,
                    (payload.get("ac_ifsc") or "").strip(),
                    (payload.get("bank_branch") or "").strip(),
                    (payload.get("performed_from_1") or "").strip(),
                    (payload.get("performed_to_1") or "").strip(),
                    (payload.get("performed_by_1") or "").strip(),
                    (payload.get("performed_from_2") or "").strip(),
                    (payload.get("performed_to_2") or "").strip(),
                    (payload.get("performed_by_2") or "").strip(),
                    (payload.get("will_perform_from_1") or "").strip(),
                    (payload.get("will_perform_to_1") or "").strip(),
                    (payload.get("will_perform_by_1") or "").strip(),
                    (payload.get("will_perform_from_2") or "").strip(),
                    (payload.get("will_perform_to_2") or "").strip(),
                    (payload.get("will_perform_by_2") or "").strip(),
                    total_distance,
                    approved_rate,
                    total_fare,
                    total_incidental,
                    total_da,
                    other_allowances,
                    deductions,
                    grand_total,
                    final_payable,
                    words,
                    bill_date,
                    target_status,
                    submitted_at,
                    bill_id,
                ),
            )

            cur.execute("DELETE FROM travel_details WHERE bill_id = %s", (bill_id,))
            for idx, r in enumerate(computed_rows, start=1):
                cur.execute(
                    """
                    INSERT INTO travel_details (
                        bill_id, row_order, departure_station, departure_date, departure_time,
                        arrival_station, arrival_date, arrival_time, trip_type, one_way_km,
                        distance_km, distance_source, mode_of_journey,
                        no_of_journeys, fare_amount, fare_manual_override, incidental_expenses,
                        da_for_halt, da_manual_override, total_amount, purpose_of_journey, remarks
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        bill_id, idx,
                        r["departure_station"], r["departure_date"], r["departure_time"],
                        r["arrival_station"], r["arrival_date"], r["arrival_time"],
                        r["trip_type"], r["one_way_km"],
                        r["distance_km"], r["distance_source"], r["mode_of_journey"], r["no_of_journeys"],
                        r["fare_amount"], r["fare_manual_override"], r["incidental_expenses"],
                        r["da_for_halt"], r["da_manual_override"], r["total_amount"],
                        r["purpose_of_journey"], r["remarks"],
                    ),
                )

            cur.execute("DELETE FROM allowances WHERE bill_id = %s", (bill_id,))
            for item in clean_allowances:
                cur.execute(
                    """
                    INSERT INTO allowances (bill_id, item_type, title, amount, remarks)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (bill_id, item["item_type"], item["title"], item["amount"], item["remarks"]),
                )

            cur.execute(
                "INSERT INTO approval_history (bill_id, action, acted_by, remarks) VALUES (%s, %s, %s, %s)",
                (
                    bill_id,
                    "submitted" if target_status == "submitted" else "updated",
                    user["id"],
                    "Bill submitted for approval" if target_status == "submitted" else "Bill updated",
                ),
            )
            conn.commit()
            bill, journeys, allowances_rows, approvals = _load_bill_bundle(cur, bill_id)
            serialized = _serialize_bill(bill, journeys, allowances_rows, approvals)
    finally:
        conn.close()

    return jsonify({"message": "Bill updated successfully.", "bill": serialized})


@app.route("/api/bills/<int:bill_id>/submit", methods=["POST"])
@login_required()
def api_submit_bill(bill_id):
    user = current_user()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            bill, journeys, _, _ = _load_bill_bundle(cur, bill_id)
            if not bill:
                return jsonify({"error": "Bill not found"}), 404
            if user["role"] != "admin" and bill["user_id"] != user["id"]:
                return jsonify({"error": "Forbidden"}), 403
            if bill["status"] not in ("draft", "rejected"):
                return jsonify({"error": "Only draft or rejected bills can be submitted."}), 400
            if not journeys:
                return jsonify({"error": "Add at least one journey row before submitting."}), 400

            cur.execute(
                "UPDATE ta_bills SET status = 'submitted', submitted_at = %s, admin_remarks = NULL WHERE id = %s",
                (datetime.now(), bill_id),
            )
            cur.execute(
                "INSERT INTO approval_history (bill_id, action, acted_by, remarks) VALUES (%s, 'submitted', %s, %s)",
                (bill_id, user["id"], "Submitted for approval"),
            )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Bill submitted for approval."})


@app.route("/api/bills/<int:bill_id>/approve", methods=["POST"])
@login_required(role="admin")
def api_approve_bill(bill_id):
    user = current_user()
    data = request.get_json(silent=True) or {}
    remarks = (data.get("remarks") or "Approved by Joint Director / Admin").strip()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ta_bills WHERE id = %s", (bill_id,))
            bill = cur.fetchone()
            if not bill:
                return jsonify({"error": "Bill not found"}), 404
            cur.execute(
                "UPDATE ta_bills SET status = 'approved', admin_remarks = %s, reviewed_at = %s WHERE id = %s",
                (remarks, datetime.now(), bill_id),
            )
            cur.execute(
                "INSERT INTO approval_history (bill_id, action, acted_by, remarks) VALUES (%s, 'approved', %s, %s)",
                (bill_id, user["id"], remarks),
            )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Bill approved successfully."})


@app.route("/api/bills/<int:bill_id>/reject", methods=["POST"])
@login_required(role="admin")
def api_reject_bill(bill_id):
    user = current_user()
    data = request.get_json(silent=True) or {}
    remarks = (data.get("remarks") or "").strip()
    if not remarks:
        return jsonify({"error": "Rejection remarks are required."}), 400
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM ta_bills WHERE id = %s", (bill_id,))
            bill = cur.fetchone()
            if not bill:
                return jsonify({"error": "Bill not found"}), 404
            cur.execute(
                "UPDATE ta_bills SET status = 'rejected', admin_remarks = %s, reviewed_at = %s WHERE id = %s",
                (remarks, datetime.now(), bill_id),
            )
            cur.execute(
                "INSERT INTO approval_history (bill_id, action, acted_by, remarks) VALUES (%s, 'rejected', %s, %s)",
                (bill_id, user["id"], remarks),
            )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Bill rejected with remarks."})


@app.route("/api/bills/<int:bill_id>/pdf", methods=["GET"])
@login_required()
def api_bill_pdf(bill_id):
    user = current_user()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            bill, journeys, allowances_rows, approvals = _load_bill_bundle(cur, bill_id)
            if not bill:
                return jsonify({"error": "Bill not found"}), 404
            if user["role"] != "admin" and bill["user_id"] != user["id"]:
                return jsonify({"error": "Forbidden"}), 403
            serialized = _serialize_bill(bill, journeys, allowances_rows, approvals)
    finally:
        conn.close()

    pdf_buf = generate_ta_bill_pdf(serialized)
    safe_no = serialized["bill_number"].replace("/", "_")
    return send_file(
        pdf_buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"TA_Bill_{safe_no}.pdf",
    )


if __name__ == "__main__":
    init_database()
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
