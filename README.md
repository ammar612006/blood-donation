# LifeLink — Streamlit Edition

This is a Streamlit frontend conversion of the supplied Flask + SQLite LifeLink project.

## Run on Windows

```powershell
cd lifelink-streamlit
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

## Included
- Dashboard with donor/request metrics and urgent requests
- Donor registration and self-service availability update
- Compatible donor search (exact matches first; available + 90-day eligibility rule)
- Blood request submission and donor responses
- Admin login, donor management, request status management and response review
- Learn page with the project's compatibility rules and tutorial video

## Demo admin login
- Username: `admin`
- Password: `admin123`

Change these demo credentials before deploying publicly. This conversion uses SQLite and includes the existing `blood.db` demo database from the Flask project.

## Notes
- The original Flask templates and REST endpoints are replaced by Streamlit page interactions.
- The existing database is reused; the Streamlit app includes the required table creation as a safety check.
- This is a coordination/demo tool, not medical advice. Healthcare professionals must confirm actual eligibility and compatibility.
