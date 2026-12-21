# Backend memory

## 2026-12-21

- `backend/requirements.txt` now constrains reportlab to `<5.1`, because 5.1 and newer require Python 3.10. The project retains Python 3.9 support.
- Validation on Python 3.9.25: app import passed, strict lint passed, and all 185 backend tests passed.
