import subprocess
from pathlib import Path

hashes = [
    "12881efdb44097fce8cf7b42dfccc42f88ea7d23",
    "45fc234028dea029c1a9cb5e178ad14ae5dc9904",
    "5ac235ab7278475a064c98609b1055e8c7e890b0",
    "62260ccfade2c4e43ed52133b123a2dd8d95dfed",
    "6d026c06798746c809c803909fa6e63f5b1b3351",
    "73a4f0dc8485819d2dcce1213e2e98dffd3e5ac2",
    "8f923d61ba1987e4b5639fb2a05f88027b93d9f5",
    "93a6bb812ea0a9124d15fe4d1bd33e4efcfa1efe",
    "b226369bf5d76dae1af94c00d54852bb86208803",
    "b5f029ecf6752a8f894e0f5ba2dfc83d6cd3ace9",
    "eb686a952734e307b40424a67094adc7d6c6ba64",
    "f940874d1a8106f8fa93df54ffe469ec6fb6ec1e",
    "fb8a07fbc521473f1ad05b5b48f59942f2c04bb7",
    "056fe9a641ca8db05275622db9da0817acf40d38",
    "081756b2d4637ecbc710bf01e86e7aa3c33cb749",
    "2b099db2fb6a7a0f9c9a1b0dd15aa69535d4abfd",
    "50036391234e83634d166d0abe9fd2111507c1e8",
    "566d32c98779e1380b13dd440eab397627ca98b3",
    "5edb7ea7735c54456b3365b01a5b34f841f1614a",
    "710d8ad91b355bb2d7a7167489cb5bcd0a87e244",
    "753da345a391562d786be154f2ac69cf1c09d24c",
    "c0db4e64b371de88e1b5089ecd911cd7a211308f",
    "d147feb7b780aade02204ce831666a367a274b70",
    "d2b55d7308c6296adbc2cc922a36861a4db8c484",
    "f57789f849c2d0070c731215ce704e287dfe0405",
    "fd5548531c06e90cf71f2503a4b1b4bb68860210",
]

output = Path(r"D:\SupplyShieldAI_recovery\unmapped_blobs")
output.mkdir(parents=True, exist_ok=True)

for object_hash in hashes:
    result = subprocess.run(
        ["git", "cat-file", "blob", object_hash],
        check=True,
        capture_output=True,
    )

    path = output / f"{object_hash}.blob"
    path.write_bytes(result.stdout)

    text = result.stdout.decode("utf-8", errors="replace")
    signatures = [
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith(("class ", "def ", "async def "))
    ]

    print(f"\n{object_hash} | {len(result.stdout)} bytes")
    for signature in signatures[:12]:
        print(f"  {signature}")

print(f"\nRecovered {len(hashes)} blobs into: {output}")
