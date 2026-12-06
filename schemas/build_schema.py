import json

data = {
    "attendance": {
        "description": "Records daily attendance status for students enrolled in specific course offerings.",
        "questions_answered": ["What is the attendance of student X?", "Show absences for course Y"],
        "join_paths": "attendance.enrollment_id -> course_enrollments.id -> course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "enrollment_id": "Links to course_enrollments",
            "class_date": "Date of the class",
            "status": "Present, Absent, or Leave",
            "remarks": "Any notes by the instructor"
        }
    },
    "buses": {
        "description": "Details about university buses used for transportation.",
        "questions_answered": ["How many seats are in bus X?", "Who is the driver for bus Y?"],
        "join_paths": "buses.id -> transport.bus_id -> transport.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "name": "Name or identifier of the bus",
            "reg_no": "Registration number",
            "seats": "Seating capacity",
            "driver": "Name of the driver",
            "driver_phone": "Driver's contact number",
            "status": "Active or Inactive"
        }
    },
    "campus": {
        "description": "Information about different university campuses.",
        "questions_answered": ["Which city is the main campus in?", "List all campuses"],
        "join_paths": "campus.id -> faculties.campus_id -> departments.faculty_id -> programs.department_id -> student_profile.program_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "name": "Campus name",
            "city": "City where campus is located",
            "address": "Full physical address",
            "status": "Active or Inactive"
        }
    },
    "classrooms": {
        "description": "Physical rooms where classes are held.",
        "questions_answered": ["What is the capacity of room X?", "Does room Y have a projector?"],
        "join_paths": "classrooms.id -> course_offerings.classroom_id -> course_enrollments.offering_id -> course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "room_no": "Room identifier",
            "building": "Building name",
            "campus_id": "Links to campus",
            "capacity": "Max student capacity",
            "has_projector": "Boolean indicating projector presence",
            "status": "Active or Inactive"
        }
    },
    "courses": {
        "description": "Academic courses offered by departments.",
        "questions_answered": ["How many credit hours is course X?", "List all courses for department Y"],
        "join_paths": "courses.id -> faculty_course_assignment.course_id -> course_offerings.assignment_id -> course_enrollments.offering_id -> course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "course_code": "Official course code",
            "course_name": "Full name of the course",
            "credit_hours": "Number of credits",
            "department_id": "Offering department",
            "course_type": "Core, Elective, etc.",
            "semester": "Typical semester taught",
            "status": "Active or Inactive"
        }
    },
    "course_enrollments": {
        "description": "Records of students enrolling in specific course offerings.",
        "questions_answered": ["Which courses is student X taking?", "How many students enrolled in offering Y?"],
        "join_paths": "course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "student_id": "Links to student_profile",
            "offering_id": "Links to course_offerings",
            "enrollment_date": "Date enrolled",
            "grade": "Final letter grade",
            "grade_points": "Points earned for GPA calculation",
            "status": "Active, Dropped, Completed"
        }
    },
    "course_offerings": {
        "description": "Specific instances of courses taught in a session.",
        "questions_answered": ["What is the enrollment count for offering X?", "Where is class Y held?"],
        "join_paths": "course_offerings.id -> course_enrollments.offering_id -> course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "assignment_id": "Links to faculty_course_assignment",
            "classroom_id": "Links to classrooms",
            "max_students": "Maximum capacity",
            "enrolled_count": "Current number of students enrolled",
            "status": "Active or Completed"
        }
    },
    "departments": {
        "description": "Academic departments within faculties.",
        "questions_answered": ["Who is the HOD of department X?", "List departments in faculty Y"],
        "join_paths": "departments.id -> programs.department_id -> student_profile.program_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "name": "Department name",
            "faculty_id": "Links to faculties",
            "hod_name": "Head of Department name",
            "email": "Department contact email",
            "status": "Active or Inactive"
        }
    },
    "exams": {
        "description": "Scheduled examinations for course offerings.",
        "questions_answered": ["When is the exam for offering X?", "What are the passing marks for exam Y?"],
        "join_paths": "exams.id -> exam_enrollments.exam_id -> exam_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "offering_id": "Links to course_offerings",
            "exam_type": "Midterm, Final, etc.",
            "exam_date": "Date of the exam",
            "total_marks": "Maximum possible marks",
            "passing_marks": "Minimum marks to pass",
            "venue": "Location of exam",
            "status": "Scheduled, Completed, Cancelled"
        }
    },
    "exam_enrollments": {
        "description": "Students registered to take specific exams.",
        "questions_answered": ["What is student X's seat number for exam Y?"],
        "join_paths": "exam_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "exam_id": "Links to exams",
            "student_id": "Links to student_profile",
            "seat_no": "Assigned seat number"
        }
    },
    "exam_results": {
        "description": "Scores and results for student exams.",
        "questions_answered": ["Did student X pass exam Y?", "What marks did student X get?"],
        "join_paths": "exam_results.exam_enrollment_id -> exam_enrollments.id -> exam_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "exam_enrollment_id": "Links to exam_enrollments",
            "obtained_marks": "Marks scored by the student",
            "is_pass": "Boolean pass/fail status",
            "remarks": "Instructor comments",
            "checked_by": "Name of grader"
        }
    },
    "faculties": {
        "description": "Broad academic divisions consisting of multiple departments.",
        "questions_answered": ["Which campus is faculty X in?", "List all faculties"],
        "join_paths": "faculties.id -> departments.faculty_id -> programs.department_id -> student_profile.program_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "name": "Faculty name",
            "campus_id": "Links to campus",
            "status": "Active or Inactive"
        }
    },
    "faculty_course_assignment": {
        "description": "Assignments of teachers to specific courses for a session.",
        "questions_answered": ["Which professor teaches course X?", "What courses does faculty Y teach?"],
        "join_paths": "faculty_course_assignment.id -> course_offerings.assignment_id -> course_enrollments.offering_id -> course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "faculty_id": "Links to faculty_profile",
            "course_id": "Links to courses",
            "session_id": "Links to sessions",
            "section": "Section identifier (A, B, etc.)"
        }
    },
    "faculty_profile": {
        "description": "Personal and professional details of university faculty members.",
        "questions_answered": ["List all faculty in department X", "When did professor Y join?"],
        "join_paths": "faculty_profile.id -> faculty_course_assignment.faculty_id -> course_offerings.assignment_id -> course_enrollments.offering_id -> course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": ["salary", "cnic", "dob", "phone", "address"],
        "columns": {
            "id": "Internal unique identifier",
            "employee_id": "Unique employee ID",
            "first_name": "First name",
            "last_name": "Last name",
            "email": "Official email address",
            "phone": "Contact number (SENSITIVE)",
            "cnic": "National ID card number (SENSITIVE)",
            "gender": "Gender of faculty",
            "dob": "Date of birth (SENSITIVE)",
            "qualification": "Highest degree earned",
            "designation": "Job title",
            "department_id": "Links to departments",
            "joining_date": "Date hired",
            "salary": "Monthly salary amount (SENSITIVE)",
            "address": "Residential address (SENSITIVE)",
            "status": "Active or Inactive"
        }
    },
    "fee_payments": {
        "description": "Records of tuition and fee transactions by students.",
        "questions_answered": ["How much did student X pay?", "When was fee payment Y made?"],
        "join_paths": "fee_payments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "student_id": "Links to student_profile",
            "fee_structure_id": "Links to fee_structures",
            "session_id": "Links to sessions",
            "amount_paid": "Amount deposited",
            "payment_date": "Date of transaction",
            "payment_method": "Cash, Bank Transfer, etc.",
            "transaction_id": "Bank transaction reference",
            "late_fine": "Any late penalties applied",
            "status": "Paid, Pending, Failed"
        }
    },
    "fee_structures": {
        "description": "Defined fee amounts for programs per session.",
        "questions_answered": ["What is the total fee for program X?", "How much is the tuition fee?"],
        "join_paths": "fee_structures.program_id -> student_profile.program_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "program_id": "Links to programs",
            "session_id": "Links to sessions",
            "semester": "Semester number",
            "tuition_fee": "Base tuition cost",
            "admission_fee": "One-time admission charge",
            "exam_fee": "Examination charges",
            "library_fee": "Library usage fee",
            "sports_fee": "Sports facilities fee",
            "total_fee": "Sum of all fees",
            "status": "Active or Inactive"
        }
    },
    "programs": {
        "description": "Degree programs offered by departments (e.g., BS CS).",
        "questions_answered": ["How long is program X?", "What is the total credit hours for BS SE?"],
        "join_paths": "programs.id -> student_profile.program_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "name": "Full program name",
            "short_code": "Abbreviation (e.g., BSCS)",
            "department_id": "Links to departments",
            "degree_level": "Undergraduate, Masters, etc.",
            "duration_years": "Expected length in years",
            "total_credit_hours": "Credits needed to graduate",
            "status": "Active or Inactive"
        }
    },
    "routes": {
        "description": "Bus routes for university transportation.",
        "questions_answered": ["What stops are on route X?", "When does the bus depart?"],
        "join_paths": "routes.id -> transport.route_id -> transport.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "route_name": "Name of the route",
            "bus_id": "Links to buses",
            "session_id": "Links to sessions",
            "start_point": "Origin location",
            "end_point": "Destination location",
            "distance_km": "Length of route",
            "stops": "Comma-separated list of stops",
            "departure_time": "Time bus leaves start_point",
            "return_time": "Time bus leaves end_point",
            "status": "Active or Inactive"
        }
    },
    "scholarships": {
        "description": "Financial aid awarded to students.",
        "questions_answered": ["Who received the Merit scholarship?", "How much scholarship did student X get?"],
        "join_paths": "scholarships.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "student_id": "Links to student_profile",
            "scholarship_name": "Name of the award",
            "session_id": "Links to sessions",
            "amount": "Financial value awarded",
            "awarded_date": "Date approved",
            "criteria": "Reason for award (e.g., Needs-based, Merit)",
            "status": "Active, Revoked, Expired"
        }
    },
    "sessions": {
        "description": "Academic sessions or semesters (e.g., Fall 2023).",
        "questions_answered": ["Is session X currently active?", "When does session Y end?"],
        "join_paths": "sessions.id -> student_profile.session_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "name": "Session name",
            "start_date": "Beginning of term",
            "end_date": "End of term",
            "is_current": "Boolean indicating if currently active",
            "status": "Active or Past"
        }
    },
    "student_account": {
        "description": "Authentication and login credentials for students.",
        "questions_answered": ["When did student X last login?", "What is the email of roll number Y?"],
        "join_paths": "student_account.roll_no -> student_profile.roll_no",
        "is_preferred_view": False,
        "sensitive_columns": ["password", "cnic"],
        "columns": {
            "id": "Primary key",
            "roll_no": "Student's unique roll number",
            "cnic": "National ID (SENSITIVE)",
            "email": "Login email",
            "password": "Hashed password (SENSITIVE)",
            "last_login": "Timestamp of last system access",
            "status": "Active, Locked, Suspended"
        }
    },
    "student_profile": {
        "description": "Main demographic and academic record for a student.",
        "questions_answered": ["Who is student X?", "List all male students in program Y"],
        "join_paths": "student_profile.student_id (already the base table)",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "student_id": "Unique student identifier",
            "first_name": "Student's given name",
            "last_name": "Student's family name",
            "roll_no": "Assigned university roll number",
            "registration_no": "Official registration ID",
            "email": "University assigned email",
            "gender": "Student gender",
            "date_of_birth": "Student date of birth",
            "cnic": "Publicly visible ID/Passport string (non-sensitive version)",
            "permanent_address": "Home address",
            "temp_address": "Current residence",
            "guardian_name": "Name of parent/guardian",
            "cellphone": "Student contact number",
            "father_cellphone": "Emergency contact",
            "picture": "URL to photo",
            "program_id": "Links to programs",
            "session_id": "Links to sessions",
            "status": "Enrolled, Graduated, Expelled"
        }
    },
    "timetable": {
        "description": "Weekly schedule for course offerings.",
        "questions_answered": ["What time is course offering X?", "List classes on Monday"],
        "join_paths": "timetable.offering_id -> course_offerings.id -> course_enrollments.offering_id -> course_enrollments.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "offering_id": "Links to course_offerings",
            "day_of_week": "Monday, Tuesday, etc.",
            "start_time": "Class start time",
            "end_time": "Class end time"
        }
    },
    "transport": {
        "description": "Student transport service allocations.",
        "questions_answered": ["Which bus does student X take?", "How many students use route Y?"],
        "join_paths": "transport.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "session_id": "Links to sessions",
            "student_id": "Links to student_profile",
            "bus_id": "Links to buses",
            "route_id": "Links to routes",
            "station": "Specific pickup point",
            "issue_date": "Date pass was issued",
            "status": "Active or Cancelled"
        }
    },
    "transport_fee": {
        "description": "Payment records specifically for bus/transportation services.",
        "questions_answered": ["Has student X paid their transport fee?", "What is the transport fee for route Y?"],
        "join_paths": "transport_fee.student_id -> student_profile.student_id",
        "is_preferred_view": False,
        "sensitive_columns": [],
        "columns": {
            "id": "Primary key",
            "student_id": "Links to student_profile",
            "session_id": "Links to sessions",
            "route_id": "Links to routes",
            "amount": "Fee charged",
            "due_date": "Deadline for payment",
            "paid_date": "Date actually paid",
            "payment_method": "Cash, Bank, etc.",
            "transaction_id": "Bank reference",
            "fee_status": "Paid, Unpaid, Overdue",
            "status": "Active"
        }
    },
    "v_student_full": {
        "description": "Comprehensive view of a student's basic information joined with program and session. Use this for general student listing and contact info.",
        "questions_answered": [
            "List all students with their programs and sessions",
            "What is the contact number and email for student X?",
            "Show all male students enrolled in the BSCS program",
            "Give me the full details of roll number Y"
        ],
        "join_paths": "v_student_full.roll_no -> student_profile.roll_no",
        "is_preferred_view": True,
        "use_instead_of": ["student_profile", "programs", "sessions"],
        "sensitive_columns": [],
        "columns": {
            "roll_no": "Student's unique roll number",
            "student_name": "Combined first and last name",
            "email": "Student email address",
            "program": "Name of the enrolled program",
            "session": "Current academic session",
            "gender": "Gender",
            "cellphone": "Contact number"
        }
    },
    "v_student_gpa": {
        "description": "Pre-calculated view showing student GPA and total courses taken. Use this instead of manually calculating GPA from course_enrollments.",
        "questions_answered": [
            "What is the GPA of student X?",
            "Show top 10 students by GPA",
            "Who has the lowest GPA?",
            "List students in session Y sorted by performance",
            "How many courses has student Z taken?"
        ],
        "join_paths": "v_student_gpa.roll_no -> student_profile.roll_no",
        "is_preferred_view": True,
        "use_instead_of": ["course_enrollments", "student_profile"],
        "sensitive_columns": [],
        "columns": {
            "roll_no": "Student's unique roll number",
            "student_name": "Full name of the student",
            "session": "Academic session name",
            "gpa": "Calculated Grade Point Average (performance metric)",
            "courses_taken": "Total number of courses completed by the student"
        }
    },
    "v_fee_defaulters": {
        "description": "View listing students who have unpaid balances or are fee defaulters. Strongly preferred for any financial status queries.",
        "questions_answered": [
            "Which students have unpaid fees?",
            "Who are the fee defaulters?",
            "What is the outstanding balance for student X?",
            "List all students with a balance greater than 0",
            "Show the total fee and amount paid for student Y"
        ],
        "join_paths": "v_fee_defaulters.roll_no -> student_profile.roll_no",
        "is_preferred_view": True,
        "use_instead_of": ["fee_payments", "fee_structures", "student_profile"],
        "sensitive_columns": [],
        "columns": {
            "roll_no": "Student's unique roll number",
            "student_name": "Full name of the student",
            "amount_paid": "Total fees paid so far",
            "total_fee": "Total fees charged",
            "balance": "Amount still owed (defaulter balance)",
            "status": "Account financial status"
        }
    },
    "v_transport_allocation": {
        "description": "View showing which students are assigned to which buses, routes, and stations, along with their transport fee status.",
        "questions_answered": [
            "Which bus does student X take?",
            "Show all students on the City Center route",
            "Who travels from station Y?",
            "List students who haven't paid their transport fee",
            "Which bus is assigned to roll number Z?"
        ],
        "join_paths": "v_transport_allocation.roll_no -> student_profile.roll_no",
        "is_preferred_view": True,
        "use_instead_of": ["transport", "routes", "buses", "transport_fee", "student_profile"],
        "sensitive_columns": [],
        "columns": {
            "roll_no": "Student's unique roll number",
            "student_name": "Full name of the student",
            "bus": "Assigned bus name/number",
            "route_name": "Name of the transport route",
            "station": "Specific pickup/dropoff station",
            "transport_fee": "Amount charged for transport",
            "fee_status": "Status of the transport fee payment (e.g., Paid, Unpaid)"
        }
    }
}

with open("c:/Users/ZUKO/.gemini/antigravity-ide/scratch/nl_v2-main/schemas/schema_metadata.json", "w") as f:
    json.dump(data, f, indent=4)

print("schema_metadata.json successfully generated.")
