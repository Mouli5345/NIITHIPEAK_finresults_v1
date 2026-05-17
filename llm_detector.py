# llm_detector.py
import json
import re
from typing import Dict, Any

# Try to import Ollama
try:
    from ollama import chat
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False
    print("⚠️ Ollama not installed. Install with: pip install ollama")


def call_gemma(prompt: str, model: str = "gemma3:12b") -> str:
    """Call Gemma model via Ollama"""
    if not OLLAMA_AVAILABLE:
        return ""
    
    try:
        response = chat(
            model=model,
            messages=[{'role': 'user', 'content': prompt}],
            options={'temperature': 0.0, 'num_ctx': 8192}
        )
        return response['message']['content']
    except Exception as e:
        print(f"❌ Ollama/Gemma Error: {e}")
        return ""


def create_smart_detection_prompt(table_text: str) -> str:
    prompt = f"""You are an expert financial data extractor for Indian listed companies.

Analyze the following financial results table and identify:

1. Column indices (0-based) for:
   - This Quarter / Current Quarter
   - Previous Quarter
   - Same Quarter Last Year

2. Row indices (0-based) for:
   - Total Income / Total Revenue
   - Other Income
   - Total Expenses
   - Total Comprehensive Income

Table Content:
{table_text}

Return **ONLY** valid JSON (no extra text):

```json
{{
  "this_quarter_column": <number or -1>,
  "previous_quarter_column": <number or -1>,
  "same_q_last_year_column": <number or -1>,
  "total_income_row": <number or -1>,
  "other_income_row": <number or -1>,
  "total_expenses_row": <number or -1>,
  "comprehensive_income_row": <number or -1>
}}