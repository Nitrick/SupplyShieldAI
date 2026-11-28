from pathlib import Path
import subprocess

output = subprocess.check_output(
    ["git", "fsck", "--full", "--no-reflogs", "--unreachable"],
    text=True,
    errors="replace"
)

recovery = Path(r"D:\SupplyShieldAI_recovery\all_unreachable_blobs")
recovery.mkdir(parents=True, exist_ok=True)

count = 0

for line in output.splitlines():
    parts = line.split()
    if len(parts) != 3 or parts[1] != "blob":
        continue

    object_hash = parts[2]

    size = int(subprocess.check_output(
        ["git", "cat-file", "-s", object_hash],
        text=True
    ).strip())

    if size == 0 or size > 500_000:
        continue

    content = subprocess.check_output(
        ["git", "cat-file", "blob", object_hash]
    )

    path = recovery / f"{object_hash}.blob"
    path.write_bytes(content)

    preview = content[:180].decode("utf-8", errors="replace")
    preview = preview.replace("\r", " ").replace("\n", " ")

    print(f"{object_hash} | {size:>8} bytes | {preview[:120]}")
    count += 1

print(f"\nTotal non-empty blobs exported: {count}")
print(f"Saved in: {recovery}")
