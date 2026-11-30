"""
ApplyPilot AI - Demonstration Data
Fictional student profile and demo internship dataset for the hackathon demonstration.

Everything here is clearly labeled as demonstration data. No real person is described.
"""

# Fictional student profile used by the demo mode.
DEMO_PROFILE = {
    "full_name": "Jordan Rivera",
    "email": "jordan.rivera@example.edu",
    "phone": "+1 (305) 555-0142",
    "location": "Miami, FL",
    "university": "University of Miami",
    "degree": "Bachelor of Science",
    "major": "Data Science",
    "gpa": "3.85",
    "graduation_date": "2027-05-15",
    "skills_technical": [
        "Python", "SQL", "Pandas", "NumPy", "scikit-learn",
        "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow",
        "Statistics", "Data Visualization", "Matplotlib", "Plotly", "Git",
    ],
    "skills_soft": [
        "Communication", "Teamwork", "Problem Solving", "Leadership", "Time Management",
    ],
    "work_experience": [
        {
            "role": "Data Analytics Intern",
            "company": "Coastal Health Systems",
            "location": "Miami, FL",
            "start_date": "2025-06",
            "end_date": "2025-09",
            "description": "Built patient-flow dashboards for a regional hospital network.",
            "bullets": [
                "Built an ETL pipeline in Python and SQL that consolidated 12,000 hourly admission records into a single reporting table.",
                "Visualized emergency department wait times with Matplotlib and Plotly, surfacing peak-load windows used by 3 department leads.",
                "Reduced the monthly reporting cycle from 9 hours of manual work to under 1 hour by automating exports.",
            ],
        },
        {
            "role": "Research Assistant",
            "company": "University of Miami - Marine Analytics Lab",
            "location": "Miami, FL",
            "start_date": "2024-09",
            "end_date": "2025-05",
            "description": "Studied sensor time-series patterns for coastal water-quality monitoring.",
            "bullets": [
                "Cleaned and analyzed 5 years of water-quality sensor data in Python, handling missing values and irregular sampling intervals.",
                "Trained a scikit-learn classifier that reached 89% accuracy on a held-out test set.",
                "Documented the analysis pipeline in a reproducible notebook shared with the lab.",
            ],
        },
    ],
    "projects": [
        {
            "name": "VisionLab: Image Classification Toolkit",
            "description": "Built a Python and PyTorch image classification pipeline with transfer learning, reaching 94% accuracy on a 10-class dataset.",
            "tech": ["Python", "PyTorch", "Transfer Learning", "Computer Vision"],
            "link": "https://github.com/example/visionlab",
        },
        {
            "name": "TransitPulse Dashboard",
            "description": "Created a real-time transit analytics dashboard using Python, SQL, and Plotly to visualise bus route demand across 40 routes.",
            "tech": ["Python", "SQL", "Plotly", "Pandas"],
            "link": "https://github.com/example/transitpulse",
        },
        {
            "name": "NLP Resume Screener",
            "description": "Implemented a scikit-learn text classifier that extracts skills and experience signals from resume text.",
            "tech": ["Python", "scikit-learn", "NLTK", "TensorFlow"],
            "link": "https://github.com/example/resume-screener",
        },
    ],
    "hackathons": [
        {
            "name": "SmartEnergy Hackathon 2025",
            "project": "Built a smart-grid load forecasting model for a regional utility.",
            "award": "1st Place Overall",
            "date": "2025-10",
        },
        {
            "name": "OceanData Challenge",
            "project": "Built a Python dashboard visualising coastal sensor data.",
            "award": "2nd Place, Data Visualization",
            "date": "2024-11",
        },
    ],
    "awards": [
        "Dean's List, 2024-2025 and 2025-2026",
        "Delta Chi Sigma Academic Excellence Award, 2025",
        "Florida Statewide CS Student Showcase - 2nd Place, 2025",
    ],
    "certifications": [
        "AWS Certified Cloud Practitioner",
        "Google Data Analytics Professional Certificate",
        "TensorFlow Developer Certificate",
    ],
    "coursework": [
        "Machine Learning", "Deep Learning", "Database Systems", "Statistical Inference",
        "Data Structures & Algorithms", "Natural Language Processing", "Big Data Systems",
        "Data Visualization",
    ],
    "github": "https://github.com/example/jordanrivera",
    "linkedin": "https://linkedin.com/in/example-jordanrivera",
    "portfolio": "https://jordanrivera.example.dev",
    "career_interests": [
        "Data Science", "Artificial Intelligence", "Machine Learning", "Data Analytics",
    ],
    "preferred_locations": ["Miami, FL", "Remote", "New York, NY"],
    "work_type_preference": "Remote",
    "preferred_industries": ["Technology", "Healthcare Technology"],
    "graduation_eligibility": "Graduating May 2027 - eligible for Summer 2027 internships",
    "internship_seasons": ["Summer 2027", "Fall 2027"],
    "confirmed": True,
}

# Demo company preferences applied when the demo profile is loaded.
DEMO_COMPANY_PREFS = {
    "dream_companies": ["Google", "OpenAI", "NVIDIA"],
    "interest_companies": ["Microsoft", "Amazon", "IBM", "Carnival Corporation"],
    "excluded_companies": [],
    "allow_recommendations": True,
}

DEMO_GOALS = {
    "daily_goal": 5,
    "weekly_goal": 25,
    "min_compatibility": 60.0,
    "discovery_frequency_min": 30,
    "agent_enabled": True,
    "notifications_enabled": True,
}
