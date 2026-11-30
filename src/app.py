from datetime import datetime, timedelta
import logging
import os
import sqlite3
from flask import Flask, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "gym-dev-secret-key")
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)

DB_PATH = os.environ.get("DB_PATH", "gym.db")

PLAN_PRICES = {"1 Aylik": 1000, "3 Aylik": 2700, "12 Aylik": 9000}


def get_db_connection():
  conn = sqlite3.connect(DB_PATH)
  conn.row_factory = sqlite3.Row
  return conn


def calculate_bmi_status(height_cm: float, weight_kg: float) -> str:
  height_m = height_cm / 100.0
  bmi = round(weight_kg / (height_m * height_m), 1)
  if bmi < 18.5:
    category = "Zayif"
  elif bmi < 25.0:
    category = "Normal"
  elif bmi < 30.0:
    category = "Fazla Kilolu"
  else:
    category = "Obez"
  return f"{bmi} ({category})"


def init_db():
  conn = get_db_connection()
  cursor = conn.cursor()
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT DEFAULT '-',
            plan TEXT NOT NULL,
            end_date TEXT NOT NULL,
            visit_count INTEGER DEFAULT 0,
            last_visit TEXT DEFAULT 'Henuz giris yok',
            is_frozen INTEGER DEFAULT 0,
            bmi_info TEXT DEFAULT 'Olculmedi',
            trainer TEXT DEFAULT 'Atanmadi'
        )
    """)
  conn.commit()
  conn.close()


@app.route("/")
def index():
  search_query = request.args.get("q", "").strip().lower()
  status_filter = request.args.get("status", "all")
  msg = request.args.get("msg", "")
  msg_type = request.args.get("type", "info")

  conn = get_db_connection()
  members_raw = conn.execute("SELECT * FROM members ORDER BY id DESC").fetchall()
  conn.close()

  today_str = datetime.now().strftime("%Y-%m-%d")
  all_members = []
  active_count = 0
  expired_count = 0
  frozen_count = 0
  total_revenue = 0

  for m in members_raw:
    is_frozen = bool(m["is_frozen"])
    is_date_valid = m["end_date"] >= today_str

    if is_frozen:
      status = "Dondurulmus"
      frozen_count += 1
    elif is_date_valid:
      status = "Aktif"
      active_count += 1
    else:
      status = "Suresi Dolmus"
      expired_count += 1

    total_revenue += PLAN_PRICES.get(m["plan"], 1000)

    all_members.append({
        "id": m["id"],
        "name": m["name"],
        "phone": m["phone"],
        "plan": m["plan"],
        "end_date": m["end_date"],
        "visit_count": m["visit_count"],
        "last_visit": m["last_visit"],
        "is_frozen": is_frozen,
        "bmi_info": m["bmi_info"],
        "trainer": m["trainer"],
        "status": status,
        "is_active": is_date_valid and not is_frozen,
    })

  filtered_members = []
  for m in all_members:
    if search_query and search_query not in m["name"].lower():
      continue
    if status_filter == "active" and m["status"] != "Aktif":
      continue
    if status_filter == "expired" and m["status"] != "Suresi Dolmus":
      continue
    if status_filter == "frozen" and m["status"] != "Dondurulmus":
      continue
    filtered_members.append(m)

  stats = {
      "total": len(all_members),
      "active": active_count,
      "expired": expired_count,
      "frozen": frozen_count,
      "revenue": total_revenue,
  }

  return render_template(
      "index.html",
      members=filtered_members,
      stats=stats,
      search_query=search_query,
      status_filter=status_filter,
      msg=msg,
      msg_type=msg_type,
  )


@app.route("/add", methods=["POST"])
def add_member():
  name = request.form.get("name", "").strip()
  phone = request.form.get("phone", "-").strip() or "-"
  plan = request.form.get("plan", "1 Aylik")
  end_date = request.form.get("end_date", "")

  if not name or not end_date:
    return "Ad ve bitis tarihi zorunludur!", 400

  conn = get_db_connection()
  conn.execute(
      "INSERT INTO members (name, phone, plan, end_date) VALUES (?, ?, ?, ?)",
      (name, phone, plan, end_date),
  )
  conn.commit()
  conn.close()
  app.logger.info(f"Yeni uye eklendi: {name} ({plan})")
  return redirect(
      url_for("index", msg=f"{name} basariyla kaydedildi.", type="success")
  )


@app.route("/checkin/<int:member_id>", methods=["POST"])
def checkin_member(member_id):
  conn = get_db_connection()
  member = conn.execute(
      "SELECT * FROM members WHERE id = ?", (member_id,)
  ).fetchone()
  if not member:
    conn.close()
    return "Uye bulunamadi", 404

  if member["is_frozen"]:
    conn.close()
    app.logger.warning(f"Dondurulmus uyelik giris denemesi: {member['name']}")
    return redirect(
        url_for(
            "index",
            msg=(
                f"GIRIS REDDEDILDI: {member['name']} adli uyenin uyeligi"
                " dondurulmustur!"
            ),
            type="error",
        )
    )

  today_str = datetime.now().strftime("%Y-%m-%d")
  if member["end_date"] < today_str:
    conn.close()
    app.logger.warning(f"Suresi dolmus uye giris denemesi: {member['name']}")
    return redirect(
        url_for(
            "index",
            msg=(
                f"GIRIS REDDEDILDI: {member['name']} adli uyenin suresi"
                " dolmustur!"
            ),
            type="error",
        )
    )

  now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
  new_count = (member["visit_count"] or 0) + 1
  conn.execute(
      "UPDATE members SET visit_count = ?, last_visit = ? WHERE id = ?",
      (new_count, now_str, member_id),
  )
  conn.commit()
  conn.close()
  app.logger.info(
      f"Salona giris yapildi: {member['name']} (Toplam: {new_count})"
  )
  return redirect(
      url_for(
          "index",
          msg=(
              f"{member['name']} salona giris yapti. (Toplam giris:"
              f" {new_count})"
          ),
          type="success",
      )
  )


@app.route("/bmi/<int:member_id>", methods=["POST"])
def update_bmi(member_id):
  try:
    height = float(request.form.get("height", 0))
    weight = float(request.form.get("weight", 0))
  except ValueError:
    return "Gecersiz boy veya kilo degeri", 400

  if height <= 0 or weight <= 0:
    return "Boy ve kilo sifirdan buyuk olmalidir", 400

  bmi_result = calculate_bmi_status(height, weight)
  conn = get_db_connection()
  member = conn.execute(
      "SELECT * FROM members WHERE id = ?", (member_id,)
  ).fetchone()
  if member:
    conn.execute(
        "UPDATE members SET bmi_info = ? WHERE id = ?", (bmi_result, member_id)
    )
    conn.commit()
    app.logger.info(f"VKI guncellendi: {member['name']} -> {bmi_result}")
  conn.close()
  return redirect(
      url_for(
          "index", msg=f"VKI olcumu kaydedildi: {bmi_result}", type="success"
      )
  )


@app.route("/toggle-freeze/<int:member_id>", methods=["POST"])
def toggle_freeze(member_id):
  conn = get_db_connection()
  member = conn.execute(
      "SELECT * FROM members WHERE id = ?", (member_id,)
  ).fetchone()
  if not member:
    conn.close()
    return "Uye bulunamadi", 404

  new_status = 0 if member["is_frozen"] else 1
  conn.execute(
      "UPDATE members SET is_frozen = ? WHERE id = ?", (new_status, member_id)
  )
  conn.commit()
  conn.close()

  status_text = "donduruldu" if new_status == 1 else "yeniden aktif edildi"
  app.logger.info(f"Uyelik durumu degisti: {member['name']} -> {status_text}")
  return redirect(
      url_for(
          "index",
          msg=f"{member['name']} uyeligi {status_text}.",
          type="info",
      )
  )


@app.route("/assign-trainer/<int:member_id>", methods=["POST"])
def assign_trainer(member_id):
  trainer = request.form.get("trainer", "Atanmadi")
  conn = get_db_connection()
  member = conn.execute(
      "SELECT * FROM members WHERE id = ?", (member_id,)
  ).fetchone()
  if member:
    conn.execute(
        "UPDATE members SET trainer = ? WHERE id = ?", (trainer, member_id)
    )
    conn.commit()
    app.logger.info(f"Antrenor atandi: {member['name']} -> {trainer}")
  conn.close()
  return redirect(
      url_for(
          "index",
          msg=f"Antrenor ve program atandi: {trainer}",
          type="success",
      )
  )


@app.route("/renew/<int:member_id>", methods=["POST"])
def renew_member(member_id):
  conn = get_db_connection()
  member = conn.execute(
      "SELECT * FROM members WHERE id = ?", (member_id,)
  ).fetchone()
  if member:
    current_end = datetime.strptime(member["end_date"], "%Y-%m-%d")
    base_date = max(current_end, datetime.now())
    new_end = (base_date + timedelta(days=30)).strftime("%Y-%m-%d")
    conn.execute(
        "UPDATE members SET end_date = ? WHERE id = ?", (new_end, member_id)
    )
    conn.commit()
    app.logger.info(f"Uyelik 30 gun uzatildi: {member['name']} -> {new_end}")
  conn.close()
  return redirect(
      url_for("index", msg="Uyelik suresi 30 gun uzatildi.", type="success")
  )


@app.route("/upgrade/<int:member_id>", methods=["POST"])
def upgrade_member(member_id):
  new_plan = request.form.get("new_plan", "12 Aylik")
  days_map = {"1 Aylik": 30, "3 Aylik": 90, "12 Aylik": 365}
  conn = get_db_connection()
  member = conn.execute(
      "SELECT * FROM members WHERE id = ?", (member_id,)
  ).fetchone()
  if member:
    new_end = (
        datetime.now() + timedelta(days=days_map.get(new_plan, 30))
    ).strftime("%Y-%m-%d")
    conn.execute(
        "UPDATE members SET plan = ?, end_date = ? WHERE id = ?",
        (new_plan, new_end, member_id),
    )
    conn.commit()
    app.logger.info(
        f"Paket yukseltildi: {member['name']} -> {new_plan} (Bitis: {new_end})"
    )
  conn.close()
  return redirect(
      url_for(
          "index",
          msg=f"Uyelik paketi {new_plan} olarak guncellendi.",
          type="success",
      )
  )


@app.route("/delete/<int:member_id>", methods=["POST"])
def delete_member(member_id):
  conn = get_db_connection()
  conn.execute("DELETE FROM members WHERE id = ?", (member_id,))
  conn.commit()
  conn.close()
  app.logger.info(f"Uye silindi. ID: {member_id}")
  return redirect(url_for("index", msg="Uye kaydi silindi.", type="info"))


@app.route("/health")
def health():
  app.logger.info("Health check endpoint cagrildi.")
  return (
      jsonify({
          "status": "healthy",
          "service": "gym-membership-app",
          "version": "2.0",
      }),
      200,
  )


init_db()

if __name__ == "__main__":
  port = int(os.environ.get("PORT", 5000))
  app.run(host="0.0.0.0", port=port, debug=False)