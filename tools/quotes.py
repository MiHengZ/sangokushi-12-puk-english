import re
def oq(s):
    """straight quotes: the font draws '"' as a closing quote and '^' as an opening one -> mark the opening quotes"""
    return re.sub(r'(^|[\s(\[{:/\-])"(?=\S)', lambda m: m.group(1) + '^', s)
