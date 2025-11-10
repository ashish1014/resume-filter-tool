import os
import shutil
import re
import pandas as pd
from typing import List
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
import fitz  # PyMuPDF
from docx import Document
from tabulate import tabulate  # for pretty table output

# ---------- CONFIG ----------
DEFAULT_MIN_EXPERIENCE = "5 years"
DEFAULT_PRIMARY_TECH = "Java"
RESUME_FOLDER = 'resumes'
# ----------------------------


# ---------- TEXT EXTRACTION ----------
def extract_text_from_pdf(file_path: str) -> str:
    """Extracts all text from a PDF file, handling encoding and layout issues gracefully."""
    text = ""
    try:
        with fitz.open(file_path) as pdf:
            for page in pdf:
                try:
                    page_text = page.get_text("text")
                    if not isinstance(page_text, str):  # Convert bytes or None safely
                        page_text = str(page_text or "")
                    text += page_text
                except Exception:
                    # Fallback: extract text by blocks if direct text fails
                    try:
                        blocks = page.get_text("blocks")
                        text += " ".join(str(b) for b in blocks)
                    except Exception:
                        pass
        if not text.strip():
            raise ValueError(f"No readable text found in PDF: {file_path}")
    except Exception as e:
        raise ValueError(f"Error reading PDF {file_path}: {e}")
    return text


def extract_text_from_docx(file_path: str) -> str:
    """Extracts all text from a DOCX file."""
    text = ""
    try:
        doc = Document(file_path)
        text = "\n".join([para.text for para in doc.paragraphs])
        if not text.strip():
            raise ValueError(f"No readable text found in DOCX: {file_path}")
    except Exception as e:
        raise ValueError(f"Error reading DOCX {file_path}: {str(e)}")
    return text


def extract_text(file_path: Path) -> str:
    """Detects file type and extracts text."""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext == ".docx":
        return extract_text_from_docx(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

# ---------- EXPERIENCE & TECH ----------
def parse_experience_from_text(text: str) -> float:
    """Extracts the largest number of years of experience mentioned in text."""
    matches = re.findall(r'(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)', text.lower())
    return max((float(m) for m in matches), default=0.0)


def find_technologies(text: str, tech_list: List[str]) -> List[str]:
    """Finds which of the required technologies are mentioned in text."""
    found = []
    for tech in tech_list:
        if re.search(rf'\b{re.escape(tech)}\b', text, re.IGNORECASE):
            found.append(tech)
    return found

# ---------- RESUME EVALUATION ----------
def evaluate_resume(file_path: Path, min_experience: float, primary_tech: str, selected_criteria: List[str]):
    """Evaluates a single resume and returns dict with result."""
    try:
        text = extract_text(file_path)
        exp = parse_experience_from_text(text)
        matched_techs = find_technologies(text, [primary_tech]) if primary_tech else []

        eligible = True
        result = {"Candidate": file_path.stem}

        # Check Experience
        if "Experience" in selected_criteria:
            result["Experience (yrs)"] = exp
            if min_experience is not None:
                eligible = eligible and exp >= min_experience

        # Check Technology
        if "Technology" in selected_criteria:
            result["Matched_Techs"] = ", ".join(matched_techs)
            if primary_tech:
                eligible = eligible and primary_tech.lower() in [tech.lower() for tech in matched_techs]

        result["Status"] = "✅ Eligible" if eligible else "❌ Not Eligible"
        return result

    except Exception as e:
        return {
            "Candidate": file_path.stem,
            "Experience (yrs)": "Error",
            "Matched_Techs": str(e),
            "Status": "⚠️ Error",
        }

# ---------- FILE HANDLING ----------
def select_resumes_from_local():
    """Allows the user to select multiple resume files from their local system."""
    print("\n📂 Please select the resume files to upload (PDF or DOCX).")
    root = tk.Tk()
    root.withdraw()
    file_paths = filedialog.askopenfilenames(
        title="Select Resume Files",
        filetypes=[("PDF files", "*.pdf"), ("Word files", "*.docx")]
    )
    if not file_paths:
        print("No files selected. Exiting.\n")
        return []

    Path(RESUME_FOLDER).mkdir(parents=True, exist_ok=True)

    uploaded_paths = []
    for file in file_paths:
        filename = os.path.basename(file)
        dest = Path(RESUME_FOLDER) / filename
        shutil.copy(file, dest)
        uploaded_paths.append(dest)
        print(f"✅ Uploaded: {filename}")

    return uploaded_paths


def delete_processed_resumes(resumes: List[Path]):
    """Deletes the processed resume files from the tool's folder."""
    for resume in resumes:
        try:
            os.remove(resume)
        except Exception:
            pass

# ---------- USER INPUT ----------
def get_user_input():
    """Interactive function to get input from the user for multiple filter criteria."""
    print("👋 Welcome to the Resume Filter Tool!\n")

    resumes = select_resumes_from_local()
    if not resumes:
        return None, None, None, []

    print("\n🎯 What would you like to filter the resumes by?")
    print("1. Experience")
    print("2. Technology")
    criteria_choice = input("Select one or more options separated by commas (1,2): ").strip()

    if not any(c in ['1', '2'] for c in criteria_choice):
        print("⚠️ Invalid choice. Please select 1, 2, or both.")
        return None, None, None, []

    min_experience = None
    primary_tech = None
    selected_criteria = []

    if '1' in criteria_choice:
        selected_criteria.append("Experience")
        min_experience = input("Enter minimum years of experience (e.g., '5 years', '3+ years'): ").strip()
        if min_experience:
            try:
                min_experience = float(re.findall(r'\d+(?:\.\d+)?', min_experience)[0])
            except (IndexError, ValueError):
                min_experience = 0.0

    if '2' in criteria_choice:
        selected_criteria.append("Technology")
        primary_tech = input("Enter the primary technology required (e.g., 'Java', 'Python'): ").strip()

    return resumes, min_experience, primary_tech, selected_criteria

# ---------- MAIN ----------
def main():
    resumes, min_experience, primary_tech, selected_criteria = get_user_input()
    if resumes is None:
        return

    results = []
    for resume in resumes:
        print(f"\n🔍 Evaluating {resume.stem}...")
        result = evaluate_resume(resume, min_experience, primary_tech, selected_criteria)
        results.append(result)

    df = pd.DataFrame(results)
    df.to_csv('eligibility_results.csv', index=False)

    print(f"\n📄 Results saved to 'eligibility_results.csv'.\n")
    print(tabulate(df, headers='keys', tablefmt='fancy_grid', showindex=False))

    delete_processed_resumes(resumes)
    print("\n✅ All resumes processed successfully!")


if __name__ == "__main__":
    main()
