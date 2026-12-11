# Admin Panel (Flask)

Login + admin dashboard with Employees, Departments and Tasks (add / edit / delete).
Data is stored in plain Python lists, so it resets when the server restarts.

## Run
```
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 and log in with `admin` / `admin123`.

Optional environment variables: `ADMIN_USER`, `ADMIN_PASSWORD`, `SECRET_KEY`.
