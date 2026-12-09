# Cyber Fraud Complaint Tracker (CAB303 MongoDB Project)

Records online-fraud complaints (UPI, OTP, fake jobs...), tracks case status, and detects repeat scammers.
Stack: **MongoDB + Python (PyMongo) + Streamlit**.

## Run (Windows)
1. Install MongoDB Community Server (keep "Install as Service" ticked) and Python 3.9+.
2. Open a terminal in this folder and run:
   ```
   pip install -r requirements.txt
   python seed_data.py
   streamlit run app.py
   ```
   (or just double-click `run_windows.bat`)
3. Browser opens at http://localhost:8501

Check MongoDB is running: open `mongosh` -> should connect. If not: Win+R -> `services.msc` -> start "MongoDB Server".

## Files
| File | Purpose |
|---|---|
| db.py | MongoDB connection + indexes |
| seed_data.py | 300 sample complaints, 80 victims |
| app.py | Streamlit app (7 pages) |
| practicals/ | Shell scripts for every lab practical (01-08) |
| VIVA_NOTES.md | Presentation flow + viva Q&A |

## Syllabus coverage
Embedded + normalized models (Unit II) - CRUD (III) - aggregation, indexes, $elemMatch, operators (IV) - PyMongo (V) - SQL vs NoSQL discussion (VI).
