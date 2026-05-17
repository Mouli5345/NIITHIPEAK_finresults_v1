
---

### **Step 2: Replace your `table_extractor.py`** with this updated version:

```python
import markdown
import pandas as pd
import io
import numpy as np
import re

from llm_detector import detect_with_gemma
from column_indices import get_column_index
from row_indices import get_row_index


def sanitize_index(val):
    if isinstance(val, int) and not isinstance(val, bool):
        return val
    return -1


def clean_financial_string(df, row, column):
    if row == -1 or column == -1:
        return np.nan

    try:
        val = df.iat[row, column]
        if not isinstance(val, str):
            return float(val) if pd.notna(val) else np.nan

        temp_val = str(val).strip().replace("*", "")
        is_negative = temp_val.startswith('(') and temp_val.endswith(')')

        clean_val = re.sub(r'[^\d.-]', '', str(val))
        num = float(clean_val)
        return -abs(num) if is_negative else num
    except:
        return -2


def get_values(markdown_file_path: str, pdf_file_name: str, target_dates=None):
    
    data_json = {
        "pdf_file_name": pdf_file_name,
        "this_quarter_total_income": -3,
        "previous_quarter_total_income": -3,
        "same_quarter_last_year_total_income": -3,
        "this_quarter_other_income": -3,
        "previous_quarter_other_income": -3,
        "same_quarter_last_year_other_income": -3,
        "this_quarter_expenses": -3,
        "previous_quarter_expenses": -3,
        "same_quarter_last_year_expenses": -3,
        "this_quarter_comprehensive_income": -3,
        "previous_quarter_comprehensive_income": -3,
        "same_quarter_last_year_comprehensive_income": -3,
    }

    try:
        with open(markdown_file_path, 'r', encoding="utf-8") as f:
            text = f.read()

        html = markdown.markdown(text, extensions=['tables'])
        if "<table" not in html.lower():
            print(f"No table found in {pdf_file_name}")
            return data_json

        df = pd.read_html(io.StringIO(html))[0]

        # ====================== SMART LLM DETECTION ======================
        detection = detect_with_gemma(df, text)

        if detection:
            this_col = sanitize_index(detection.get("this_quarter_column", -1))
            prev_col = sanitize_index(detection.get("previous_quarter_column", -1))
            same_col = sanitize_index(detection.get("same_q_last_year_column", -1))

            total_inc_row = sanitize_index(detection.get("total_income_row", -1))
            other_inc_row = sanitize_index(detection.get("other_income_row", -1))
            exp_row = sanitize_index(detection.get("total_expenses_row", -1))
            comp_row = sanitize_index(detection.get("comprehensive_income_row", -1))
        else:
            # Fallback to old method
            print("Falling back to rule-based detection...")
            cols = get_column_index(df, target_dates, debug=False)
            this_col, prev_col, same_col = [sanitize_index(x) for x in cols]
            
            rows = get_row_index(df, debug=False)
            total_inc_row, other_inc_row, exp_row, _, comp_row = [sanitize_index(x) for x in rows]

        # Fill data
        data_json.update({
            "this_quarter_total_income": clean_financial_string(df, total_inc_row, this_col),
            "previous_quarter_total_income": clean_financial_string(df, total_inc_row, prev_col),
            "same_quarter_last_year_total_income": clean_financial_string(df, total_inc_row, same_col),
            "this_quarter_other_income": clean_financial_string(df, other_inc_row, this_col),
            "previous_quarter_other_income": clean_financial_string(df, other_inc_row, prev_col),
            "same_quarter_last_year_other_income": clean_financial_string(df, other_inc_row, same_col),
            "this_quarter_expenses": clean_financial_string(df, exp_row, this_col),
            "previous_quarter_expenses": clean_financial_string(df, exp_row, prev_col),
            "same_quarter_last_year_expenses": clean_financial_string(df, exp_row, same_col),
            "this_quarter_comprehensive_income": clean_financial_string(df, comp_row, this_col),
            "previous_quarter_comprehensive_income": clean_financial_string(df, comp_row, prev_col),
            "same_quarter_last_year_comprehensive_income": clean_financial_string(df, comp_row, same_col),
        })

        print(f"✅ Extracted data for {pdf_file_name}")

    except Exception as e:
        print(f"❌ Error processing {pdf_file_name}: {e}")

    return data_json