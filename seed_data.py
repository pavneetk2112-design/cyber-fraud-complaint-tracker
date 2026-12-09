"""Generates sample data: python seed_data.py  (default 300 complaints)"""
import random
import sys
from datetime import datetime, timedelta
from db import db, complaints, victims, fs, ensure_indexes, is_connected

random.seed(7)

CITIES = ["Phagwara", "Jalandhar", "Ludhiana", "Amritsar", "Patiala",
          "Chandigarh", "Bathinda", "Mohali", "Hoshiarpur", "Kapurthala"]
SCAM_TYPES = ["UPI Fraud", "OTP Scam", "Fake Job Offer", "Lottery Scam",
              "KYC Update Scam", "Investment Fraud", "Loan App Harassment",
              "Fake Customer Care"]
FIRST = ["Aman", "Simran", "Harpreet", "Gurpreet", "Rohit", "Neha", "Karan",
         "Pooja", "Jaspreet", "Manpreet", "Ankit", "Kavita", "Sandeep",
         "Ritu", "Vikram", "Anjali", "Rahul", "Divya", "Tarun", "Komal"]
LAST = ["Singh", "Kaur", "Sharma", "Verma", "Gill", "Sidhu", "Kumar",
        "Mehta", "Arora", "Bhatia"]
EVIDENCE_TYPES = ["screenshot", "chat", "call_recording", "transaction_id", "email"]
STATUS_FLOW = ["Registered", "Under Investigation", "Resolved", "Closed"]


def phone():
    return "9" + "".join(random.choice("0123456789") for _ in range(9))


def make_evidence():
    out = []
    for _ in range(random.randint(1, 3)):
        t = random.choice(EVIDENCE_TYPES)
        if t == "chat":
            out.append({"type": t, "text": "Send OTP to claim your reward"})
        elif t == "transaction_id":
            out.append({"type": t, "txnId": "TXN" + str(random.randint(10**9, 10**10 - 1))})
        else:
            out.append({"type": t, "file": f"{t}_{random.randint(1, 999)}.png"})
    return out


def sample_image(doc):
    """Draws a fake payment-screenshot PNG (needs Pillow, which comes with Streamlit)."""
    import io
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (520, 340), "#F4F7FA")
    d = ImageDraw.Draw(img)
    try:
        f_big = ImageFont.load_default(size=30)
        f_mid = ImageFont.load_default(size=20)
    except TypeError:
        f_big = f_mid = ImageFont.load_default()
    d.rectangle([0, 0, 520, 70], fill="#0B1F33")
    d.text((20, 18), "UPI PAYMENT RECEIPT", fill="white", font=f_big)
    d.text((20, 100), "Paid to: " + (doc["scammer"]["upiId"] or "unknown"), fill="#1B2A3A", font=f_mid)
    d.text((20, 140), "Amount: Rs " + str(doc["amountLost"]), fill="#1B2A3A", font=f_big)
    d.text((20, 195), "Txn ID: TXN" + str(random.randint(10**9, 10**10 - 1)), fill="#5B6B7B", font=f_mid)
    d.text((20, 235), "Date: " + doc["date"].strftime("%d-%m-%Y"), fill="#5B6B7B", font=f_mid)
    d.text((20, 285), "STATUS: SUCCESS", fill="#12B5A6", font=f_mid)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main(n=300):
    if not is_connected():
        print("ERROR: MongoDB is not running. Start the MongoDB service first.")
        sys.exit(1)
    complaints.drop()
    victims.drop()
    db["fs.files"].drop()
    db["fs.chunks"].drop()
    ensure_indexes()

    vlist = []
    for _ in range(80):
        vlist.append({
            "name": f"{random.choice(FIRST)} {random.choice(LAST)}",
            "age": random.randint(18, 70),
            "city": random.choice(CITIES),
            "phone": phone(),
        })
    res = victims.insert_many(vlist)
    victim_ids = res.inserted_ids

    # A few "repeat offenders" appear in many complaints
    repeat_pool = [(phone(), f"scam{i}@upi") for i in range(8)]
    normal_pool = [(phone(), f"user{i}@upi") for i in range(60)]

    docs = []
    now = datetime.now()
    for i in range(n):
        sp = random.choice(repeat_pool) if random.random() < 0.45 else random.choice(normal_pool)
        d = now - timedelta(days=random.randint(0, 330))
        steps = random.randint(1, 4)
        history, cur = [], d
        for s in STATUS_FLOW[:steps]:
            history.append({"status": s, "on": cur})
            cur += timedelta(days=random.randint(1, 10))
        docs.append({
            "complaintNo": 1001 + i,
            "complaintId": f"CF-{1001 + i}",
            "victimId": random.choice(victim_ids),
            "scamType": random.choice(SCAM_TYPES),
            "amountLost": random.choice([500, 1200, 2500, 5000, 8000, 12500, 25000, 50000, 120000]),
            "city": random.choice(CITIES),
            "date": d,
            "scammer": {"phone": sp[0], "upiId": sp[1]},
            "evidence": make_evidence(),
            "statusHistory": history,
            "currentStatus": history[-1]["status"],
        })
    # attach sample screenshots (stored in GridFS) to the first 15 complaints
    try:
        for doc in docs[:15]:
            data = sample_image(doc)
            fid = fs.put(data, filename=doc["complaintId"] + "_receipt.png",
                         contentType="image/png", complaintId=doc["complaintId"])
            doc["evidence"].append({"type": "photo", "filename": doc["complaintId"] + "_receipt.png",
                                    "fileId": fid, "contentType": "image/png", "size": len(data)})
    except Exception as e:
        print("Sample images skipped:", e)
    complaints.insert_many(docs)
    print(f"Done: {victims.count_documents({})} victims, {complaints.count_documents({})} complaints inserted.")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
