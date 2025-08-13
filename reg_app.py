import os
import csv
from flask import Flask, render_template, request
from werkzeug.utils import secure_filename
from supabase import create_client, Client

# Supabase setup
SUPABASE_URL = "https://kzlmvwlhycoedeyuvvmj.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imt6bG12d2xoeWNvZWRleXV2dm1qIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NDY1MzczNTgsImV4cCI6MjA2MjExMzM1OH0.-wNTGvgo_jaZeH2n62tSFHj_yG7uE1HVNW_ooJrUrEg"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'static/uploads'
BUCKET_NAME = 'attendance'  # your Supabase bucket name
CSV_FILE_PATH = 'registered_students.csv'

# Ensure upload and CSV file exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
if not os.path.isfile(CSV_FILE_PATH):
    with open(CSV_FILE_PATH, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['Name', 'Reg No', 'Courses','photo_filename'])  # Header

# Make sure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

@app.route('/', methods=['GET', 'POST'])
def register():
    message = None
    name = reg_no = courses = image_url = None

    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            reg_no = request.form.get('reg_no', '').strip()
            courses_raw = request.form.get('courses', '').strip()
            photo = request.files.get('photo')

            # Check for missing fields
            if not name or not reg_no or not courses_raw or not photo:
                message = "All fields are required."
                return render_template('register.html', message=message)

            # Convert and validate reg_no
            try:
                reg_no = int(reg_no)
            except ValueError:
                message = "Registration number must be a valid integer."
                return render_template('register.html', message=message)

            courses = [course.strip() for course in courses_raw.split(',') if course.strip()]
            if not courses:
                message = "Please provide at least one course."
                return render_template('register.html', message=message)

            # Check duplicate reg_no
            existing = supabase.table("Attendance").select("*").eq("reg_no", reg_no).execute()
            if existing.data:
                message = f"Registration failed: reg_no {reg_no} already exists."
                return render_template('register.html', message=message)

            # Save photo locally
            filename = secure_filename(f"{reg_no}.jpg")
            local_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            photo.save(local_path)

            # Upload to Supabase (remove if already exists)
            bucket = supabase.storage.from_(BUCKET_NAME)
            existing_files = bucket.list()
            if any(obj['name'] == filename for obj in existing_files):
                bucket.remove([filename])
            with open(local_path, "rb") as f:
                bucket.upload(filename, f)

            # Insert student data
            data = {
                "Name": name,
                "reg_no": reg_no,
                "courses": courses,
                "photo_filename": filename
            }
            response = supabase.table("Attendance").insert(data).execute()
            if not response.data:
                message = "Database insert failed."
                return render_template('register.html', message=message)
            # Append to CSV
            with open(CSV_FILE_PATH, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([name, reg_no, ', '.join(courses), filename])

            image_url = '/' + local_path.replace('\\', '/')
            message = "Registration successful!"

        except Exception as e:
            message = f"Unexpected error: {str(e)}"

    return render_template('register.html', message=message, name=name, reg_no=reg_no, courses=courses, image_url=image_url)


if __name__ == '__main__':
    app.run(debug=True)
