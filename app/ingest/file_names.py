import string


ALLOWED_CHARACTERS = string.ascii_letters + string.digits + " ._-"



def make_safe_file_name(raw_file_name):
    last_part = raw_file_name.replace("\\", "/").split("/")[-1]
    cleaned_name = ""
    for character in last_part:
        if character in ALLOWED_CHARACTERS:
            cleaned_name += character
    stem, dot, extension = cleaned_name.rpartition(".")
    if extension.lower() != "pdf":
        raise ValueError("only PDF files are accepted")

    if stem == "":
        raise ValueError("the file name is empty")

    print(f"cleaned_name: {cleaned_name}")
    print(f"stem: {stem}")
    print(f"dot: {dot}")
    print(f"extension: {extension}")

    return stem + ".pdf"

if __name__ == "__main__":
    make_safe_file_name("data/docs/01_Leave_and_Holiday_Policy_clean.pdf")
