import os
import json
import base64
from io import BytesIO
from datetime import datetime
from PIL import Image
import pandas as pd
import ollama

LOCAL_MODEL = "llama3.2-vision:11b"  # or "llama3.2-vision"

# Firm system instructions telling the offline model exactly how to map values
PROMPT_INSTRUCTIONS = """
Analyze the provided image of a financial document's cover sheet/first page. 
Extract the following metadata points and structure them strictly into raw JSON format.

Required Fields to Extract:
1. "company_name": Official corporate name listed (e.g. 'Raymond Limited').
2. "publication_date": The date the document was approved, published, or signed by directors/auditors. Look at top headers or signature blocks at the bottom.
3. "quarter": Mention the quarter and financial year(e.g., Q3 FY25).
4. "quarter_ending_date": The specific calendar final date of that period (e.g., 'June 30, 2014', 'March 31, 2012').

Rules:
- If a field is missing, leave it as an empty string "".
- Return ONLY the raw JSON string matching this structure. Do not append any conversation or note logs.
"""

def encode_image_to_base64(image_path):
    """Opens a local photo file and encodes it to a base64 string for Ollama."""
    with Image.open(image_path) as img:
        # Convert to RGB if it's saved in a palette mode to avoid processing issues
        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGB')
            
        buffered = BytesIO()
        img.save(buffered, format="JPEG")
        return base64.b64encode(buffered.getvalue()).decode('utf-8')

def calculate_reporting_quarters(date_str: str) -> dict:
    """
    Takes the parsed date string from the VLM, standardizes it,
    and dynamically builds the TARGET_DATES format with integer values.
    """
    # Default fallback nested structure if date is unparseable
    #print("\n")
    #print(date_str)
    #print("\n")
    
    
    default_dates = {
        "this_quarter": (0, 0, 0),
        "previous_quarter": (0, 0, 0),
        "same_q_last_year": (0, 0, 0)
    }
    
    if not date_str or not date_str.strip():
        return default_dates
        
    # Standardize string variants by stripping out alphanumeric day ordinal suffixes
    cleaned_date = date_str.replace("st,", ",").replace("nd,", ",").replace("rd,", ",").replace("th,", ",")
    cleaned_date = cleaned_date.replace("st ", " ").replace("nd ", " ").replace("rd ", " ").replace("th ", " ")
    cleaned_date = cleaned_date.strip()
    
    parse_formats = [
        "%B %d, %Y",  # December 31, 2024
        "%d %B, %Y",  # 30 June, 2025 
        "%d %B %Y",   # 31 December 2024
        "%B %d %Y",   # December 31 2024
        "%Y-%m-%d",   # 2024-12-31
        "%d-%b-%Y",   # 31-Dec-2024
        "%d.%m.%Y"    # 31.12.2024
    ]
    
    parsed_datetime = None
    for fmt in parse_formats:
        try:
            parsed_datetime = datetime.strptime(cleaned_date, fmt)
            break
        except ValueError:
            continue
            
    if not parsed_datetime:
        print(f"Warning: Could not format extracted date string structure: '{date_str}'")
        return default_dates

    day = int(parsed_datetime.day)
    month = int(parsed_datetime.month)
    year = int(parsed_datetime.year)
    
    # Base extracted quarter tuple
    this_q = (day, month, year)
    
    # Financial Calendar Shift Rule Logic (March, June, Sept, Dec boundary mappings)
    if month == 3:
        prev_q = (31, 12, int(year - 1))
    elif month == 6:
        prev_q = (31, 3, year)
    elif month == 9:
        prev_q = (30, 6, year)
    elif month == 12:
        prev_q = (30, 9, year)
    else:
        # Safety fallback subtraction if structural alignments drift mid-quarter
        prev_q = (day, int(month - 3) if month > 3 else 12, year if month > 3 else int(year - 1))

    same_q_last_year = (day, month, int(year - 1))
#    print("\n")
#    print(f'this_quarter: {this_q}, previous_quarter: {prev_q},same_q_last_year: {same_q_last_year}')
#    print("\n")
#    print(type(this_q[0]))
#    print(type(prev_q[0]))
#    print(type(same_q_last_year[0]))
#    print("\n")

    return {
        "this_quarter": this_q,
        "previous_quarter": prev_q,
        "same_q_last_year": same_q_last_year
    }

def extract_metadata_offline(folder, filename):
    image_path = os.path.join(folder, filename)
    print(f"Loading local canvas file: {image_path}")
    
    if not os.path.exists(image_path):
        print(f"Error: Could not locate '{image_path}' in your workspace.")
        return None

    try:
        # Step 1: Base64 encode the image matrix for pipeline safety
        base64_image = encode_image_to_base64(image_path)
        
        # Step 2: Query the local Ollama daemon
        response = ollama.generate(
            model=LOCAL_MODEL,
            prompt=PROMPT_INSTRUCTIONS,
            images=[base64_image],
            format='json', 
            options={
                'temperature': 0.1  # Low temperature makes the extraction stable and factual
            }
        )
        
        # Step 3: Parse the strict JSON payload received from Ollama
        clean_json_str = response['response'].strip()
        extracted_data = json.loads(clean_json_str)
        
        # Step 4: Dynamically derive custom reporting target tuples
        ending_date_str = extracted_data.get("quarter_ending_date", "")
        
        # Construct and clean nested payload according to requirements
        final_output = {
            "file_name": filename,
            "company_name": extracted_data.get("company_name", ""),
            "publication_date": extracted_data.get("publication_date", ""),
            "quarter": extracted_data.get("quarter", ""),
            "quarter_ending_date": ending_date_str,
            "TARGET_DATES": calculate_reporting_quarters(ending_date_str)
        }
        
        return final_output
        
    except json.JSONDecodeError as je:
        print(f"Parsing Error: The local LLM output couldn't be parsed into valid JSON.")
        return create_blank_record(filename)
    except Exception as e:
        print(f"Processing Failure on {filename}: {e}")
        return create_blank_record(filename)

def create_blank_record(filename):
    return {
        "file_name": filename,
        "company_name": "",
        "publication_date": "",
        "quarter": "",
        "quarter_ending_date": "",
        "TARGET_DATES": {
            "this_quarter": (0, 0, 0),
            "previous_quarter": (0, 0, 0),
            "same_q_last_year": (0, 0, 0)
        }
    }

def ask_llm_for_metadata(folder_path: str = "./pdf_page_photos"):
    TARGET_IMAGE_NAME = "page_1.jpg"

    if not os.path.exists(folder_path):
        print(f"Directory Path Error: '{folder_path}' does not exist on this machine.")
        return None

    record_row = extract_metadata_offline(folder_path, TARGET_IMAGE_NAME)
    return record_row
