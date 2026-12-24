"""Every module-level name the code uses is defined somewhere in its module. A function cut out by a bad edit is otherwise
found only when it is called, and some callers catch every error and show "no data" instead."""
import builtins
import glob
import os
import symtable

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
failures = []


def missing_names(source, filename):
    top = symtable.symtable(source, filename, "exec")
    defined = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    used = set()

    def walk(table):
        for s in table.get_symbols():
            if s.is_declared_global() and s.is_assigned():
                defined.add(s.get_name())
            if s.is_referenced() and (s.is_global() or table is top):
                used.add(s.get_name())
        for child in table.get_children():
            walk(child)

    walk(top)
    return sorted(n for n in used - defined - set(dir(builtins)) if not (n.startswith("__") and n.endswith("__")))   # Python's own


for path in [os.path.join(ROOT, "app.py")] + sorted(glob.glob(os.path.join(ROOT, "brewlist", "*.py"))):
    with open(path, encoding="utf-8") as f:
        gone = missing_names(f.read(), path)
    if gone:
        failures.append((os.path.relpath(path, ROOT), gone))
        print("FAIL", os.path.relpath(path, ROOT), "uses names it never defines:", ", ".join(gone))

probe = missing_names("def a():\n    return b() + len([])\n", "probe")
if probe != ["b"]:
    failures.append("probe")
    print("FAIL the check itself does not see a missing function:", probe)
if not failures:
    print("ok   no module uses a name it never defines")
print("FAILURES:", failures or "none")
