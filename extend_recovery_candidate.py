from pathlib import Path
import shutil

root = Path(r"D:\SupplyShieldAI_recovery")
blob_dir = root / "all_unreachable_blobs"
candidate = root / "candidate_source"

mapping = {
    "f2823ac59a7e1fb89fa3d6f02a3528fdf8782e90":
        "backend/app/repositories/rag/document_repository.py",

    "aef8b4fa7e36f49a61dfea952b630d1f47d64117":
        "backend/app/api/routes/recovery.py",

    "b1a5a15b24a20ba5672f7579a6753378b06bd043":
        "backend/app/schemas/recovery_evidence.py",

    "7419d1dd31b3e79290569ccc3852878393bb0b1a":
        "backend/app/schemas/recovery_evaluation.py",

    "617d445288d87d5bd71dbe8c057e2de2cb1b7e45":
        "backend/app/services/recovery/evidence_service.py",

    "c3021ed3e9c5c40a0d8d55e1ab1a33fa088f05f0":
        "backend/app/services/recovery/evaluation_service.py",

    "359d43c3639e55d394d28c90254b0edd13b01a55":
        "backend/requirements.txt",

    "2561de99ccce8e479714e828a889f7957eb17b0f":
        "backend/tests/test_recovery_evidence_service.py",

    "6d28a440d78cd3f01a5f92661ca2ded6ffdff8fa":
        "backend/tests/test_recovery_evaluation_models.py",

    "e9454c3c80932bed612ec969d845ba0fa01c8668":
        "backend/tests/test_recovery_evidence_models.py",

    "d83fcb319388af0775a9d98963b5be3ca8c5413f":
        "backend/tests/test_recovery_evaluation_service.py",

    "571f9da630a481285afb66be885c5a4bda8362d5":
        "backend/tests/test_recovery_evaluation_api.py",

    "6fa8672e2bc1502579f3cb97d15aa2f0b0929039":
        "backend/tests/test_vector_repository.py",

    "893f9f36100b4c751d859b32d89a291efba8cd30":
        "backend/tests/test_retrieval_service.py",

    "92a5b1bd792cc05a0ad5d42d39d17f1738187618":
        "backend/tests/test_indexing_service.py",

    "ecb81b97738683ce57907ec4adb913284705dd39":
        "backend/tests/test_document_repository_coverage.py",

    "c8e0f5f63f636258b44cd7c4c400bc9b327115fe":
        "backend/tests/test_document_service.py",
}

if not candidate.exists():
    raise FileNotFoundError(f"Candidate folder not found: {candidate}")

for object_hash, relative_path in mapping.items():
    source = blob_dir / f"{object_hash}.blob"
    destination = candidate / relative_path

    if not source.exists():
        raise FileNotFoundError(f"Missing blob: {source}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)

    print(f"{source.stat().st_size:>8} bytes  {relative_path}")

print(f"\nMapped {len(mapping)} additional blobs.")
print(f"Candidate: {candidate}")
