import string


# The only characters a saved file name may contain. Everything else is removed.
ALLOWED_CHARACTERS = string.ascii_letters + string.digits + " ._-"

# Windows refuses these names with any extension, so CON.pdf cannot be saved.
RESERVED_WINDOWS_NAMES = [
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
]

# Longest name that is accepted, counted with the ".pdf" ending.
MAX_FILE_NAME_LENGTH = 100


def make_safe_file_name(raw_file_name):
    """Turns the file name sent by the client into a name that is safe to save inside data/docs.
    Returns the safe name, always ending in lower case ".pdf".
    Raises ValueError with a clear message when the name cannot be used."""
    if raw_file_name is None:
        raise ValueError("the file name is missing")

    # 1. Keep only the last part, so "..\\..\\evil.pdf" and "../../evil.pdf" both become "evil.pdf".
    #    Both separators are handled here, because Linux does not treat "\" as a separator.
    last_part = raw_file_name.replace("\\", "/").split("/")[-1]

    # 2. Keep only the allowed characters.
    cleaned_name = ""
    for character in last_part:
        if character in ALLOWED_CHARACTERS:
            cleaned_name += character

    # 3. Split at the last dot. The extension must be pdf, in any letter case.
    stem, dot, extension = cleaned_name.rpartition(".")
    if extension.lower() != "pdf":
        raise ValueError("only PDF files are accepted")

    # 4. Remove spaces and dots from both ends of the stem. A stem like "..." becomes empty here.
    stem = stem.strip(" .")
    if stem == "":
        raise ValueError("the file name is empty")

    # 5. Windows looks at the part before the first dot, so "CON.backup.pdf" is refused too.
    first_part = stem.split(".")[0].strip()
    if first_part.upper() in RESERVED_WINDOWS_NAMES:
        raise ValueError("this file name is not allowed")

    # 6. Build the result and check its length.
    safe_file_name = stem + ".pdf"
    if len(safe_file_name) > MAX_FILE_NAME_LENGTH:
        raise ValueError(f"the file name is longer than {MAX_FILE_NAME_LENGTH} characters")

    return safe_file_name


if __name__ == "__main__":
    print(make_safe_file_name("data/docs/01_Leave_and_Holiday_Policy_clean.pdf"))
