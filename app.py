import streamlit as str_web
import requests
import json

# Configure Page Layout and Styling
str_web.set_page_config(
    page_title="Cloud AI Resume Analyzer",
    page_icon="💼",
    layout="wide"
)

# App Title & Subtitle
str_web.title("💼 Cloud-Based AI Resume Analyzer")
str_web.markdown("Optimize your resume against ATS tracking algorithms using Google Gemini AI.")
str_web.write("---")

# Setup layout columns (Sidebar on the left, main analysis on the right)
sidebar_col, main_col = str_web.columns([1, 2])

# Backend API URL (We point to local FastAPI during development)
API_URL = "http://127.0.0.1:8000"

with sidebar_col:
    str_web.header("📋 Submission Portal")
    candidate_name = str_web.text_input("Candidate Name", placeholder="e.g. Tanishq Kumar")
    job_title = str_web.text_input("Target Job Title", placeholder="e.g. Machine Learning Intern")
    job_description = str_web.text_area("Job Description / Requirements", placeholder="Paste job requirements here...", height=200)
    uploaded_file = str_web.file_uploader("Upload Resume (PDF format only)", type=["pdf"])
    
    submit_btn = str_web.button("⚡ Run Intelligent Analysis", use_container_width=True)

with main_col:
    str_web.header("📊 Evaluation Dashboard")
    
    # If the user clicks the submit button
    if submit_btn:
        if not candidate_name or not job_title or not job_description or not uploaded_file:
            str_web.error("⚠️ All input fields must be filled and a resume PDF must be uploaded.")
        else:
            with str_web.spinner("Processing PDF and requesting Gemini AI Analysis... Please wait."):
                try:
                    # Package form data and files to dispatch to FastAPI
                    form_data = {
                        "candidate_name": candidate_name,
                        "job_title": job_title,
                        "job_description": job_description
                    }
                    files = {
                        "file": (uploaded_file.name, uploaded_file.getvalue(), "application/pdf")
                    }
                    
                    # Dispatch POST request to local FastAPI backend
                    response = requests.post(f"{API_URL}/analyze", data=form_data, files=files)
                    
                    if response.status_code == 200:
                        response_data = response.json()
                        results = response_data.get("results", {})
                        match_score = results.get("match_score", 0)
                        
                        # 1. Display Metrics Summary (Radial Score Display approximation)
                        str_web.success("🎉 Analysis successfully generated!")
                        
                        score_col, status_col = str_web.columns(2)
                        with score_col:
                            # Visual representation using color bands
                            if match_score >= 80:
                                str_web.metric(label="ATS Match Score", value=f"{match_score}%", delta="Excellent Fit")
                            elif match_score >= 50:
                                str_web.metric(label="ATS Match Score", value=f"{match_score}%", delta="Moderate Alignment", delta_color="off")
                            else:
                                str_web.metric(label="ATS Match Score", value=f"{match_score}%", delta="Major Gaps Found", delta_color="inverse")
                        
                        with status_col:
                            str_web.info(f"**Target Role:** {job_title}\n\n**Candidate:** {candidate_name}")
                        
                        str_web.write("---")
                        
                        # 2. Display Matched Skills vs Missing Skills side by side
                        skills_col, missing_col = str_web.columns(2)
                        with skills_col:
                            str_web.subheader("✅ Identified Skills")
                            matched_skills = results.get("matched_skills", [])
                            if matched_skills:
                                for skill in matched_skills:
                                    str_web.markdown(f"- **{skill}**")
                            else:
                                str_web.write("No matching target skills found.")
                                
                        with missing_col:
                            str_web.subheader("🚨 Missing Keywords")
                            missing_keywords = results.get("missing_keywords", [])
                            if missing_keywords:
                                for keyword in missing_keywords:
                                    str_web.markdown(f"- <span style='color:#ff4b4b'>{keyword}</span>", unsafe_allow_html=True)
                            else:
                                str_web.write("Outstanding keyword coverage!")
                                
                        str_web.write("---")
                        
                        # 3. Actionable Feedback
                        str_web.subheader("💡 Tailored Recommendation Roadmap")
                        feedback_list = results.get("actionable_feedback", [])
                        for index, tip in enumerate(feedback_list, 1):
                            str_web.markdown(f"**{index}.** {tip}")
                            
                    else:
                        error_detail = response.json().get("detail", "Unknown server error.")
                        str_web.error(f"Execution Error ({response.status_code}): {error_detail}")
                        
                except Exception as e:
                    str_web.error(f"Failed to communicate with the Backend Service. Ensure FastAPI server is running. Details: {str(e)}")
    else:
        # Default view before submitting
        str_web.info("Enter candidate details, paste a target job description on the left, and click 'Run Intelligent Analysis' to generate report.")