import os
import json
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, status
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pypdf import PdfReader
# Add this import at the top of main.py
from database import initialize_database, save_analysis_result
# Update your existing database import line near the top of main.py to match this:
from database import initialize_database, save_analysis_result, fetch_all_analyses, fetch_analysis_detail

# Load workspace environment variables
load_dotenv()

# Define a maximum file size constraint (e.g., 5 MB max for a resume)
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 Megabytes

app = FastAPI(
    title="Cloud-Based Resume Analyzer Engine",
    description="An AI-powered ATS tracking tool using FastAPI and Gemini 2.5 Flash.",
    version="1.0.0"
)

# Add this lifecycle trigger right below your app definition block
@app.on_event("startup")
def on_startup():
    initialize_database()

# Fetch API key safely
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY or API_KEY == "your_free_api_key_here":
    raise ValueError("Configuration Error: GEMINI_API_KEY missing or not configured in your .env file.")

# Initialize the official Google GenAI Client
client = genai.Client(api_key=API_KEY)

def extract_text_from_pdf(file) -> str:
    """Helper function to parse and extract text strings from a binary PDF file stream."""
    try:
        reader = PdfReader(file)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text.strip()
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to cleanly parse the uploaded PDF document. Error: {str(e)}"
        )

@app.get("/")
def health_check():
    return {
        "status": "Online", 
        "environment": "Local Development",
        "billing": "Free Tier Verified"
    }


@app.post("/analyze")
async def analyze_resume(
    candidate_name: str = Form(...),
    job_title: str = Form(...),
    job_description: str = Form(...),
    file: UploadFile = File(...)
):
    """
    Uploads a resume PDF, validates input criteria, and evaluates 
    the text against a job description using Gemini.
    """
    # 1. Sanitize text fields to prevent empty strings or spam spaces
    candidate_name = candidate_name.strip()
    job_title = job_title.strip()
    job_description = job_description.strip()
    
    if not candidate_name or not job_title or not job_description:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All fields (candidate_name, job_title, job_description) must contain valid characters and cannot be left blank."
        )

    # 2. Hard validate file extension type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Invalid file format. Only standard PDF documents (.pdf) are allowed."
        )
        
    # 3. Read the file into memory to check its byte size
    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"The uploaded resume exceeds the 5MB file size limit. Your file size: {len(contents) / (1024*1024):.2f}MB"
        )
        
    # 4. Verify PDF Magic Byte signature (Ensures it is actually a PDF and not a renamed file)
    # The first 4 bytes of a real PDF are always %PDF (or %PDF in hex: 25 50 44 46)
    if not contents.startswith(b'%PDF'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File validation failed. The file has a .pdf extension but is not a valid PDF document structure."
        )

    # 5. Extract textual data layer from the checked stream
    # Since we read the file to check its size, we pass a file-like memory stream to PDF reader
    import io
    try:
        pdf_stream = io.BytesIO(contents)
        resume_text = extract_text_from_pdf(pdf_stream)
    except Exception as e:
         raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to read PDF contents. The file might be corrupted or encrypted. Details: {str(e)}"
         )
         
    if not resume_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="The uploaded PDF appears empty or contains no readable text layer (e.g., it is a scanned image)."
        )

    # 6. Construct your prompt (keep your existing prompt logic here)
    prompt = f"""
    You are an advanced expert ATS (Applicant Tracking System) platform module.
    Analyze the provided Resume Text against the target Job Description context.
    
    Target Job Title: {job_title}
    Target Job Description Profile: {job_description}
    
    Candidate Resume Text:
    ---
    {resume_text}
    ---
    
    Perform a complete contextual alignment scan. You MUST return ONLY a valid, raw JSON object matching this exact key structure without any markdown backticks:
    {{
        "match_score": <An integer strictly between 0 and 100 representing skill alignment parity>,
        "matched_skills": [<List of technical or domain skills found in both datasets>],
        "missing_keywords": [<List of crucial targeted skills or key phrases missing from the resume file>],
        "actionable_feedback": [<List containing exactly 3 distinct, concise bullet points telling the candidate how to structurally fix their resume for this exact role>]
    }}
    """

    try:
        # 7. Call Gemini API
        response = client.models.generate_content(
            model='gemini-3.1-flash-lite',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3
            ),
        )
        
        analysis_data = json.loads(response.text)
        
        # 8. Save the validated analysis
        db_saved = save_analysis_result(
            candidate_name=candidate_name,
            job_title=job_title,
            job_description=job_description,
            analysis_json=analysis_data
        )
        
        return {
            "status": "Analysis Complete",
            "database_logged": db_saved,
            "candidate_name": candidate_name,
            "job_title": job_title,
            "results": analysis_data
        }
        
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, 
            detail="AI engine returned a structural formatting error. Please retry."
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=f"AI pipeline encountered an error: {str(e)}"
        )
    

@app.get("/history")
def get_analysis_history():
    """Retrieves an index view log of all processed entries stored inside the SQL ledger."""
    records = fetch_all_analyses()
    return {
        "total_records": len(records),
        "history": records
    }

@app.get("/history/{analysis_id}")
def get_detailed_report(analysis_id: int):
    """Drills deep down into a single analysis record to load full structural AI metrics."""
    detailed_report = fetch_analysis_detail(analysis_id)
    if not detailed_report:
        raise HTTPException(
            status_code=404, 
            detail=f"Analysis report record matching ID {analysis_id} could not be located."
        )
    return {
        "status": "Success",
        "report": detailed_report
    }