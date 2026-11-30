from datetime import datetime, timedelta
import os
import sys
import pytest

# src klasorunu import yoluna ekle
sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
)

import app as gym_app


@pytest.fixture
def client(tmp_path, monkeypatch):
  test_db = str(tmp_path / "test_gym.db")
  monkeypatch.setattr(gym_app, "DB_PATH", test_db)
  gym_app.init_db()
  gym_app.app.config["TESTING"] = True
  with gym_app.app.test_client() as client:
    yield client


def test_health_endpoint(client):
  """1. Sistem saglik kontrolu (/health) HTTP 200 ve healthy donmeli."""
  response = client.get("/health")
  assert response.status_code == 200
  data = response.get_json()
  assert data["status"] == "healthy"


def test_add_and_list_member(client):
  """2. Yeni uye eklenebilmeli ve ana sayfada listelenebilmeli."""
  future_date = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
  res = client.post(
      "/add",
      data={
          "name": "Mehmet Kaya",
          "phone": "0555 987 6543",
          "plan": "3 Aylik",
          "end_date": future_date,
      },
      follow_redirects=True,
  )
  assert res.status_code == 200
  assert b"Mehmet Kaya" in res.data
  assert b"Aktif" in res.data


def test_checkin_active_and_expired_rules(client):
  """3. Aktif uye salona girebilmeli, suresi dolmus uyenin girisi engellenmeli."""
  future_date = (datetime.now() + timedelta(days=15)).strftime("%Y-%m-%d")
  past_date = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")

  client.post(
      "/add",
      data={"name": "Aktif Sporcu", "plan": "1 Aylik", "end_date": future_date},
  )
  client.post(
      "/add",
      data={"name": "Suresi Biten", "plan": "1 Aylik", "end_date": past_date},
  )

  # ID 1: Aktif Sporcu -> Giris basarili olmali
  res_ok = client.post("/checkin/1", follow_redirects=True)
  assert b"salona giris yapti" in res_ok.data

  # ID 2: Suresi Biten -> Giris reddedilmeli
  res_fail = client.post("/checkin/2", follow_redirects=True)
  assert b"GIRIS REDDEDILDI" in res_fail.data


def test_freeze_blocks_checkin(client):
  """4. Dondurulan uyelikte salona giris engellenmeli, aktif edilince acilmali."""
  future_date = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
  client.post(
      "/add",
      data={"name": "Can Yildiz", "plan": "3 Aylik", "end_date": future_date},
  )

  # Uyelik dondur
  client.post("/toggle-freeze/1", follow_redirects=True)
  res_frozen = client.post("/checkin/1", follow_redirects=True)
  assert b"uyeligi dondurulmustur" in res_frozen.data

  # Tekrar aktif et
  client.post("/toggle-freeze/1", follow_redirects=True)
  res_unfrozen = client.post("/checkin/1", follow_redirects=True)
  assert b"salona giris yapti" in res_unfrozen.data


def test_bmi_calculation_and_trainer_assignment(client):
  """5. VKI (BMI) hesaplamasi ve antrenor atamasi dogru kaydedilmeli."""
  future_date = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
  client.post(
      "/add",
      data={"name": "Zeynep Ak", "plan": "1 Aylik", "end_date": future_date},
  )

  client.post(
      "/bmi/1", data={"height": "175", "weight": "70"}, follow_redirects=True
  )
  res = client.post(
      "/assign-trainer/1",
      data={"trainer": "Burak Hoca - Hipertrofi"},
      follow_redirects=True,
  )
  assert b"22.9 (Normal)" in res.data
  assert b"Burak Hoca - Hipertrofi" in res.data


def test_search_filter_and_vip_upgrade(client):
  """6. Arama filtresi ve VIP paket yukseltme dogru calismali."""
  future_date = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
  client.post(
      "/add",
      data={"name": "Ali Veli", "plan": "1 Aylik", "end_date": future_date},
  )

  client.post("/upgrade/1", data={"new_plan": "12 Aylik"}, follow_redirects=True)
  res_search = client.get("/?q=ali")
  assert b"12 Aylik" in res_search.data