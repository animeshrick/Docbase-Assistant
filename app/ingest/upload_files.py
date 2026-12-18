"""
upload_files.py - small helpers for /upload. Each function has one job:
  check_pdf_header  - is the upload really a PDF?
  save_upload_file  - save the upload to disk in pieces, with a size limit
  count_pdf_pages   - how many pages does the saved PDF have?
They raise ValueError with a clear message. /upload turns that into a status code.
"""
from pathlib import Path

from pypdf import PdfReader

from app.paths import RAW_DOCS_DIR  # not used yet: the "name already exists" check will need it


PIECE_SIZE = 1024 * 1024             # read 1 MB at a time
MAX_UPLOAD_BYTES = 5 * 1024 * 1024   # largest upload that is accepted: 5 MB (decision U3)
MAX_PDF_PAGES = 20                   # most pages that are accepted (decision U3)
PDF_HEADER = b"%PDF-"                # every PDF file starts with these 5 bytes


def check_pdf_header(upload_file_object):
    """Raises ValueError when the upload does not start with %PDF-.
    Call it BEFORE save_upload_file. It puts the read position back to the start,
    so the save still gets the whole file."""
    first_bytes = upload_file_object.read(len(PDF_HEADER))
    upload_file_object.seek(0)  # go back to the start, or the save would miss the first 5 bytes
    if first_bytes != PDF_HEADER:
        raise ValueError("the file is not a PDF")


def save_upload_file(upload_file_object, target_path, max_bytes):
    """Saves the upload to target_path, reading PIECE_SIZE bytes at a time.
    Returns how many bytes were saved.
    Raises ValueError when the upload is larger than max_bytes. The half-saved file is removed.
    Raises FileExistsError when target_path already exists. That file is left untouched."""
    target_path = Path(target_path)
    total_bytes = 0
    finished = False  # becomes True only when the whole upload was saved

    # "x" = create a new file, and fail if the name already exists. "b" = bytes.
    # If this line fails, nothing was created, so there is nothing to clean up.
    target_file = open(target_path, "xb")
    try:
        while True:
            piece = upload_file_object.read(PIECE_SIZE)
            if piece == b"":  # nothing left to read
                finished = True
                break
            total_bytes += len(piece)
            if total_bytes > max_bytes:  # stop at the first piece that passes the limit
                break
            target_file.write(piece)
    finally:
        # This part always runs, also when read or write raised an error.
        # Close first: Windows refuses to delete a file that is still open.
        target_file.close()
        if not finished:
            target_path.unlink()  # never leave a half-saved file on disk

    if not finished:
        raise ValueError("the file is too large")
    return total_bytes


def count_pdf_pages(pdf_path):
    """Returns the number of pages of the PDF at pdf_path.
    Raises ValueError when pypdf cannot read the file (damaged, or not a real PDF)."""
    try:
        page_count = len(PdfReader(pdf_path).pages)
    except Exception as error:
        # A damaged file can make pypdf raise many different error types, so all of them are caught here.
        # "from error" keeps the original error in the traceback.
        raise ValueError("the PDF cannot be read") from error
    return page_count

def name_is_taken(safe_file_name):
    # Part A
    stem = safe_file_name.removesuffix(".pdf")
    names_to_check = [
        safe_file_name.lower(),
        (stem + "_llama.md").lower(),
        (stem + "_clean.md").lower(),
    ]
    # Part B
    existing_names = []
    for path in RAW_DOCS_DIR.iterdir():
        existing_names.append(path.name.lower())
    # Part C
    for name in names_to_check:
        if name in existing_names:
            return True
    # Part D
    return False


if __name__ == "__main__":
    # Small self-check without a server. Run: python -m app.ingest.upload_files
    import io
    import tempfile

    with tempfile.TemporaryDirectory() as temporary_folder:
        fake_upload = io.BytesIO(PDF_HEADER + b"x" * 95)  # a fake upload of 100 bytes
        check_pdf_header(fake_upload)
        saved_path = Path(temporary_folder) / "test.pdf"
        print(save_upload_file(fake_upload, saved_path, 200))  # must print 100
        print(name_is_taken("01_Leave_and_Holiday_Policy.pdf"))   # must print True
        print(name_is_taken("new_file.pdf"))

        try:
            save_upload_file(io.BytesIO(b"x" * 100), Path(temporary_folder) / "big.pdf", 50)
        except ValueError as error:
            print("rejected:", error)  # must print: rejected: the file is too large
