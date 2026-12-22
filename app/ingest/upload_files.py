"""
upload_files.py - small helpers for /upload. Each function has one job:
  check_pdf_header  - is the upload really a PDF?
  save_upload_file  - save the upload to disk in pieces, with a size limit
  count_pdf_pages   - how many pages does the saved PDF have?
  name_is_taken     - does a document with this name exist already?
They raise ValueError with a clear message. /upload turns that into a status code.

The last part keeps the list of files that came in through /upload (data/uploaded_files.json),
so that "delete the uploaded documents" never touches a document that was put there by hand.
"""
import json
import logging
import threading
from pathlib import Path

from pypdf import PdfReader

from app.ingest.file_names import make_safe_file_name
from app.logs.request_log import write_log
from app.paths import DATA_DIR, RAW_DOCS_DIR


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


# ---------- the list of uploaded files ----------
# One JSON list of file names, for example ["report.pdf", "letter.pdf"].
UPLOADED_LIST_PATH = DATA_DIR / "uploaded_files.json"
# Two requests can finish at the same moment. The lock lets only one of them change the list at a time.
_uploaded_list_lock = threading.Lock()


def document_paths(safe_file_name):
    """Returns the three files one document has in data/docs: the PDF, <stem>_llama.md and <stem>_clean.md."""
    pdf_path = RAW_DOCS_DIR / safe_file_name
    llama_md_path = pdf_path.with_name(pdf_path.stem + "_llama.md")
    clean_md_path = pdf_path.with_name(pdf_path.stem + "_clean.md")
    return [pdf_path, llama_md_path, clean_md_path]


def _write_uploaded_names(names):
    # Write to a second file first and then swap it in, so a crash cannot leave a half-written list.
    temporary_path = UPLOADED_LIST_PATH.with_name(UPLOADED_LIST_PATH.name + ".tmp")
    temporary_path.write_text(json.dumps(sorted(set(names)), indent=2), encoding="utf-8")
    temporary_path.replace(UPLOADED_LIST_PATH)


def read_uploaded_names():
    """Returns the names of the files that came in through /upload, sorted.
    A missing or unreadable list gives []. A name that is not a safe file name is skipped and logged:
    the list is a file on disk, and these names are later used to delete files."""
    if not UPLOADED_LIST_PATH.exists():
        return []
    try:
        stored = json.loads(UPLOADED_LIST_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        write_log("upload.log", "Uploaded list cannot be read", f"{type(error).__name__}: {error}", logging.ERROR)
        return []
    if not isinstance(stored, list):
        write_log("upload.log", "Uploaded list cannot be read", "the file does not hold a list", logging.ERROR)
        return []

    names = []
    for name in stored:
        try:
            is_safe = isinstance(name, str) and make_safe_file_name(name) == name
        except ValueError:
            is_safe = False
        if is_safe:
            names.append(name)
        else:
            write_log("upload.log", "Uploaded list has an unsafe name", f"skipped {name!r}", logging.WARNING)
    return sorted(set(names))


def remember_uploaded_name(safe_file_name):
    """Adds one file name to the list of uploaded files."""
    with _uploaded_list_lock:
        names = read_uploaded_names()
        if safe_file_name not in names:
            names.append(safe_file_name)
        _write_uploaded_names(names)


def forget_uploaded_name(safe_file_name):
    """Removes one file name from the list of uploaded files. A name that is not in the list is ignored."""
    with _uploaded_list_lock:
        names = read_uploaded_names()
        if safe_file_name in names:
            names.remove(safe_file_name)
            _write_uploaded_names(names)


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
