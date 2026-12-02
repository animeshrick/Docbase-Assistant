import logging
from pathlib import Path    
from llama_cloud import LlamaCloud
from app.config import get_required_setting
from app.logs.request_log import write_log
from app.paths import RAW_DOCS_DIR
# import pdfplumber
from app.ingest.cleanup import cleanup_text


def parse_pdf_with_llama_cloud(pdf_path: Path):
    write_log("llama_cloud_parse.log","Running parse_pdf_with_llama_cloud..... ", str(pdf_path))

    llama_cloud_api_key = get_required_setting("LLAMA_CLOUD_API_KEY")
    client = LlamaCloud(api_key=llama_cloud_api_key)

    # Upload the PDF file
    file_obj = client.files.create(file=str(pdf_path), purpose="parse")

    # Submit the parsing request and wait for completion
    try:
        result = client.parsing.parse(
            file_id=file_obj.id,
            tier="agentic",
            version="latest",
            expand=["markdown"],
        )
    except Exception as e:
        write_log("llama_cloud_parse.log","Error while parsing", f"{str(pdf_path)}: {e}", logging.ERROR)
        raise

    # pages_markdown = [page.markdown for page in result.markdown.pages]
    # full_markdown = "\n\n".join(pages_markdown)
    parts = []
    for page_number, page in enumerate(result.markdown.pages, start=1):
        parts.append(f"--- Page {page_number} ---")
        parts.append(page.markdown)
    full_markdown = "\n\n".join(parts)
    write_log("full_markdown.log","full markdown", str(full_markdown))

    # output_md_path = pdf_path.with_suffix(".md")
    output_md_path = pdf_path.with_name(pdf_path.stem + "_llama_cleaned.md")
    cleaned, _ = cleanup_text(full_markdown)
    write_log("cleaned.log","cleaned text", str(cleaned))
    output_md_path.write_text(cleaned or "")
    
    # output_txt_path = pdf_path.with_suffix(".txt")
    # output_txt_path.write_text(result.text_full or "")
    
    # logging.info(f"Wrote {len(result.markdown_full or '')} chars of markdown to {output_md_path}, "
                #  f"{len(result.text_full or '')} chars of text to {output_txt_path}")

    return result

'''
# Not effiecnt to extract text and tables separately.
def parse_pdf_with_pdfplumber(pdf_path: Path):
    page_results = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text()
            tables = page.extract_tables()
            
            if text:
                page_results.append(f"--- Page {page_number} ---\n{text}")
            else:
                page_results.append(f"--- Page {page_number} ---\nNo text found on this page.")

            for table_number, table in enumerate(tables, start=1):
                page_results.append(f"[Table {table_number} on page {page_number}]")
                for row in table:
                    page_results.append(" | ".join(str(cell or "") for cell in row))

    output_md_path = pdf_path.with_name(pdf_path.stem + "_pdfplumber.md")
    output_md_path.write_text("\n\n".join(page_results), encoding="utf-8")

    return page_results
'''


if __name__ == "__main__":
    pdf_files = sorted(RAW_DOCS_DIR.glob("*.pdf"))
    for pdf_file in pdf_files:
        try:
            # parse_pdf_with_pdfplumber(pdf_file)
            parse_pdf_with_llama_cloud(pdf_file)
        except Exception as error:
            write_log("llama_cloud_parse.log","Error while parsing", f"{str(pdf_file)}: {error}", logging.ERROR)