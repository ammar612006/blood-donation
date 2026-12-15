from pathlib import Path
import sqlite3
from datetime import date, datetime
import re
import streamlit as st
import pandas as pd

BASE = Path(__file__).parent
DB_PATH = BASE / "blood.db"

st.set_page_config(page_title="LifeLink | Blood Donor Network", page_icon="🩸", layout="wide")

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
STATUSES = ["Open", "Donor Found", "Fulfilled", "Cancelled"]
LEVELS = ["Critical", "High", "Normal"]
CAN_DONATE_TO = {
    "O-": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
    "O+": ["O+", "A+", "B+", "AB+"],
    "A-": ["A-", "A+", "AB-", "AB+"],
    "A+": ["A+", "AB+"],
    "B-": ["B-", "B+", "AB-", "AB+"],
    "B+": ["B+", "AB+"],
    "AB-": ["AB-", "AB+"],
    "AB+": ["AB+"],
}

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
:root{--red:#e34b5d;--dark:#10131b;--panel:#171b25;--muted:#9da5b4;}
html,body,[data-testid="stAppViewContainer"]{background:#0b0e14;color:#f4f5f8;font-family:'DM Sans',sans-serif}
[data-testid="stHeader"]{background:rgba(11,14,20,.9)}
[data-testid="stSidebar"]{background:#121620;border-right:1px solid #292f3b}
.block-container{max-width:1250px;padding-top:2rem}
h1,h2,h3{font-family:'Space Grotesk',sans-serif!important}
h1{letter-spacing:-1.5px}
.hero{padding:2.2rem;border:1px solid #34303b;border-radius:22px;background:radial-gradient(circle at 85% 20%,rgba(227,75,93,.22),transparent 34%),linear-gradient(135deg,#1a1e29,#11141c);margin-bottom:1.2rem}
.kicker{color:#ff8792;font-size:.72rem;letter-spacing:2px;font-weight:700}
.metric-card{background:#171b25;border:1px solid #2a303d;padding:1rem 1.2rem;border-radius:14px}
.metric-label{color:#aab1bf;font-size:.8rem}
.metric-value{font-family:'Space Grotesk';font-size:2rem;font-weight:700}
.pill{display:inline-block;border:1px solid #58313a;color:#ff9aa4;background:#2b1b22;padding:4px 9px;border-radius:20px;font-size:.72rem;margin-right:5px}
div.stButton>button{border-radius:9px;font-weight:600}
div.stButton>button[kind="primary"]{background:#d94155;border-color:#d94155}
[data-testid="stForm"]{background:#151923;border:1px solid #2b3240;border-radius:14px;padding:1.1rem}
hr{border-color:#2b3240}
</style>
""", unsafe_allow_html=True)

def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def q(sql, params=()):
    with conn() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]

def execute(sql, params=()):
    with conn() as c:
        cur = c.execute(sql, params)
        c.commit()
        return cur.lastrowid

def normalize_phone(v):
    s = re.sub(r"[\s\-()]", "", str(v or ""))
    if s.startswith("+"): s=s[1:]
    return s if s.isdigit() and 10 <= len(s) <= 15 else None

def eligible(last):
    if not last: return True, None
    try: days=(date.today()-datetime.strptime(last,"%Y-%m-%d").date()).days
    except ValueError: return True, None
    return days >= 90, days

def donors_matching(group, location=""):
    groups=[g for g, recipients in CAN_DONATE_TO.items() if group in recipients]
    rows=q("SELECT * FROM donors WHERE is_available=1 AND blood_group IN ("+",".join("?"*len(groups))+")",groups)
    result=[]
    for d in rows:
        ok, days=eligible(d["last_donation_date"])
        if not ok: continue
        if location and location.lower() not in d["location"].lower(): continue
        d["match_type"]="Exact match" if d["blood_group"]==group else "Compatible"
        d["days_since_donation"]=days
        result.append(d)
    return sorted(result,key=lambda d:(d["match_type"]!="Exact match",d["name"].lower()))

def section(kicker,title,subtitle=""):
    st.markdown(f'<div class="kicker">{kicker}</div>',unsafe_allow_html=True)
    st.header(title)
    if subtitle: st.caption(subtitle)

def metric(label,value,sub=""):
    st.markdown(f'<div class="metric-card"><div class="metric-label">{label}</div><div class="metric-value">{value}</div><div class="metric-label">{sub}</div></div>',unsafe_allow_html=True)

# Existing database schema/data from the supplied Flask project is reused.
with conn() as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS donors(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,contact TEXT NOT NULL UNIQUE,blood_group TEXT NOT NULL,location TEXT NOT NULL,last_donation_date TEXT,is_available INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL DEFAULT (datetime('now')));
    CREATE TABLE IF NOT EXISTS blood_requests(id INTEGER PRIMARY KEY AUTOINCREMENT,blood_group TEXT NOT NULL,units INTEGER NOT NULL,hospital TEXT NOT NULL,location TEXT NOT NULL,emergency_level TEXT NOT NULL,contact TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Open',created_at TEXT NOT NULL DEFAULT (datetime('now')));
    CREATE TABLE IF NOT EXISTS donor_responses(id INTEGER PRIMARY KEY AUTOINCREMENT,request_id INTEGER NOT NULL REFERENCES blood_requests(id) ON DELETE CASCADE,name TEXT NOT NULL,contact TEXT NOT NULL,message TEXT,created_at TEXT NOT NULL DEFAULT (datetime('now')));
    """)

with st.sidebar:
    st.markdown("## 🩸 LifeLink")
    st.caption("SMART BLOOD DONOR & EMERGENCY NETWORK")
    page=st.radio("NAVIGATION",["Home","Register as Donor","Find Donors","Request Blood","Blood Requests","Admin Dashboard","Learn"])
    st.divider()
    st.caption("Every donation can save a life.")
    st.caption("Eligibility rule: at least 90 days since last donation.")

if page=="Home":
    donors=q("SELECT COUNT(*) n FROM donors")[0]["n"]
    available=q("SELECT COUNT(*) n FROM donors WHERE is_available=1")[0]["n"]
    open_req=q("SELECT COUNT(*) n FROM blood_requests WHERE status IN ('Open','Donor Found')")[0]["n"]
    fulfilled=q("SELECT COUNT(*) n FROM blood_requests WHERE status='Fulfilled'")[0]["n"]
    st.markdown('<div class="hero"><div class="kicker">COMMUNITY-POWERED EMERGENCY RESPONSE</div><h1>Donate blood.<br><span style="color:#ff7e8a">Save a life.</span></h1><p>Connect people who need blood with available, eligible donors in their area.</p></div>',unsafe_allow_html=True)
    a,b,c,d=st.columns(4)
    for col,label,val in [(a,"Registered donors",donors),(b,"Available donors",available),(c,"Active requests",open_req),(d,"Fulfilled requests",fulfilled)]:
        with col: metric(label,val)
    st.write("")
    section("LIVE NETWORK","Urgent blood requests","Critical and high-priority requests are shown first.")
    requests=q("""SELECT * FROM blood_requests WHERE status IN ('Open','Donor Found')
    ORDER BY CASE emergency_level WHEN 'Critical' THEN 0 WHEN 'High' THEN 1 ELSE 2 END, created_at DESC LIMIT 6""")
    if requests:
        for r in requests:
            with st.container(border=True):
                x,y,z=st.columns([2,2,1])
                x.markdown(f"**{r['blood_group']}** · {r['units']} unit(s)")
                x.caption(r["hospital"])
                y.write(f"📍 {r['location']}")
                y.caption(f"{r['emergency_level']} priority · {r['status']}")
                z.write(f"Request #{r['id']}")
    else: st.success("No active blood requests right now.")
    st.info("If you can donate, register or use Find Donors to check compatible blood groups.")

elif page=="Register as Donor":
    section("JOIN THE NETWORK","Become a blood donor","Register your details so people nearby can find compatible donors.")
    with st.form("donor_form",clear_on_submit=True):
        name=st.text_input("Full name")
        contact=st.text_input("Contact number",placeholder="10–15 digits, include country code if needed")
        a,b=st.columns(2)
        group=a.selectbox("Blood group",BLOOD_GROUPS)
        location=b.text_input("City / area",placeholder="e.g. Lahore")
        last=st.date_input("Last donation date (leave blank if never donated)",value=None)
        available=st.checkbox("I am currently available to donate",True)
        submit=st.form_submit_button("Register donor",type="primary",use_container_width=True)
    if submit:
        phone=normalize_phone(contact)
        if not name.strip() or not location.strip(): st.error("Name and city/area are required.")
        elif not phone: st.error("Contact number must contain 10–15 digits.")
        elif last and last>date.today(): st.error("Last donation date cannot be in the future.")
        else:
            try:
                execute("INSERT INTO donors(name,contact,blood_group,location,last_donation_date,is_available) VALUES(?,?,?,?,?,?)",(name.strip(),phone,group,location.strip(),last.isoformat() if last else None,int(available)))
                st.success("You are registered as a donor. Thank you for helping save lives!")
            except sqlite3.IntegrityError: st.error("This contact number is already registered.")
    st.divider()
    section("MY PROFILE","Update donor availability","Verify ownership using the contact number used during registration.")
    with st.form("profile_lookup"):
        lookup=st.text_input("Registered contact number")
        find=st.form_submit_button("Find my profile")
    if find:
        phone=normalize_phone(lookup)
        rows=q("SELECT * FROM donors WHERE contact=?",(phone,)) if phone else []
        if rows: st.session_state["my_donor"]=rows[0]
        else: st.error("No donor found with that contact number.")
    if st.session_state.get("my_donor"):
        donor=st.session_state["my_donor"]
        st.write(f"**{donor['name']}** · {donor['blood_group']} · {donor['location']}")
        with st.form("availability_form"):
            avail=st.toggle("Available to donate",bool(donor["is_available"]))
            if st.form_submit_button("Update availability"):
                execute("UPDATE donors SET is_available=? WHERE id=?",(int(avail),donor["id"]))
                st.session_state.pop("my_donor",None)
                st.success("Availability updated.")
                st.rerun()

elif page=="Find Donors":
    section("DONOR MATCHING","Find compatible blood donors","Matches include available donors who meet the 90-day eligibility rule. Exact matches appear first.")
    with st.form("search_form"):
        a,b=st.columns(2)
        group=a.selectbox("Required blood group",BLOOD_GROUPS)
        location=b.text_input("City / area (optional)")
        go=st.form_submit_button("Search donors",type="primary")
    if go:
        matches=donors_matching(group,location.strip())
        st.session_state["matches"]={"group":group,"location":location,"rows":matches}
    if st.session_state.get("matches"):
        result=st.session_state["matches"]
        st.subheader(f"{len(result['rows'])} compatible donor(s) for {result['group']}")
        if result["rows"]:
            st.dataframe(pd.DataFrame([{k:d[k] for k in ["name","blood_group","location","contact","match_type","last_donation_date"]} for d in result["rows"]]),use_container_width=True,hide_index=True)
        else: st.warning("No eligible available donors matched this search.")

elif page=="Request Blood":
    section("EMERGENCY REQUEST","Request blood","Submit a request for a patient. Critical requests are prioritized in the public request list.")
    with st.form("request_form",clear_on_submit=True):
        a,b=st.columns(2)
        group=a.selectbox("Required blood group",BLOOD_GROUPS)
        units=b.number_input("Units required",min_value=1,max_value=50,value=1,step=1)
        hospital=st.text_input("Hospital name")
        location=st.text_input("City / area")
        level=st.selectbox("Emergency level",LEVELS,index=1)
        contact=st.text_input("Contact number")
        submit=st.form_submit_button("Submit blood request",type="primary",use_container_width=True)
    if submit:
        phone=normalize_phone(contact)
        if not hospital.strip() or not location.strip(): st.error("Hospital and location are required.")
        elif not phone: st.error("Contact number must contain 10–15 digits.")
        else:
            rid=execute("INSERT INTO blood_requests(blood_group,units,hospital,location,emergency_level,contact) VALUES(?,?,?,?,?,?)",(group,int(units),hospital.strip(),location.strip(),level,phone))
            st.success(f"Blood request #{rid} submitted.")
            matches=donors_matching(group,location.strip())
            st.write(f"**{len(matches)} eligible compatible donor(s)** found in the requested area.")
            if matches: st.dataframe(pd.DataFrame([{k:d[k] for k in ["name","blood_group","location","contact","match_type"]} for d in matches]),hide_index=True,use_container_width=True)

elif page=="Blood Requests":
    section("COMMUNITY NEEDS","Open blood requests","Browse requests and respond if you can donate.")
    status=st.selectbox("Filter by status",["All"]+STATUSES)
    sql="SELECT * FROM blood_requests"
    params=()
    if status!="All": sql+=" WHERE status=?"; params=(status,)
    sql+=" ORDER BY CASE emergency_level WHEN 'Critical' THEN 0 WHEN 'High' THEN 1 ELSE 2 END, created_at DESC, id DESC"
    rows=q(sql,params)
    if not rows: st.info("No requests found.")
    for r in rows:
        with st.expander(f"#{r['id']} · {r['blood_group']} · {r['hospital']} · {r['emergency_level']} · {r['status']}"):
            a,b=st.columns(2)
            a.write(f"**Units:** {r['units']}")
            a.write(f"**Location:** {r['location']}")
            b.write(f"**Hospital contact:** {r['contact']}")
            b.write(f"**Created:** {r['created_at']}")
            responses=q("SELECT * FROM donor_responses WHERE request_id=? ORDER BY id DESC",(r["id"],))
            st.caption(f"{len(responses)} donor response(s)")
            if r["status"] not in ("Fulfilled","Cancelled"):
                with st.form(f"respond_{r['id']}"):
                    nm=st.text_input("Your name",key=f"nm{r['id']}")
                    ph=st.text_input("Your contact",key=f"ph{r['id']}")
                    msg=st.text_area("Message (optional)",key=f"msg{r['id']}")
                    send=st.form_submit_button("I can donate")
                if send:
                    phone=normalize_phone(ph)
                    if not nm.strip() or not phone: st.error("Enter your name and a valid 10–15 digit contact number.")
                    else:
                        execute("INSERT INTO donor_responses(request_id,name,contact,message) VALUES(?,?,?,?)",(r["id"],nm.strip(),phone,msg.strip()))
                        if r["status"]=="Open": execute("UPDATE blood_requests SET status='Donor Found' WHERE id=?",(r["id"],))
                        st.success("Thank you! Your response was sent to the hospital.")
                        st.rerun()

elif page=="Admin Dashboard":
    section("ADMINISTRATION","Manage the donor network","Admin access to donor records, request status, and responses.")
    if not st.session_state.get("admin"):
        with st.form("admin_login"):
            username=st.text_input("Username")
            password=st.text_input("Password",type="password")
            login=st.form_submit_button("Log in",type="primary")
        if login:
            if username=="admin" and password=="admin123":
                st.session_state["admin"]=True
                st.rerun()
            else: st.error("Invalid username or password.")
        st.caption("Demo credentials are documented in the original project README.")
    else:
        if st.button("Log out"): st.session_state["admin"]=False; st.rerun()
        donors=q("SELECT * FROM donors ORDER BY id DESC")
        requests=q("SELECT * FROM blood_requests ORDER BY id DESC")
        a,b=st.columns(2)
        with a: st.metric("Registered donors",len(donors))
        with b: st.metric("Blood requests",len(requests))
        st.subheader("Donor management")
        if donors:
            st.dataframe(pd.DataFrame(donors),use_container_width=True,hide_index=True)
            donor_ids=[d["id"] for d in donors]
            selected=st.selectbox("Select donor to manage",donor_ids,format_func=lambda x: next(f"#{d['id']} · {d['name']} ({d['blood_group']})" for d in donors if d["id"]==x))
            selected_d=next(d for d in donors if d["id"]==selected)
            with st.form("edit_donor"):
                nm=st.text_input("Name",selected_d["name"])
                loc=st.text_input("Location",selected_d["location"])
                avail=st.checkbox("Available",bool(selected_d["is_available"]))
                save=st.form_submit_button("Save donor")
            if save:
                execute("UPDATE donors SET name=?,location=?,is_available=? WHERE id=?",(nm.strip(),loc.strip(),int(avail),selected))
                st.success("Donor updated."); st.rerun()
            if st.button("Delete selected donor",type="secondary"):
                execute("DELETE FROM donors WHERE id=?",(selected,))
                st.warning("Donor deleted."); st.rerun()
        st.subheader("Request management")
        if requests:
            for r in requests:
                with st.expander(f"#{r['id']} · {r['blood_group']} · {r['hospital']} · {r['status']}"):
                    new_status=st.selectbox("Status",STATUSES,index=STATUSES.index(r["status"]),key=f"status{r['id']}")
                    if st.button("Update status",key=f"update{r['id']}"):
                        execute("UPDATE blood_requests SET status=? WHERE id=?",(new_status,r["id"]))
                        st.success("Status updated."); st.rerun()
                    responses=q("SELECT * FROM donor_responses WHERE request_id=? ORDER BY id DESC",(r["id"],))
                    if responses: st.dataframe(pd.DataFrame(responses),hide_index=True,use_container_width=True)
                    if st.button("Delete request",key=f"del{r['id']}"):
                        execute("DELETE FROM blood_requests WHERE id=?",(r["id"],))
                        st.warning("Request deleted."); st.rerun()

elif page=="Learn":
    section("KNOWLEDGE","Learn about blood donation","Basic guidance for understanding the donor matching workflow.")
    st.subheader("Blood group compatibility")
    st.write("The matching table below follows the donor-to-recipient compatibility map implemented in this project.")
    st.dataframe(pd.DataFrame([{"Donor group":g,"Can donate to":", ".join(v)} for g,v in CAN_DONATE_TO.items()]),hide_index=True,use_container_width=True)
    st.subheader("Donation eligibility")
    st.write("LifeLink marks a donor eligible when no previous donation date is recorded or at least 90 days have passed since the last donation date.")
    st.info("This application is a coordination tool, not medical advice. Final donor eligibility and transfusion compatibility must be confirmed by qualified healthcare professionals.")
    st.subheader("Tutorial video")
    st.video("https://www.youtube.com/watch?v=kIyhotwy1gk")

st.divider()
st.caption("LifeLink · Smart Blood Donor & Emergency Management System · Streamlit frontend · SQLite database")
