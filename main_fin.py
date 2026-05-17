import os
import shutil
from pathlib import Path 
import time
from datetime import date



from pdf_to_image import convert_pdf_to_image
from page_finder import get_page_number
from using_unstructured import get_rmd_using_unstructures_llamaparse
#from dockling import get_rmd_using_docling
#from llm import get_response_from_llm


#from table_processor import extract_financial_data
from table_extractor import get_values
from load_to_csv import write_or_append_csv
from ask_llm import ask_llm_for_metadata


from get_pdf_from_csv import process_and_copy

import pathlib




# 1. Record the start time
start = time.perf_counter()




BASE_DIR = Path(__file__).resolve().parent
PARENT_DIR = BASE_DIR.parent






#CSV_LOCATION =  # Update with your csv name
#SOURCE_FOLDER =          # Folder where .png files are
#DEST_FOLDER =            # Folder where .pdf files go

#process_and_copy(CSV_LOCATION, SOURCE_FOLDER, DEST_FOLDER)



# Define the directory path
# Use "." for the current folder or provide a full path like "C:/Users/Documents/PDFs"
folder_path = pathlib.Path("./pdfs_to_be_processed")

# Check if the directory exists
if folder_path.exists() and folder_path.is_dir():
    # Iterate through all files ending in .pdf (case-insensitive)
    print("NitiPeak")
    for pdf_file in folder_path.glob("*.pdf"):
        # Define the directory and filename


        print(f"Processing: {pdf_file.name}")
        
        # Example: Get the absolute path if you need to open it
        #full_path = pdf_file.resolve()
        #print(f"Full Path: {full_path}")


        pdf_page_photos_path = "./pdf_page_photos"
        pdf_path = os.path.join(folder_path, pdf_file.name)
        convert_pdf_to_image(pdf_path , pdf_page_photos_path)


        metadata = ask_llm_for_metadata(pdf_page_photos_path)
        print(metadata)

        if metadata is None:
            print(f"Metadata extraction failed for {pdf_file.name}. Skipping this file.")
            shutil.copy(pdf_path, "./pdfs_not_processed/")
            shutil.rmtree(pdf_page_photos_path)
            continue

        TARGET_DATES = metadata['TARGET_DATES']
        print(TARGET_DATES)
        if TARGET_DATES == {
            "this_quarter": (0, 0, 0),
            "previous_quarter": (0, 0, 0),
            "same_q_last_year": (0, 0, 0)
        }:
            print(f"Metadata extraction failed for {pdf_file.name}. Skipping this file.")
            shutil.copy(pdf_path, "./pdfs_not_processed/")
            shutil.rmtree(pdf_page_photos_path)
            continue

        page_number = get_page_number(pdf_page_photos_path, "consolidated")

        if not page_number:
            page_number = get_page_number(pdf_page_photos_path, "alternative")

            if not page_number:
                shutil.copy(pdf_path, "./pdfs_not_processed/")
                shutil.rmtree(pdf_page_photos_path)
                continue

        print(f"Pages to be processed: {page_number}")


        for i in page_number:
            md_directory = 'md_files'
            md_filename = os.path.join(md_directory, f'output.md')

            # Create the directory if it doesn't exist
            os.makedirs(md_directory, exist_ok=True)

            # Sample markdown content
            markdown_content = """

            """

            # Write the file
            with open(md_filename, 'w', encoding='utf-8') as file:
                
                
                file.write(markdown_content.strip() + '\n')


            processing_page_number = str(i-1)

            processing_photo = os.path.join(pdf_page_photos_path, f"page_{i}.jpg")
            

            
            #no_table = get_rmd_using_docling(
            #        processing_photo,
            #        "./md_files"
            #    )
            no_table = get_rmd_using_unstructures_llamaparse(
                    processing_photo,
                    pdf_path,
                    processing_page_number,
                    "./md_files"
                )
            # Save output.md to another folder with PDF filename
            try:
                # Get PDF filename without extension
                pdf_name_without_ext = Path(pdf_file).stem

                # Create destination folder for saved markdown files
                saved_md_folder = "./saved_md_files"
                os.makedirs(saved_md_folder, exist_ok=True)

                # Copy output.md to destination with PDF filename
                source_md = "./md_files/output.md"
                if os.path.exists(source_md):
                    destination_md = os.path.join(saved_md_folder, f"{pdf_name_without_ext}_{i}.md")
                    shutil.copy2(source_md, destination_md)
                    print(f"Saved output.md as {destination_md}")
            except Exception as e:
                print(f"Failed to save output.md. Reason: {e}")
            
            if no_table == "no tables found":
                continue

            else:
                #llm_json = get_response_from_llm("./md_files/output.md", pdf_file.name)
                #llm_json = extract_financial_data("./md_files/output.md", pdf_file.name)
                extracted_json = get_values("./md_files/output.md", pdf_file.name, TARGET_DATES)
                print(extracted_json)
                # 3. Merge both dictionaries together
                merged_master_record = metadata | extracted_json

                # 4. Remove the unwanted keys completely from the final file structure
                # (Using None as a fallback prevents a crash if the key happens to be missing)
                merged_master_record.pop("quarter_ending_date", None)
                merged_master_record.pop("TARGET_DATES", None)

                # View your clean final dictionary format
                import pprint
                pprint.pprint(merged_master_record)

                # Assuming 'merged_master_record' contains your combined dictionary from the previous step

                # 1. Extract raw numerical values from the merged dictionary
                tq_total_income = merged_master_record.get("this_quarter_total_income", 0)
                tq_other_income = merged_master_record.get("this_quarter_other_income", 0)
                tq_expenses = merged_master_record.get("this_quarter_expenses", 0)
                tq_comp_income = merged_master_record.get("this_quarter_comprehensive_income", 0)

                ly_total_income = merged_master_record.get("same_quarter_last_year_total_income", 0)
                ly_other_income = merged_master_record.get("same_quarter_last_year_other_income", 0)
                ly_comp_income = merged_master_record.get("same_quarter_last_year_comprehensive_income", 0)

                # 2. Compute Adjusted Operations Revenue (Total Income - Other Income)
                this_quarter_revenue = tq_total_income - tq_other_income
                same_quarter_last_year_revenue = ly_total_income - ly_other_income

                # 3. Calculate financial metrics safely to handle division-by-zero scenarios
                if same_quarter_last_year_revenue != 0:
                    revenue_yoy_growth = ((this_quarter_revenue - same_quarter_last_year_revenue) / same_quarter_last_year_revenue) * 100
                else:
                    revenue_yoy_growth = 0.0

                if this_quarter_revenue != 0:
                    opm_percentage = ((this_quarter_revenue - tq_expenses) / this_quarter_revenue) * 100
                else:
                    opm_percentage = 0.0

                if ly_comp_income != 0:
                    comp_income_yoy_growth = ((tq_comp_income - ly_comp_income) / ly_comp_income) * 100
                else:
                    comp_income_yoy_growth = 0.0

                # 4. Construct your requested derived record format
                derived_master_record = {
                    "file_name": merged_master_record.get("file_name", ""),
                    "company_name": merged_master_record.get("company_name", ""),
                    "publication_date": merged_master_record.get("publication_date", ""),
                    "quarter": merged_master_record.get("quarter", ""),
                    "pdf_file_name": merged_master_record.get("pdf_file_name", ""),

                    # Rounded values to 2 decimal places for standard financial reporting cleanliness
                    "this_quarter_total_income": round(this_quarter_revenue, 2),
                    "revenue yoy growth%": round(revenue_yoy_growth, 2),
                    "opm%": round(opm_percentage, 2),
                    "this_quarter_comprehensive_income": round(comp_income_yoy_growth, 2)
                }

                # View your derived structure
                import pprint
                pprint.pprint(derived_master_record)


                write_or_append_csv(derived_master_record, "financial_changes.csv")
            
            try:
                #shutil.rmtree(pdf_page_photos_path)
                shutil.rmtree("./md_files")
                #shutil.move(, destination_path)

                #print("Folder and all its contents deleted successfully.")
            except Exception as e:
                print(f"Failed to delete {folder_path}. Reason: {e}")
            




        # Deleting the folder after processing
        try:
            shutil.rmtree(pdf_page_photos_path)
            #shutil.rmtree("./md_files")
            #shutil.move(, destination_path)

                #print("Folder and all its contents deleted successfully.")
        except Exception as e:
            print(f"Failed to delete {folder_path}. Reason: {e}")

        
        shutil.move(pdf_file, "./processed_pdf's")

        print("-------------------------------------------------------------------------")

        #time.sleep(7 * 60)
        # Your logic here (e.g., extracting text, renaming, moving)
        # ...
else:
    print("The specified folder does not exist.") 



# 2. Record the end time
end = time.perf_counter()

# 3. Calculate the difference
print(f"Total time: {end - start:.6f} seconds")