import sqlite3
import json

DB_FILE = "resume_analyzer.db"

def get_db_connection():
    """Establishes a connection to the local SQLite database file."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # Enables accessing columns by name like a dictionary
    return conn

def initialize_database():
    """Creates the relational schema tables if they do not exist yet."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Create the Job Descriptions Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS job_descriptions (
        jd_id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        requirements TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 2. Create the Resume Analyses Table (with Foreign Key linking to the JD)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS resume_analyses (
        analysis_id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_name TEXT NOT NULL,
        jd_id INTEGER,
        match_score INTEGER NOT NULL,
        matched_skills TEXT,       -- Will store JSON data as a text string
        missing_keywords TEXT,     -- Will store JSON data as a text string
        actionable_feedback TEXT,  -- Will store JSON data as a text string
        analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (jd_id) REFERENCES job_descriptions(jd_id) ON DELETE CASCADE
    );
    """)
    
    conn.commit()
    conn.close()
    print("Database initialization complete: resume_analyzer.db is ready.")

def save_analysis_result(candidate_name, job_title, job_description, analysis_json):
    """Inserts records into both tables inside a single transaction wrapper."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 1. Insert the target Job Description record
        cursor.execute(
            "INSERT INTO job_descriptions (title, requirements) VALUES (?, ?);",
            (job_title, job_description)
        )
        jd_id = cursor.lastrowid  # Grab the generated foreign key ID
        
        # 2. Convert python lists/dictionaries from Gemini response into JSON strings for text storage
        matched_skills_str = json.dumps(analysis_json.get("matched_skills", []))
        missing_keywords_str = json.dumps(analysis_json.get("missing_keywords", []))
        feedback_str = json.dumps(analysis_json.get("actionable_feedback", []))
        
        # 3. Insert the main Resume Evaluation metrics row
        cursor.execute(
            """
            INSERT INTO resume_analyses 
            (candidate_name, jd_id, match_score, matched_skills, missing_keywords, actionable_feedback) 
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                candidate_name,
                jd_id,
                int(analysis_json.get("match_score", 0)),
                matched_skills_str,
                missing_keywords_str,
                feedback_str
            )
        )
        
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f"Database insertion failed: {str(e)}")
        return False
    finally:
        conn.close()



def fetch_all_analyses():
    """Queries the database to pull a summary list of all candidate scans performed."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # We join both tables to display the target job title along with the candidate metrics
    cursor.execute("""
        SELECT 
            ra.analysis_id, 
            ra.candidate_name, 
            jd.title AS job_title, 
            ra.match_score, 
            ra.analyzed_at 
        FROM resume_analyses ra
        JOIN job_descriptions jd ON ra.jd_id = jd.jd_id
        ORDER BY ra.analyzed_at DESC;
    """)
    
    rows = cursor.fetchall()
    conn.close()
    
    # Convert SQLite Row objects into a clean, readable list of Python dictionaries
    return [dict(row) for row in rows]

def fetch_analysis_detail(analysis_id: int):
    """Retrieves the comprehensive granular AI feedback text for a specific run ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT 
            ra.analysis_id, 
            ra.candidate_name, 
            jd.title AS job_title, 
            jd.requirements AS job_description,
            ra.match_score, 
            ra.matched_skills, 
            ra.missing_keywords, 
            ra.actionable_feedback, 
            ra.analyzed_at 
        FROM resume_analyses ra
        JOIN job_descriptions jd ON ra.jd_id = jd.jd_id
        WHERE ra.analysis_id = ?;
    """, (analysis_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
        
    data = dict(row)
    
    # Decode the JSON text strings back into standard native lists before serving
    data["matched_skills"] = json.loads(data["matched_skills"])
    data["missing_keywords"] = json.loads(data["missing_keywords"])
    data["actionable_feedback"] = json.loads(data["actionable_feedback"])
    
    return data