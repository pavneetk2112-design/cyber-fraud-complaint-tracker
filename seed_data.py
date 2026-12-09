"""Generates sample data: python seed_data.py  (default 300 complaints)"""
import random
import sys
from datetime import datetime, timedelta
from db import db, complaints, victims, ensure_indexes, is_connected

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


def main(n=300):
    if not is_connected():
        print("ERROR: MongoDB is not running. Start the MongoDB service first.")
        sys.exit(1)
    complaints.drop()
    victims.drop()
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
    complaints.insert_many(docs)
    print(f"Done: {victims.count_documents({})} victims, {complaints.count_documents({})} complaints inserted.")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
