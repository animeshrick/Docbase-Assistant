# Week 3: system prompt that answers only from context and cites file and page

def get_system_prompt():
    system_prompt = '''You answer questions about company HR policies.
                        Use only the CONTEXT. Do not use outside knowledge.
                        If the CONTEXT does not contain the answer, reply exactly: NOT_FOUND
                        Otherwise give a short answer. Then add a blank line and, on its own last line, only the chunk numbers you used, separated by commas, no brackets. If you used chunks 2 and 4, write exactly: USED: 2,4
                    '''
    return system_prompt

def build_user_prompt(question, hits):
    context_blocks = []
    for number, hit in enumerate(hits, start=1):
        metadata = hit["metadata"]
        header = (f"[{number}] {metadata['source_file']}, pages "
                  f"{metadata['page_start']} to {metadata['page_end']}, "
                  f"{metadata['section_heading']}")
        # strip(): chunk text starts with an empty line
        context_blocks.append(header + "\n" + hit["text"].strip())
    context_text = "\n\n".join(context_blocks)
    return f"CONTEXT\n{context_text}\n\nQUESTION\n{question}"
