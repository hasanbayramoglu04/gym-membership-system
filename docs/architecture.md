# Sistem Mimarisi ve Veri Modeli

## 1. Mimari Yapı
- **Backend:** Python 3.11 & Flask Web Framework
- **Veritabanı:** SQLite (`gym.db`)
- **Test Otomasyonu:** Pytest (`tests/test_app.py`)
- **Konteynerleştirme:** Docker
- **CI/CD:** GitHub Actions
- **Cloud Platform:** Render (PaaS)

## 2. Veri Modeli (`members` Tablosu - v2.0)
| Alan Adı | Veri Tipi | Açıklama |
| :--- | :--- | :--- |
| `id` | INTEGER (PK) | Otomatik artan benzersiz üye numarası |
| `name` | TEXT | Üyenin adı ve soyadı |
| `phone` | TEXT | Üyenin iletişim numarası |
| `plan` | TEXT | Üyelik paketi (`1 Aylik`, `3 Aylik`, `12 Aylik`) |
| `end_date` | TEXT | Üyelik bitiş tarihi (`YYYY-MM-DD`) |
| `visit_count` | INTEGER | Toplam salona giriş (check-in) sayısı |
| `last_visit` | TEXT | Son salona giriş tarih ve saati |
| `is_frozen` | INTEGER | Üyelik dondurma durumu (`0`: Aktif, `1`: Dondurulmuş) |
| `bmi_info` | TEXT | Hesaplanan Vücut Kitle İndeksi ve durumu |
| `trainer` | TEXT | Atanan antrenör ve antrenman programı |