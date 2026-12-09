"""Cyber Fraud Complaint Tracker - Streamlit + MongoDB (PyMongo)"""
import json
from datetime import datetime
import pandas as pd
import streamlit as st
from db import db, complaints, victims, is_connected, ensure_indexes

st.set_page_config(page_title="Cyber Fraud Complaint Tracker", page_icon="🛡️", layout="wide")

if not is_connected():
    st.error("MongoDB is not running. Start MongoDB service, then run:  python seed_data.py")
    st.stop()
ensure_indexes()

STATUSES = ["Registered", "Under Investigation", "Resolved", "Closed"]
SCAM_TYPES = ["UPI Fraud", "OTP Scam", "Fake Job Offer", "Lottery Scam", "KYC Update Scam",
              "Investment Fraud", "Loan App Harassment", "Fake Customer Care"]

st.sidebar.title("🛡️ Cyber Fraud Tracker")
page = st.sidebar.radio("Menu", [
    "📊 Dashboard", "📝 Register Complaint", "🔄 Case Tracking",
    "🚨 Repeat Scammers", "🔍 Search & Filter", "⚡ Index Performance", "🧾 Data Model"])
st.sidebar.caption(f"Complaints: {complaints.count_documents({})} | Victims: {victims.count_documents({})}")


# ---------------------------------------------------------------- Dashboard
if page == "📊 Dashboard":
    st.title("📊 Dashboard")
    total = complaints.count_documents({})
    if total == 0:
        st.warning("No data yet. Run:  python seed_data.py")
        st.stop()
    loss = list(complaints.aggregate([{"$group": {"_id": None, "t": {"$sum": "$amountLost"}}}]))[0]["t"]
    open_cases = complaints.count_documents({"currentStatus": {"$in": ["Registered", "Under Investigation"]}})
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Complaints", total)
    c2.metric("Total Money Lost", f"₹{loss:,}")
    c3.metric("Open Cases", open_cases)

    left, right = st.columns(2)
    with left:
        st.subheader("Loss by scam type ($group + $sum)")
        data = list(complaints.aggregate([
            {"$group": {"_id": "$scamType", "complaints": {"$sum": 1}, "totalLoss": {"$sum": "$amountLost"}}},
            {"$sort": {"totalLoss": -1}}]))
        df = pd.DataFrame(data).rename(columns={"_id": "scamType"})
        st.bar_chart(df.set_index("scamType")["totalLoss"])
        st.dataframe(df, use_container_width=True)
    with right:
        st.subheader("Monthly trend ($dateToString)")
        data = list(complaints.aggregate([
            {"$group": {"_id": {"$dateToString": {"format": "%Y-%m", "date": "$date"}},
                        "complaints": {"$sum": 1}}},
            {"$sort": {"_id": 1}}]))
        df = pd.DataFrame(data).rename(columns={"_id": "month"})
        st.line_chart(df.set_index("month")["complaints"])

    st.subheader("City-wise complaints")
    data = list(complaints.aggregate([
        {"$group": {"_id": "$city", "complaints": {"$sum": 1}, "avgLoss": {"$avg": "$amountLost"}}},
        {"$sort": {"complaints": -1}}]))
    df = pd.DataFrame(data).rename(columns={"_id": "city"})
    df["avgLoss"] = df["avgLoss"].round(0)
    st.bar_chart(df.set_index("city")["complaints"])


# ------------------------------------------------------ Register Complaint
elif page == "📝 Register Complaint":
    st.title("📝 Register New Complaint")
    with st.form("reg"):
        st.subheader("Victim details")
        a, b = st.columns(2)
        name = a.text_input("Victim name")
        vphone = b.text_input("Victim phone (10 digits)")
        age = a.number_input("Age", 10, 100, 25)
        city = b.text_input("City", "Phagwara")
        st.subheader("Complaint details")
        c, d = st.columns(2)
        scam = c.selectbox("Scam type", SCAM_TYPES)
        amount = d.number_input("Amount lost (₹)", 0, 10_000_000, 5000, step=500)
        sphone = c.text_input("Scammer phone")
        supi = d.text_input("Scammer UPI ID (optional)")
        ev_type = c.selectbox("Evidence type", ["screenshot", "chat", "call_recording", "transaction_id", "email"])
        ev_text = d.text_input("Evidence note / file name / transaction ID")
        ok = st.form_submit_button("Submit complaint")

    if ok:
        if not name or not vphone or not sphone:
            st.error("Victim name, victim phone and scammer phone are required.")
        else:
            v = victims.find_one({"phone": vphone})
            if v is None:
                vid = victims.insert_one({"name": name, "age": int(age), "city": city, "phone": vphone}).inserted_id
            else:
                vid = v["_id"]
            last = complaints.find_one(sort=[("complaintNo", -1)])
            no = (last["complaintNo"] + 1) if last else 1001
            now = datetime.now()
            complaints.insert_one({
                "complaintNo": no, "complaintId": f"CF-{no}", "victimId": vid,
                "scamType": scam, "amountLost": int(amount), "city": city, "date": now,
                "scammer": {"phone": sphone, "upiId": supi},
                "evidence": [{"type": ev_type, "note": ev_text}],
                "statusHistory": [{"status": "Registered", "on": now}],
                "currentStatus": "Registered"})
            st.success(f"Complaint registered: CF-{no}")
            prev = complaints.count_documents({"scammer.phone": sphone})
            if prev > 1:
                st.warning(f"⚠️ This scammer number is already in {prev} complaints (repeat offender).")


# ------------------------------------------------------------ Case Tracking
elif page == "🔄 Case Tracking":
    st.title("🔄 Case Tracking")
    cid = st.text_input("Enter Complaint ID", "CF-1001")
    doc = complaints.find_one({"complaintId": cid.strip().upper()})
    if doc is None:
        st.info("Complaint not found.")
    else:
        # $lookup joins the normalized victims collection
        joined = list(complaints.aggregate([
            {"$match": {"complaintId": doc["complaintId"]}},
            {"$lookup": {"from": "victims", "localField": "victimId", "foreignField": "_id", "as": "victim"}},
            {"$unwind": "$victim"}]))[0]
        a, b = st.columns(2)
        a.subheader(f"{joined['complaintId']} - {joined['scamType']}")
        a.write(f"**Amount lost:** ₹{joined['amountLost']:,}")
        a.write(f"**City:** {joined['city']}")
        a.write(f"**Current status:** {joined['currentStatus']}")
        a.write(f"**Scammer:** {joined['scammer']['phone']} / {joined['scammer'].get('upiId', '')}")
        b.subheader("Victim (via $lookup)")
        b.write(f"**Name:** {joined['victim']['name']}")
        b.write(f"**Age:** {joined['victim']['age']}")
        b.write(f"**Phone:** {joined['victim']['phone']}")
        st.subheader("Evidence (embedded array)")
        st.dataframe(pd.DataFrame(joined["evidence"]), use_container_width=True)
        st.subheader("Status history (embedded array)")
        st.dataframe(pd.DataFrame(joined["statusHistory"]), use_container_width=True)

        st.divider()
        new = st.selectbox("Update status to", STATUSES, index=STATUSES.index(joined["currentStatus"]))
        c1, c2 = st.columns(2)
        if c1.button("Update status ($set + $push)"):
            complaints.update_one({"_id": doc["_id"]}, {
                "$set": {"currentStatus": new},
                "$push": {"statusHistory": {"status": new, "on": datetime.now()}}})
            st.success("Status updated.")
            st.rerun()
        if c2.button("🗑️ Delete complaint (deleteOne)"):
            complaints.delete_one({"_id": doc["_id"]})
            st.success("Deleted.")
            st.rerun()


# ----------------------------------------------------------- Repeat Scammers
elif page == "🚨 Repeat Scammers":
    st.title("🚨 Repeat Scammer Detection")
    min_c = st.slider("Minimum complaints against same number", 2, 20, 3)
    data = list(complaints.aggregate([
        {"$group": {"_id": "$scammer.phone",
                    "complaints": {"$sum": 1},
                    "totalLoss": {"$sum": "$amountLost"},
                    "scamTypes": {"$addToSet": "$scamType"},
                    "cities": {"$addToSet": "$city"}}},
        {"$match": {"complaints": {"$gte": min_c}}},
        {"$sort": {"complaints": -1}}]))
    if data:
        df = pd.DataFrame(data).rename(columns={"_id": "scammerPhone"})
        st.dataframe(df, use_container_width=True)
        st.bar_chart(df.set_index("scammerPhone")["complaints"])
    else:
        st.info("No repeat scammers at this threshold.")
    st.code("""db.complaints.aggregate([
  { $group: { _id: "$scammer.phone", complaints: { $sum: 1 }, totalLoss: { $sum: "$amountLost" } } },
  { $match: { complaints: { $gte: %d } } },
  { $sort: { complaints: -1 } }
])""" % min_c, language="javascript")


# ---------------------------------------------------------- Search & Filter
elif page == "🔍 Search & Filter":
    st.title("🔍 Search & Filter (operators)")
    a, b, c = st.columns(3)
    min_amt = a.number_input("Min amount (₹)", 0, 10_000_000, 0, step=1000)
    scam = b.selectbox("Scam type", ["Any"] + SCAM_TYPES)
    ev = c.selectbox("Has evidence type", ["Any", "screenshot", "chat", "call_recording", "transaction_id", "email"])
    cities = sorted(complaints.distinct("city"))
    sel_cities = st.multiselect("Cities ($in)", cities)
    phone_q = st.text_input("Scammer phone (exact)")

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

    st.code(f"db.complaints.find({q})", language="javascript")
    res = list(complaints.find(q, {"_id": 0, "complaintId": 1, "scamType": 1, "amountLost": 1,
                                   "city": 1, "currentStatus": 1, "scammer.phone": 1}).sort("amountLost", -1).limit(200))
    st.write(f"**{len(res)} result(s)** (max 200 shown)")
    if res:
        df = pd.json_normalize(res)
        st.dataframe(df, use_container_width=True)


# --------------------------------------------------------- Index Performance
elif page == "⚡ Index Performance":
    st.title("⚡ Index Performance (explain)")
    st.write("Same query run twice: once forced as a **collection scan** and once using the **index** on `scammer.phone`.")
    top = list(complaints.aggregate([{"$group": {"_id": "$scammer.phone", "n": {"$sum": 1}}},
                                     {"$sort": {"n": -1}}, {"$limit": 1}]))
    default_phone = top[0]["_id"] if top else ""
    phone_q = st.text_input("Scammer phone to search", default_phone)
    if st.button("Run explain()"):
        def run(hint):
            cmd = {"explain": {"find": "complaints", "filter": {"scammer.phone": phone_q}, "hint": hint},
                   "verbosity": "executionStats"}
            return db.command(cmd)["executionStats"]
        no_idx = run({"$natural": 1})
        with_idx = run({"scammer.phone": 1})
        df = pd.DataFrame({
            "Metric": ["Documents examined", "Documents returned", "Execution time (ms)"],
            "Without index (COLLSCAN)": [no_idx["totalDocsExamined"], no_idx["nReturned"], no_idx["executionTimeMillis"]],
            "With index (IXSCAN)": [with_idx["totalDocsExamined"], with_idx["nReturned"], with_idx["executionTimeMillis"]]})
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.success("The index examines only matching documents instead of scanning the whole collection.")
    st.subheader("Indexes on complaints")
    st.json(json.loads(json.dumps(complaints.index_information(), default=str)))


# --------------------------------------------------------------- Data Model
elif page == "🧾 Data Model":
    st.title("🧾 Data Model: Embedded + Normalized")
    st.markdown("**Embedded** (inside `complaints`): `scammer`, `evidence[]`, `statusHistory[]` - always read together with the complaint.  \n"
                "**Normalized** (separate `victims` collection, linked by `victimId`): one victim can file many complaints.")
    sample = complaints.find_one({}, {"_id": 0})
    if sample:
        st.subheader("Sample complaint document")
        st.json(json.loads(json.dumps(sample, default=str)), expanded=True)
    v = victims.find_one({}, {"_id": 0})
    if v:
        st.subheader("Sample victim document")
        st.json(json.loads(json.dumps(v, default=str)))
