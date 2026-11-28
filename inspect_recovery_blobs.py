from pathlib import Path
import ast

folder = Path(r"D:\SupplyShieldAI_recovery\all_unreachable_blobs")

for path in sorted(folder.glob("*.blob")):
    raw = path.read_bytes()

    try:
        source = raw.decode("utf-8-sig")
        tree = ast.parse(source)
    except (UnicodeDecodeError, SyntaxError):
        continue

    imports = []
    definitions = []

    for node in tree.body:
        if isinstance(node, ast.Import):
            imports.extend("import " + n.name for n in node.names)
        elif isinstance(node, ast.ImportFrom):
            names = ", ".join(n.name for n in node.names)
            imports.append(f"from {node.module or ''} import {names}")
        elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.append(
                f"{node.__class__.__name__}: {node.name}"
            )

    print("\n" + "=" * 90)
    print(f"BLOB: {path.stem} | SIZE: {len(raw)} bytes")
    print("IMPORTS:")
    for item in imports[:12]:
        print("  ", item)
    print("DEFINITIONS:")
    for item in definitions:
        print("  ", item)
