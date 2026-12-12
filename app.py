import os
import json
import PyPDF2
import pytesseract
from PIL import Image
from flask import Flask, render_template, request, redirect, session, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from werkzeug.utils import secure_filename
from google import genai
import razorpay
from datetime import datetime
import urllib.parse


RAZORPAY_KEY_ID = "rzp_test_SNpevkAepCLhBO"
RAZORPAY_KEY_SECRET = "g1Sz7zAEpPNWEG1E5Ate4Ru0"

razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

app = Flask(__name__)
app.secret_key = "healthsync_secret"

app.config["SQLALCHEMY_DATABASE_URI"] = "postgresql://postgres:aboli@localhost:5432/HealthAI"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

# GEMINI_API_KEY = "AQ.Ab8RN6LDxC40xjUyvb7jA6u9yPSV_QBr0_T1hR72td6Wq0588A"
# client = genai.Client(api_key=GEMINI_API_KEY)
from groq import Groq
import json

client = Groq(api_key="")

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ================= MODELS =================

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))
    role = db.Column(db.String(20))



class Report(db.Model):

    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)

    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"))

    file_path = db.Column(db.String(300))

    text_path = db.Column(db.String(300))

    uploaded_at = db.Column(db.DateTime)
class Doctor(db.Model):
    __tablename__ = "doctors"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    mobile = db.Column(db.String(15))
    name = db.Column(db.String(100))
    specialization = db.Column(db.String(100))
    expertise = db.Column(db.String(200))
    experience = db.Column(db.Integer)
    location = db.Column(db.String(100))
    fees = db.Column(db.Integer)
class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    name = db.Column(db.String(100))
    age = db.Column(db.Integer)   # ✅ add this
    mobile = db.Column(db.String(15))
    dob = db.Column(db.Date)
    gender = db.Column(db.String(10))
    blood_group = db.Column(db.String(5))
    address = db.Column(db.Text)    
    
class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)

    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"))
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"))
    appointment_time = db.Column(db.String(50))
    appointment_date = db.Column(db.String(50))
    payment_id = db.Column(db.String(200))
    status = db.Column(db.String(50))


class Chat(db.Model):
    __tablename__ = "chats"

    id = db.Column(db.Integer, primary_key=True)

    patient_id = db.Column(db.Integer)
    doctor_id = db.Column(db.Integer)

    sender = db.Column(db.String(20))  
    message = db.Column(db.Text)

    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

# ================= HELPERS =================

def create_user_folder(user_id):
    path = os.path.join(UPLOAD_FOLDER, f"user_{user_id}")
    os.makedirs(path, exist_ok=True)
    return path


def extract_text(file_path):
    text = ""
    try:
        if file_path.lower().endswith((".png", ".jpg", ".jpeg")):
            img = Image.open(file_path)
            text = pytesseract.image_to_string(img)

        elif file_path.lower().endswith(".pdf"):
            with open(file_path, "rb") as file:
                reader = PyPDF2.PdfReader(file)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text

    except Exception as e:
        print("Extraction Error:", e)

    return text.strip()
# def generate_ai_response(name, symptoms, report_text):

#     prompt = f"""
# You are an expert medical AI assistant.

# Patient Name: {name}
# Symptoms: {symptoms}
# Medical Report: {report_text}

# Instructions:
# 1. Carefully analyze symptoms and report text.
# 2. Provide top 3 possible diseases.
# 3. Give probability percentage.
# 4. Provide medical reasoning.
# 5. Provide SAFE home level precautions.
# 6. Provide home remedies.
# 7. Provide diet suggestions.
# 8. Mention when patient should consult a doctor.

# Return STRICT JSON ONLY.

# {{
# "patient_name": "{name}",
# "possible_diseases":[
# {{
# "disease":"",
# "probability":"",
# "reason":"",
# "precautions":[],
# "home_remedies":[],
# "diet":[],
# "when_to_consult_doctor":""
# }}
# ],
# "emergency_alert":""
# }}

# Do not return markdown.
# """

#     try:

#         response = client.models.generate_content(
#             model="models/gemini-flash-latest",
#             contents=prompt
#         )

#         text = response.text.strip()

#         # remove markdown if AI adds it
#         text = text.replace("```json", "").replace("```", "").strip()

#         data = json.loads(text)

#         # fallback fields safety
#         for d in data.get("possible_diseases", []):
#             d.setdefault("precautions", [])
#             d.setdefault("home_remeedies", [])
#             d.setdefault("diet", [])
#             d.setdefault("when_to_consult_doctor", "")

#         data.setdefault("emergency_alert", "")

#         return data

#     except Exception as e:

#         print("AI Error:", e)

#         return {
#             "patient_name": name,
#             "possible_diseases": [],
#             "emergency_alert": "AI analysis failed. Please consult a doctor."
#         }
        # ================= INIT DB =================

def generate_ai_response(name, symptoms, report_text):

    prompt = f"""
You are an expert medical AI assistant.

Patient Name: {name}
Symptoms: {symptoms}
Medical Report: {report_text}

Instructions:
1. Carefully analyze symptoms and report text.
2. Provide top 3 possible diseases.
3. Give probability percentage.
4. Provide medical reasoning.
5. Provide SAFE home level precautions.
6. Provide home remedies.
7. Provide diet suggestions.
8. Mention when patient should consult a doctor.

Return STRICT JSON ONLY.

{{
"patient_name": "{name}",
"possible_diseases":[
{{
"disease":"",
"probability":"",
"reason":"",
"precautions":[],
"home_remedies":[],
"diet":[],
"when_to_consult_doctor":""
}}
],
"emergency_alert":""
}}

Do not return markdown.
"""

    try:

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert medical AI assistant. Always return STRICT JSON only. Never use markdown."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            response_format={"type": "json_object"}
        )

        text = response.choices[0].message.content.strip()

        data = json.loads(text)

        # fallback fields safety
        for d in data.get("possible_diseases", []):
            d.setdefault("precautions", [])
            d.setdefault("home_remedies", [])
            d.setdefault("diet", [])
            d.setdefault("when_to_consult_doctor", "")

        data.setdefault("emergency_alert", "")

        return data

    except Exception as e:

        print("AI Error:", e)

        return {
            "patient_name": name,
            "possible_diseases": [],
            "emergency_alert": "AI analysis failed. Please consult a doctor."
        }
# ================= ROUTES =================

@app.route("/")
def home():
    return render_template("home.html")


# ---------- REGISTER ----------
from datetime import datetime

from datetime import datetime
@app.route("/patient_register", methods=["GET","POST"])
def patient_register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        mobile = request.form["mobile"]

        dob = datetime.strptime(request.form["dob"], "%Y-%m-%d").date()

        gender = request.form["gender"]
        blood_group = request.form["blood_group"]
        address = request.form["address"]

        age = request.form.get("age")
        age = int(age) if age else None

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            return "Email already registered"

        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        user = User(
            name=name,
            email=email,
            password=hashed_password,
            role="patient"
        )

        db.session.add(user)
        db.session.commit()

        patient = Patient(
            user_id=user.id,
            name=name,
            age=age,
            mobile=mobile,
            dob=dob,
            gender=gender,
            blood_group=blood_group,
            address=address
        )

        db.session.add(patient)
        db.session.commit()

        print("PATIENT INSERTED:", patient.id)

        return redirect("/login")

    return render_template("patient_register.html")
@app.route("/register")
def register_type():
    return render_template("register_type.html")

# ---------- LOGIN ----------
@app.route("/login", methods=["GET","POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):

            session.clear()   # important
            session["user_id"] = user.id

            if user.role == "doctor":

                doctor = Doctor.query.filter_by(user_id=user.id).first()

                if doctor:
                    session["doctor_id"] = doctor.id
                    return redirect("/doctor_dashboard")

            elif user.role == "patient":

                patient = Patient.query.filter_by(user_id=user.id).first()

                if patient:
                    session["patient_id"] = patient.id
                    return redirect("/patient_dashboard")

                else:
                    return "Patient profile not found"

        return "Invalid login"

    return render_template("login.html")
# def profile():

#     if "user_id" not in session:
#         return redirect("/login")

#     user = db.session.get(User, session["user_id"])

#     if request.method == "POST":

#         new_profile = Profile(
#             user_id=user.id,
#             age=request.form["age"],
#             gender=request.form["gender"]
#         )

#         db.session.add(new_profile)
#         db.session.commit()

#         symptoms = request.form["symptoms"]

#         user_folder = create_user_folder(user.id)
#         report_text_all = ""

#         files = request.files.getlist("reports")

#         for file in files:
#             if file and file.filename != "":
#                 filename = secure_filename(file.filename)
#                 path = os.path.join(user_folder, filename)
#                 file.save(path)

#                 text = extract_text(path)
#                 report_text_all += text

#                 text_file_path = path + ".txt"
#                 with open(text_file_path, "w", encoding="utf-8") as f:
#                     f.write(text)

#                 report = Report(
#                     profile_id=new_profile.id,
#                     file_path=path,
#                     text_path=text_file_path
#                 )
#                 db.session.add(report)

#         db.session.commit()

#         prediction = generate_ai_response(
#             user.name,
#             symptoms,
#             report_text_all
#         )

#         session["prediction"] = prediction

#         if prediction["possible_diseases"]:
#             new_profile.predicted_disease = prediction["possible_diseases"][0]["disease"]
#             db.session.commit()

#         return redirect("/prediction")

#     return render_template("profile.html")
@app.route("/patient_dashboard", methods=["GET", "POST"])
def patient_dashboard():

    if "patient_id" not in session:
        return redirect("/login")

    patient = db.session.get(Patient, session["patient_id"])

    prediction = None
    recommended_doctors = []

    # Get appointments
    appointments = db.session.query(
        Appointment, Doctor
    ).join(
        Doctor, Appointment.doctor_id == Doctor.id
    ).filter(
        Appointment.patient_id == patient.id
    ).all()

    if request.method == "POST":
        try:
            age = request.form.get("age")
            gender = request.form.get("gender")
            symptoms = request.form.get("symptoms")

            print("DEBUG Symptoms:", symptoms)

            # Save patient info
            if age:
                patient.age = age
            if gender:
                patient.gender = gender
            db.session.commit()

            # File handling
            user_folder = create_user_folder(patient.id)
            report_text_all = ""

            files = request.files.getlist("reports")

            for file in files:
                if file and file.filename != "":
                    filename = secure_filename(file.filename)
                    path = os.path.join(user_folder, filename)
                    file.save(path)

                    text = extract_text(path)
                    report_text_all += text

                    text_file = path + ".txt"
                    with open(text_file, "w", encoding="utf-8") as f:
                        f.write(text)

                    report = Report(
                        patient_id=patient.id,
                        file_path=path,
                        text_path=text_file
                    )
                    db.session.add(report)

            db.session.commit()

            # 🔥 AI Prediction
            raw_prediction = generate_ai_response(
                patient.name,
                symptoms,
                report_text_all
            )

            print("RAW AI RESPONSE:", raw_prediction)

            # ✅ Ensure proper format
            if isinstance(raw_prediction, dict) and "possible_diseases" in raw_prediction:
                prediction = raw_prediction
            else:
                # 🔥 fallback (VERY IMPORTANT)
                prediction = {
                    "possible_diseases": [
                        {"disease": "General Checkup", "confidence": 50}
                    ],
                    "advice": str(raw_prediction) if raw_prediction else "Consult doctor"
                }

            # ✅ Doctor recommendation
            if prediction.get("possible_diseases"):
                disease = prediction["possible_diseases"][0]["disease"]

                recommended_doctors = Doctor.query.filter(
                    Doctor.specialization.ilike(f"%{disease}%")
                ).all()

        except Exception as e:
            print("ERROR:", str(e))

            # 🔥 fallback UI safe
            prediction = {
                "possible_diseases": [
                    {"disease": "Error in Prediction", "confidence": 0}
                ],
                "advice": "Something went wrong. Please try again."
            }

    doctors = Doctor.query.all()

    return render_template(
        "patient_dashboard.html",
        patient=patient,
        doctors=doctors,
        prediction=prediction,
        recommended_doctors=recommended_doctors,
        appointments=appointments
    )
@app.route("/chat/<int:doctor_id>")
def chat(doctor_id):

    if "patient_id" not in session:
        return redirect("/login")

    patient = Patient.query.get(session["patient_id"])

    doctor = Doctor.query.get(doctor_id)

    messages = Chat.query.filter_by(
        patient_id=patient.id,
        doctor_id=doctor_id
    ).all()

    return render_template(
        "chat.html",
        doctor=doctor,
        doctor_id=doctor_id,
        messages=messages
    )
from urllib.parse import quote
@app.template_filter('url_encode')
def url_encode_filter(s):
    return quote(s)
@app.route("/doctor_chat/<int:patient_id>")
def doctor_chat(patient_id):

    if "doctor_id" not in session:
        return redirect("/login")

    doctor_id = session["doctor_id"]

    messages = Chat.query.filter_by(
        doctor_id=doctor_id,
        patient_id=patient_id
    ).order_by(Chat.id).all()

    return render_template(
        "doctor_chat.html",
        messages=messages,
        patient_id=patient_id
    )
#

# ---------- RECOMMEND DOCTOR ----------

@app.route("/doctor_reply", methods=["POST"])
def doctor_reply():

    doctor_id = session["doctor_id"]
    patient_id = request.form["patient_id"]
    message = request.form["message"]

    chat = Chat(
        patient_id=patient_id,
        doctor_id=doctor_id,
        sender="doctor",
        message=message
    )

    db.session.add(chat)
    db.session.commit()

    return redirect(f"/doctor_chat/{patient_id}")

# ---------- DOCTOR DASHBOARD ----------
@app.route("/doctor_dashboard")
def doctor_dashboard():

    if "doctor_id" not in session:
        return redirect("/login")

    doctor_id = session["doctor_id"]

    # doctor info
    doctor = db.session.get(Doctor, doctor_id)

    # user info
    user = db.session.get(User, doctor.user_id)

    # appointments with user + patient info
    appointments = db.session.query(Appointment, Patient)\
    .join(Patient, Appointment.patient_id == Patient.id)\
    .filter(Appointment.doctor_id == doctor_id)\
    .all()

    # new appointment count
    new_count = Appointment.query.filter_by(
        doctor_id=doctor_id,
        status="Pending"
    ).count()

    # chats
    chats = Chat.query.filter_by(doctor_id=doctor_id).all()

    # patient reports
    reports = db.session.query(Report, User)\
        .join(User, Report.patient_id == User.id)\
        .join(Appointment, Appointment.patient_id == User.id)\
        .filter(Appointment.doctor_id == doctor_id)\
        .distinct()\
        .all()

    print("REPORTS:", reports)

    return render_template(
        "doctor_dashboard.html",
        doctor=doctor,
        user=user,
        appointments=appointments,
        new_count=new_count,
        chats=chats,
        reports=reports
    )




@app.route("/approve_appointment/<int:id>")
def approve_appointment(id):

    if "doctor_id" not in session:
        return redirect("/login")

    appointment = db.session.get(Appointment, id)

    appointment.status = "Approved"
    db.session.commit()

    # get patient user
    user = db.session.get(User, appointment.patient_id)

    # get patient details
    patient = Patient.query.filter_by(user_id=user.id).first()

    mobile = patient.mobile

    # message
    message = f"Hello {user.name}, Your appointment booking is confirmed."

    # encode message for URL
    encoded_message = urllib.parse.quote(message)

    # whatsapp url
    whatsapp_url = f"https://wa.me/91{mobile}?text={encoded_message}"

    return redirect(whatsapp_url)
@app.route("/doctor_recommendation")
def doctor_recommendation():

    doctors = Doctor.query.all()

    return render_template("doctor_recommendation.html", doctors=doctors)
@app.route("/doctor_register", methods=["GET","POST"])
def doctor_register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        user = User(
            name=name,
            email=email,
            password=hashed_password,
            role="doctor"
        )

        db.session.add(user)
        db.session.commit()

        doctor = Doctor(
    user_id=user.id,
    name=name,   # ✅ add this
    specialization=request.form["specialization"],
    expertise=request.form["expertise"],
    experience=request.form["experience"],
    location=request.form["location"],
    fees=request.form["fees"]
)
        

        db.session.add(doctor)
        db.session.commit()

        return redirect("/login")

    return render_template("doctor_register.html")
@app.route("/create_order/<int:doctor_id>", methods=["GET", "POST"])
def create_order(doctor_id):

    if "patient_id" not in session:
        return redirect("/login")

    # Get doctor
    doctor = db.session.get(Doctor, doctor_id)

    # Get logged-in patient
    patient = db.session.get(Patient, session["patient_id"])

    # Razorpay amount in paise
    amount = int(doctor.fees) * 100

    # Create Razorpay Order
    order = razorpay_client.order.create({
        "amount": amount,
        "currency": "INR",
        "payment_capture": 1
    })

    return render_template(
        "create_order.html",
        doctor=doctor,
        patient=patient,
        order=order,
        razorpay_key=RAZORPAY_KEY_ID
    )
@app.route('/book_appointment/<int:doctor_id>', methods=['POST'])
def book_appointment(doctor_id):

    patient_id = session['patient_id']

    appointment = Appointment(
        patient_id = patient_id,
        doctor_id = doctor_id,
        appointment_date = request.form['date'],
        status = "Booked"
    )

    db.session.add(appointment)
    db.session.commit()

    return redirect(url_for('patient_dashboard'))
@app.route("/complete_appointment/<int:appointment_id>")
def complete_appointment(appointment_id):

    appointment = db.session.get(Appointment, appointment_id)

    if appointment:
        appointment.status = "Completed"
        db.session.commit()

    return redirect("/doctor_dashboard")

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory("uploads", filename)



@app.route("/payment_success")
def payment_success():

    if "patient_id" not in session:
        return redirect("/login")

    patient_id = session["patient_id"]

    doctor_id = request.args.get("doctor_id")
    date = request.args.get("date")
    time = request.args.get("time")

    # save appointment
    appointment = Appointment(
        patient_id=patient_id,
        doctor_id=doctor_id,
        appointment_date=date,
        appointment_time=time,
        status="Confirmed"
    )

    db.session.add(appointment)
    db.session.commit()

    # patient info
    patient = db.session.get(Patient, patient_id)

    mobile = patient.mobile

    # doctor info
    doctor = db.session.get(Doctor, doctor_id)

    message = f"Hello {patient.name}, Your appointment with Dr. {doctor.name} is confirmed on {date} at {time}."

    encoded_message = urllib.parse.quote(message)

    whatsapp_url = f"https://wa.me/91{mobile}?text={encoded_message}"

    return redirect(whatsapp_url)
@app.route("/send_message", methods=["POST"])
def send_message():

    if "patient_id" not in session:
        return redirect("/login")

    patient_id = session["patient_id"]
    doctor_id = int(request.form["doctor_id"])
    message = request.form["message"]

    chat = Chat(
        patient_id=patient_id,
        doctor_id=doctor_id,
        sender="patient",
        message=message
    )

    db.session.add(chat)
    db.session.commit()

    return redirect("/patient_dashboard")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ================= RUN =================

if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    app.run(host="0.0.0.0", port=5000, debug=True)