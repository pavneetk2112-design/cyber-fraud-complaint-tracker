"""Cyber Fraud Complaint Tracker - Streamlit + MongoDB (PyMongo + GridFS)"""
import json
import re
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

from db import db, complaints, victims, fs, is_connected, ensure_indexes, save_upload, read_file

NAVY, TEAL, AMBER, RED = "#0B1F33", "#12B5A6", "#F5A524", "#E5484D"
STATUSES = ["Registered", "Under Investigation", "Resolved", "Closed"]
SCAM_TYPES = ["UPI Fraud", "OTP Scam", "Fake Job Offer", "Lottery Scam", "KYC Update Scam",
              "Investment Fraud", "Loan App Harassment", "Fake Customer Care"]
FILE_TYPES = ["png", "jpg", "jpeg", "webp", "pdf", "docx", "txt", "csv", "xlsx"]

st.set_page_config(page_title="Cyber Fraud Complaint Tracker", page_icon="🛡️", layout="wide")

# ------------------------------------------------------------------ styling
st.markdown(f"""
<style>
#MainMenu, footer {{visibility: hidden;}}
.block-container {{padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1250px;}}
[data-testid="stSidebar"] {{background: {NAVY};}}
[data-testid="stSidebar"] * {{color: #E6EEF5;}}
[data-testid="stSidebar"] hr {{border-color: #24415E;}}
.brand {{font-size: 1.25rem; font-weight: 700; color: white; margin-bottom: .2rem;}}
.brand-sub {{font-size: .8rem; color: #8FB3C9; margin-bottom: 1rem;}}
.banner {{background: linear-gradient(120deg, {NAVY} 0%, #14506B 60%, {TEAL} 100%);
         border-radius: 16px; padding: 1.4rem 1.8rem; margin-bottom: 1.2rem; color: white;}}
.banner h1 {{margin: 0; font-size: 1.8rem; color: white; padding: 0;}}
.banner p {{margin: .3rem 0 0 0; color: #CFE6EE; font-size: .98rem;}}
.kpi {{background: white; border-radius: 14px; padding: 1rem 1.2rem; box-shadow: 0 2px 10px rgba(11,31,51,.08);}}
.kpi-l {{font-size: .8rem; color: #5B6B7B; text-transform: uppercase; letter-spacing: .04em;}}
.kpi-v {{font-size: 1.9rem; font-weight: 700; color: {NAVY}; line-height: 1.25;}}
.kpi-s {{font-size: .78rem; color: #8A98A6;}}
.pill {{display: inline-block; padding: .15rem .7rem; border-radius: 999px; font-size: .78rem; font-weight: 600; color: white;}}
div[data-testid="stVerticalBlockBorderWrapper"] {{border-radius: 14px;}}
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {{border-radius: 10px; font-weight: 600;}}
h2, h3 {{color: {NAVY};}}
</style>
""", unsafe_allow_html=True)

if not is_connected():
    st.error("MongoDB is not running. Start the MongoDB service (services.msc > MongoDB Server > Start), then run: python seed_data.py")
    st.stop()
ensure_indexes()


# ------------------------------------------------------------------ helpers
def banner(title, subtitle):
    st.markdown(f'<div class="banner"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def kpi(col, label, value, sub="", accent=TEAL):
    col.markdown(f'<div class="kpi" style="border-left:5px solid {accent}"><div class="kpi-l">{label}</div>'
                 f'<div class="kpi-v">{value}</div><div class="kpi-s">{sub}</div></div>', unsafe_allow_html=True)


def pill(status):
    colors = {"Registered": "#6B7C8F", "Under Investigation": AMBER, "Resolved": TEAL, "Closed": NAVY}
    return f'<span class="pill" style="background:{colors.get(status, "#6B7C8F")}">{status}</span>'


def bar_h(df, cat, val, title_val, color=TEAL, height=300):
    return (alt.Chart(df).mark_bar(cornerRadiusEnd=5, color=color)
            .encode(x=alt.X(f"{val}:Q", title=title_val), y=alt.Y(f"{cat}:N", sort="-x", title=None),
                    tooltip=[cat, val])
            .properties(height=height, width="container"))


def evidence_detail(ev):
    return ev.get("filename") or ev.get("file") or ev.get("text") or ev.get("txnId") or ev.get("note") or ""


def show_evidence(ev, key):
    """Show one evidence entry: image preview, or download button, or plain text."""
    with st.container(border=True):
        if "fileId" in ev:
            try:
                data = read_file(ev["fileId"])
            except Exception:
                st.caption(f"File missing: {ev.get('filename', '')}")
                return
            if str(ev.get("contentType", "")).startswith("image/"):
                st.image(data, caption=ev.get("filename", ""), width=380)
            else:
                st.markdown(f"**📄 {ev.get('filename', 'document')}**  ·  {ev.get('size', 0) // 1024 + 1} KB")
            st.download_button("⬇ Download", data, file_name=ev.get("filename", "file"),
                               mime=ev.get("contentType", "application/octet-stream"), key=key)
        else:
            st.markdown(f"**{ev.get('type', 'note').title()}**: {evidence_detail(ev)}")


# ------------------------------------------------------------------ sidebar
PAGES = ["📊 Dashboard", "📝 Register Complaint", "🔄 Case Tracking", "🖼️ Evidence Gallery",
         "🚨 Repeat Scammers", "🔍 Search & Filter", "⚡ Index Performance", "🧾 Data Model"]
st.sidebar.markdown('<div class="brand">🛡️ Cyber Fraud Tracker</div><div class="brand-sub">MongoDB · PyMongo · GridFS</div>',
                    unsafe_allow_html=True)
page = st.sidebar.radio("Navigation", PAGES, label_visibility="collapsed")
st.sidebar.markdown("---")
st.sidebar.caption(f"Complaints: {complaints.count_documents({})}  |  Victims: {victims.count_documents({})}  |  "
                   f"Files: {db['fs.files'].count_documents({})}")


# ================================================================ Dashboard
if page == PAGES[0]:
    banner("Dashboard", "Live overview of every complaint stored in MongoDB")
    total = complaints.count_documents({})
    if total == 0:
        st.warning("No data yet. Run:  python seed_data.py")
        st.stop()
    loss = list(complaints.aggregate([{"$group": {"_id": None, "t": {"$sum": "$amountLost"}}}]))[0]["t"]
    open_cases = complaints.count_documents({"currentStatus": {"$in": ["Registered", "Under Investigation"]}})
    solved = complaints.count_documents({"currentStatus": {"$in": ["Resolved", "Closed"]}})
    files = db["fs.files"].count_documents({})
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Total complaints", f"{total:,}", "all scam types", TEAL)
    kpi(c2, "Money lost", f"₹{loss:,}", "reported by victims", AMBER)
    kpi(c3, "Open cases", f"{open_cases:,}", f"{solved:,} resolved or closed", RED)
    kpi(c4, "Evidence files", f"{files:,}", "photos and documents (GridFS)", NAVY)
    st.write("")

    left, right = st.columns([3, 2])
    with left:
        with st.container(border=True):
            st.subheader("Loss by scam type")
            st.caption("$group + $sum")
            data = list(complaints.aggregate([
                {"$group": {"_id": "$scamType", "totalLoss": {"$sum": "$amountLost"}, "complaints": {"$sum": 1}}},
                {"$sort": {"totalLoss": -1}}]))
            df = pd.DataFrame(data).rename(columns={"_id": "scamType"})
            st.altair_chart(bar_h(df, "scamType", "totalLoss", "Money lost (₹)", TEAL, 300))
    with right:
        with st.container(border=True):
            st.subheader("Case status")
            st.caption("$group on currentStatus")
            data = list(complaints.aggregate([{"$group": {"_id": "$currentStatus", "n": {"$sum": 1}}}]))
            df = pd.DataFrame(data).rename(columns={"_id": "status"})
            donut = (alt.Chart(df).mark_arc(innerRadius=60)
                     .encode(theta="n:Q",
                             color=alt.Color("status:N", scale=alt.Scale(domain=STATUSES, range=["#6B7C8F", AMBER, TEAL, NAVY]),
                                             legend=alt.Legend(orient="bottom", title=None)),
                             tooltip=["status", "n"])
                     .properties(height=300, width="container"))
            st.altair_chart(donut)

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader("Monthly trend")
            st.caption("$dateToString")
            data = list(complaints.aggregate([
                {"$group": {"_id": {"$dateToString": {"format": "%Y-%m", "date": "$date"}}, "complaints": {"$sum": 1}}},
                {"$sort": {"_id": 1}}]))
            df = pd.DataFrame(data).rename(columns={"_id": "month"})
            line = (alt.Chart(df).mark_line(point=True, color=TEAL, strokeWidth=3)
                    .encode(x=alt.X("month:N", sort=None, title=None), y=alt.Y("complaints:Q", title="Complaints"),
                            tooltip=["month", "complaints"])
                    .properties(height=260, width="container"))
            st.altair_chart(line)
    with right:
        with st.container(border=True):
            st.subheader("City-wise complaints")
            st.caption("$group + $sum")
            data = list(complaints.aggregate([{"$group": {"_id": "$city", "complaints": {"$sum": 1}}},
                                              {"$sort": {"complaints": -1}}]))
            df = pd.DataFrame(data).rename(columns={"_id": "city"})
            st.altair_chart(bar_h(df, "city", "complaints", "Complaints", AMBER, 260))

    with st.container(border=True):
        st.subheader("Latest complaints")
        recent = list(complaints.find({}, {"_id": 0, "complaintId": 1, "scamType": 1, "amountLost": 1, "city": 1,
                                           "currentStatus": 1, "date": 1}).sort("date", -1).limit(8))
        st.dataframe(pd.DataFrame(recent), hide_index=True)


# ============================================================ Register
elif page == PAGES[1]:
    banner("Register Complaint", "Record a new fraud case and attach photos or documents as evidence")
    with st.form("reg", clear_on_submit=True):
        with st.container(border=True):
            st.subheader("1. Victim details")
            a, b = st.columns(2)
            name = a.text_input("Victim name")
            vphone = b.text_input("Victim phone (10 digits)", max_chars=10)
            age = a.number_input("Age", 10, 100, 25)
            city = b.text_input("City", "Phagwara")
        with st.container(border=True):
            st.subheader("2. Complaint details")
            c, d = st.columns(2)
            scam = c.selectbox("Scam type", SCAM_TYPES)
            amount = d.number_input("Amount lost (₹)", 0, 10_000_000, 5000, step=500)
            sphone = c.text_input("Scammer phone / number")
            supi = d.text_input("Scammer UPI ID (optional)")
            note = st.text_area("What happened? (optional)", height=90)
        with st.container(border=True):
            st.subheader("3. Evidence: photos and documents")
            files = st.file_uploader("Upload screenshots, photos, PDF or documents (you can select several)",
                                     type=FILE_TYPES, accept_multiple_files=True)
        ok = st.form_submit_button("Submit complaint", type="primary")

    if ok:
        if not name.strip() or not sphone.strip():
            st.error("Victim name and scammer phone are required.")
        elif not re.fullmatch(r"\d{10}", vphone or ""):
            st.error("Victim phone must be exactly 10 digits.")
        else:
            v = victims.find_one({"phone": vphone})
            vid = v["_id"] if v else victims.insert_one(
                {"name": name.strip(), "age": int(age), "city": city, "phone": vphone}).inserted_id
            last = complaints.find_one(sort=[("complaintNo", -1)])
            no = (last["complaintNo"] + 1) if last else 1001
            cid = f"CF-{no}"
            evidence = [save_upload(f, cid) for f in (files or [])]
            if note.strip():
                evidence.append({"type": "note", "note": note.strip()})
            now = datetime.now()
            complaints.insert_one({
                "complaintNo": no, "complaintId": cid, "victimId": vid, "scamType": scam,
                "amountLost": int(amount), "city": city, "date": now,
                "scammer": {"phone": sphone.strip(), "upiId": supi.strip()},
                "evidence": evidence,
                "statusHistory": [{"status": "Registered", "on": now, "note": "Complaint registered"}],
                "currentStatus": "Registered"})
            st.success(f"✅ Complaint registered: **{cid}**  ·  {len(files or [])} file(s) stored in MongoDB (GridFS)")
            prev = complaints.count_documents({"scammer.phone": sphone.strip()})
            if prev > 1:
                st.warning(f"⚠️ This scammer number already appears in {prev} complaints (repeat offender).")


# ============================================================ Case Tracking
elif page == PAGES[2]:
    banner("Case Tracking", "Open a case, view evidence, update its status and attach more files")
    ids = [d["complaintId"] for d in complaints.find({}, {"complaintId": 1, "_id": 0}).sort("complaintNo", -1)]
    if not ids:
        st.info("No complaints yet.")
        st.stop()
    cid = st.selectbox("Select complaint", ids)
    doc = complaints.find_one({"complaintId": cid})
    joined = list(complaints.aggregate([
        {"$match": {"complaintId": cid}},
        {"$lookup": {"from": "victims", "localField": "victimId", "foreignField": "_id", "as": "victim"}},
        {"$unwind": {"path": "$victim", "preserveNullAndEmptyArrays": True}}]))[0]
    vic = joined.get("victim", {})

    top = st.columns([2, 2, 1])
    with top[0]:
        with st.container(border=True):
            st.subheader(f"{joined['complaintId']} · {joined['scamType']}")
            st.markdown(pill(joined["currentStatus"]), unsafe_allow_html=True)
            st.write(f"**Amount lost:** ₹{joined['amountLost']:,}")
            st.write(f"**City:** {joined['city']}")
            st.write(f"**Date:** {joined['date']:%d %b %Y}")
    with top[1]:
        with st.container(border=True):
            st.subheader("Victim ($lookup)")
            st.write(f"**Name:** {vic.get('name', '-')}")
            st.write(f"**Age:** {vic.get('age', '-')}")
            st.write(f"**Phone:** {vic.get('phone', '-')}")
    with top[2]:
        with st.container(border=True):
            st.subheader("Scammer")
            st.write(f"**Phone:** {joined['scammer']['phone']}")
            st.write(f"**UPI:** {joined['scammer'].get('upiId') or '-'}")

    tab_ev, tab_hist, tab_upd, tab_add = st.tabs(["🖼️ Evidence", "🕘 Status history", "🔄 Update status", "➕ Add evidence"])

    with tab_ev:
        evs = joined.get("evidence", [])
        if not evs:
            st.info("No evidence attached yet.")
        cols = st.columns(2)
        for i, ev in enumerate(evs):
            with cols[i % 2]:
                show_evidence(ev, key=f"dl_{cid}_{i}")

    with tab_hist:
        hist = pd.DataFrame(joined["statusHistory"])
        hist["on"] = pd.to_datetime(hist["on"]).dt.strftime("%d %b %Y %H:%M")
        st.dataframe(hist, hide_index=True)

    with tab_upd:
        with st.form(f"upd_{cid}"):
            new = st.selectbox("New status", STATUSES, index=STATUSES.index(joined["currentStatus"]))
            note = st.text_input("Note (optional)")
            go = st.form_submit_button("Update status ($set + $push)", type="primary")
        if go:
            complaints.update_one({"_id": doc["_id"]}, {
                "$set": {"currentStatus": new},
                "$push": {"statusHistory": {"status": new, "on": datetime.now(), "note": note}}})
            st.success("Status updated.")
            st.rerun()
        st.divider()
        sure = st.checkbox("I want to delete this complaint and its files", key=f"sure_{cid}")
        if st.button("🗑️ Delete complaint (deleteOne)", disabled=not sure, key=f"del_{cid}"):
            for ev in doc.get("evidence", []):
                if "fileId" in ev:
                    try:
                        fs.delete(ev["fileId"])
                    except Exception:
                        pass
            complaints.delete_one({"_id": doc["_id"]})
            st.success("Deleted.")
            st.rerun()

    with tab_add:
        with st.form(f"add_{cid}", clear_on_submit=True):
            more = st.file_uploader("Add more photos or documents", type=FILE_TYPES, accept_multiple_files=True)
            add = st.form_submit_button("Upload to this case", type="primary")
        if add:
            if not more:
                st.warning("Choose at least one file.")
            else:
                entries = [save_upload(f, cid) for f in more]
                complaints.update_one({"_id": doc["_id"]}, {"$push": {"evidence": {"$each": entries}}})
                st.success(f"{len(entries)} file(s) added.")
                st.rerun()


# ============================================================ Evidence Gallery
elif page == PAGES[3]:
    banner("Evidence Gallery", "All photos and documents stored in MongoDB GridFS")
    rows = list(complaints.find({"evidence.fileId": {"$exists": True}},
                                {"complaintId": 1, "scamType": 1, "evidence": 1}).sort("complaintNo", -1).limit(60))
    items = [(r["complaintId"], r["scamType"], ev) for r in rows for ev in r["evidence"] if "fileId" in ev]
    if not items:
        st.info("No files uploaded yet. Register a complaint and attach a photo, or run: python seed_data.py")
        st.stop()
    imgs = [i for i in items if str(i[2].get("contentType", "")).startswith("image/")]
    docs_ = [i for i in items if i not in imgs]
    st.subheader(f"Photos ({len(imgs)})")
    cols = st.columns(3)
    for n, (cid, scam, ev) in enumerate(imgs[:15]):
        with cols[n % 3]:
            with st.container(border=True):
                try:
                    st.image(read_file(ev["fileId"]), caption=f"{cid} · {scam}")
                except Exception:
                    st.caption("File missing")
    if docs_:
        st.subheader(f"Documents ({len(docs_)})")
        for n, (cid, scam, ev) in enumerate(docs_[:20]):
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                c1.write(f"📄 **{ev['filename']}**  ·  {cid} · {scam}")
                try:
                    c2.download_button("Download", read_file(ev["fileId"]), file_name=ev["filename"],
                                       mime=ev.get("contentType", "application/octet-stream"), key=f"gal_{n}")
                except Exception:
                    c2.caption("missing")


# ============================================================ Repeat Scammers
elif page == PAGES[4]:
    banner("Repeat Scammer Detection", "Numbers that appear in many complaints, found with the aggregation pipeline")
    min_c = st.slider("Minimum complaints against the same number", 2, 20, 5)
    data = list(complaints.aggregate([
        {"$group": {"_id": "$scammer.phone", "complaints": {"$sum": 1}, "totalLoss": {"$sum": "$amountLost"},
                    "scamTypes": {"$addToSet": "$scamType"}, "cities": {"$addToSet": "$city"}}},
        {"$match": {"complaints": {"$gte": min_c}}},
        {"$sort": {"complaints": -1}}]))
    if not data:
        st.info("No repeat scammers at this threshold.")
    else:
        df = pd.DataFrame(data).rename(columns={"_id": "scammerPhone"})
        c1, c2, c3 = st.columns(3)
        kpi(c1, "Repeat numbers", len(df), f"with {min_c}+ complaints", RED)
        kpi(c2, "Top offender", df.iloc[0]["scammerPhone"], f"{df.iloc[0]['complaints']} complaints", AMBER)
        kpi(c3, "Combined loss", f"₹{int(df['totalLoss'].sum()):,}", "across these numbers", TEAL)
        st.write("")
        l, r = st.columns([3, 2])
        with l:
            with st.container(border=True):
                st.altair_chart(bar_h(df.head(12), "scammerPhone", "complaints", "Complaints", RED, 320))
        with r:
            with st.container(border=True):
                show = df.copy()
                show["scamTypes"] = show["scamTypes"].apply(len)
                show["cities"] = show["cities"].apply(len)
                st.dataframe(show, hide_index=True, height=320)
        with st.container(border=True):
            pick = st.selectbox("Drill down: complaints for scammer number", df["scammerPhone"].tolist())
            rows = list(complaints.find({"scammer.phone": pick},
                                        {"_id": 0, "complaintId": 1, "scamType": 1, "amountLost": 1,
                                         "city": 1, "currentStatus": 1, "date": 1}).sort("date", -1))
            st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.code("""db.complaints.aggregate([
  { $group: { _id: "$scammer.phone", complaints: { $sum: 1 }, totalLoss: { $sum: "$amountLost" } } },
  { $match: { complaints: { $gte: %d } } },
  { $sort: { complaints: -1 } }
])""" % min_c, language="javascript")


# ============================================================ Search & Filter
elif page == PAGES[5]:
    banner("Search & Filter", "Build queries with comparison, logical and array operators")
    with st.container(border=True):
        a, b, c = st.columns(3)
        min_amt = a.number_input("Min amount (₹)", 0, 10_000_000, 0, step=1000)
        scam = b.selectbox("Scam type", ["Any"] + SCAM_TYPES)
        ev = c.selectbox("Has evidence type", ["Any", "photo", "document", "note", "screenshot", "chat", "call_recording", "transaction_id", "email"])
        d, e = st.columns([2, 1])
        sel_cities = d.multiselect("Cities ($in)", sorted(complaints.distinct("city")))
        phone_q = e.text_input("Scammer phone (exact)")
        with_file = st.checkbox("Only complaints with an uploaded file")

    q = {}
    if min_amt:
        q["amountLost"] = {"$gte": int(min_amt)}
    if scam != "Any":
        q["scamType"] = scam
    if ev != "Any":
        q["evidence"] = {"$elemMatch": {"type": ev}}
    if sel_cities:
        q["city"] = {"$in": sel_cities}
    if phone_q:
        q["scammer.phone"] = phone_q.strip()
    if with_file:
        q["evidence.fileId"] = {"$exists": True}

    st.code(f"db.complaints.find({json.dumps(q, default=str)})", language="javascript")
    res = list(complaints.find(q, {"_id": 0, "complaintId": 1, "scamType": 1, "amountLost": 1, "city": 1,
                                   "currentStatus": 1, "scammer.phone": 1}).sort("amountLost", -1).limit(200))
    st.markdown(f"**{len(res)} result(s)** (max 200 shown)")
    if res:
        df = pd.json_normalize(res)
        st.dataframe(df, hide_index=True)
        st.download_button("⬇ Download results as CSV", df.to_csv(index=False).encode("utf-8"),
                           file_name="complaints.csv", mime="text/csv")


# ============================================================ Index Performance
elif page == PAGES[6]:
    banner("Index Performance", "Compare a collection scan with an index scan using explain()")
    top = list(complaints.aggregate([{"$group": {"_id": "$scammer.phone", "n": {"$sum": 1}}},
                                     {"$sort": {"n": -1}}, {"$limit": 1}]))
    default_phone = top[0]["_id"] if top else ""
    with st.container(border=True):
        phone_q = st.text_input("Scammer phone to search", default_phone)
        run_it = st.button("Run explain()", type="primary")
    if run_it:
        def run(hint):
            cmd = {"explain": {"find": "complaints", "filter": {"scammer.phone": phone_q}, "hint": hint},
                   "verbosity": "executionStats"}
            return db.command(cmd)["executionStats"]
        no_idx = run({"$natural": 1})
        with_idx = run({"scammer.phone": 1})
        c1, c2 = st.columns(2)
        kpi(c1, "Without index (COLLSCAN)", f"{no_idx['totalDocsExamined']} docs examined",
            f"{no_idx['executionTimeMillis']} ms", RED)
        kpi(c2, "With index (IXSCAN)", f"{with_idx['totalDocsExamined']} docs examined",
            f"{with_idx['executionTimeMillis']} ms", TEAL)
        st.success("The index examines only matching documents instead of scanning the whole collection.")
    st.subheader("Indexes on complaints")
    st.json(json.loads(json.dumps(complaints.index_information(), default=str)))


# ============================================================ Data Model
elif page == PAGES[7]:
    banner("Data Model", "Embedded documents, normalized references and GridFS file storage")
    with st.container(border=True):
        st.markdown("**Embedded** (inside `complaints`): `scammer`, `evidence[]`, `statusHistory[]`  \n"
                    "**Normalized** (`victims` collection, linked by `victimId`): one victim can file many complaints  \n"
                    "**GridFS** (`fs.files` + `fs.chunks`): uploaded photos and documents; each evidence entry keeps the `fileId`")
    l, r = st.columns(2)
    sample = complaints.find_one({"evidence.fileId": {"$exists": True}}, {"_id": 0}) or complaints.find_one({}, {"_id": 0})
    with l:
        st.subheader("Sample complaint")
        if sample:
            st.json(json.loads(json.dumps(sample, default=str)), expanded=True)
    with r:
        v = victims.find_one({}, {"_id": 0})
        st.subheader("Sample victim")
        if v:
            st.json(json.loads(json.dumps(v, default=str)))
        f = db["fs.files"].find_one({}, {"_id": 0})
        st.subheader("Sample GridFS file record")
        if f:
            st.json(json.loads(json.dumps(f, default=str)))
