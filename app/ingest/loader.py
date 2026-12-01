import logging
from pathlib import Path    
from llama_cloud import LlamaCloud
from app.config import get_required_setting


def parse_pdf_with_llama_cloud(pdf_path: Path):
    llama_cloud_api_key = get_required_setting("LLAMA_CLOUD_API_KEY")
    client = LlamaCloud(api_key=llama_cloud_api_key)

    # Upload the PDF file
    file_obj = client.files.create(file=str(pdf_path), purpose="parse")

    # Submit the parsing request and wait for completion
    result = client.parsing.parse(
        file_id=file_obj.id,
        tier="agentic",
        version="latest",
        expand=["markdown"],
    )

    output_md_path = pdf_path.with_suffix(".md")
    output_md_path.write_text(result.markdown_full or "")
    
    # output_txt_path = pdf_path.with_suffix(".txt")
    # output_txt_path.write_text(result.text_full or "")
    
    # logging.info(f"Wrote {len(result.markdown_full or '')} chars of markdown to {output_md_path}, "
                #  f"{len(result.text_full or '')} chars of text to {output_txt_path}")

    return result