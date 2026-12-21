"""Lightweight, line-based navigation. Never load a project language server."""
import re
from pathlib import PurePath

SYNTAX = {}
def register(suffixes, words, declarations):
    for suffix in suffixes.split():
        SYNTAX['.'+suffix] = (frozenset(words.split()), re.compile(
            r'^\s*(?:' + declarations + r')\s+([A-Za-z_$][\w$]*)', re.M))

register('js jsx mjs cjs ts tsx', 'import export default from async await class function return let const var if else for while break continue new throw try catch interface type extends',
         r'(?:(?:export|default|declare|async|abstract)\s+)*(?:function\*?|class|interface|type|enum|const|let|var)')
register('lua', 'function local end return if then else elseif for in do while repeat until nil true false and or not break',
         r'(?:local\s+)?function')
register('rs', 'fn pub impl use let mut enum struct trait type mod match return if else for in while loop async await',
         r'(?:(?:pub(?:\(crate\))?|async|unsafe)\s+)*(?:fn|struct|enum|trait|type|mod|const)')
register('go', 'func type struct var package import const for range if else return go defer select switch case',
         r'func(?:\s+\([^)]*\))?|type|var|const')
register('rb', 'def class module end return if elsif else do require true false nil',r'def(?:\s+self\.)?|class|module')
register('java cs', 'public private protected static void class interface enum new return if else try catch throw import package using namespace',
         r'(?:(?:public|private|protected|abstract|static|final|sealed)\s+)*(?:class|interface|enum|record|struct)')
IMPORT = re.compile(r"""(?:\brequire\s*\(?\s*|\bfrom\s+|^\s*import\s+)['"]([\w@./-]+)['"]|^\s*(?:use|import|using)\s+([\w.:]+)""",re.M)

def syntax(name):
    return SYNTAX.get(PurePath(name).suffix.lower())

def scan(name, text):
    _, pattern = syntax(name)
    names = pattern.findall(text)
    if name.lower().endswith('.lua'):
        names += re.findall(r'(?m)^\s*function\s+[\w.]+[.:](\w+)',text)
    imports = [a or b for a,b in IMPORT.findall(text)]
    return ', '.join(dict.fromkeys(names)), ', '.join(dict.fromkeys(imports))
