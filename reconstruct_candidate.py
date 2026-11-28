from pathlib import Path
import shutil

recovery = Path(r"D:\SupplyShieldAI_recovery")
blob_dir = recovery / "unmapped_blobs"
baseline = recovery / "snapshot_160c424"
candidate = recovery / "candidate_source"

# Start with a copy of the recovered baseline.
if candidate.exists():
    shutil.rmtree(candidate)

shutil.copytree(baseline, candidate)

# Map recovered Git blobs to their verified source paths.
mapping = {
    "12881efdb44097fce8cf7b42dfccc42f88ea7d23": "backend/app/services/gdelt/incident_extraction_service.py",
    "45fc234028dea029c1a9cb5e178ad14ae5dc9904": "backend/app/repositories/gdelt/classification_repository.py",
    "5ac235ab7278475a064c98609b1055e8c7e890b0": "backend/tests/test_gdelt_incident_repository.py",
    "62260ccfade2c4e43ed52133b123a2dd8d95dfed": "backend/app/core/config.py",
    "6d026c06798746c809c803909fa6e63f5b1b3351": "backend/tests/test_gdelt_api.py",
    "73a4f0dc8485819d2dcce1213e2e98dffd3e5ac2": "backend/app/services/gdelt/ingestion_service.py",
    "8f923d61ba1987e4b5639fb2a05f88027b93d9f5": "backend/app/services/gdelt/context_analysis_service.py",
    "93a6bb812ea0a9124d15fe4d1bd33e4efcfa1efe": "backend/app/repositories/gdelt/gdelt_repository.py",
    "b226369bf5d76dae1af94c00d54852bb86208803": "backend/app/repositories/gdelt/context_analysis_repository.py",
    "b5f029ecf6752a8f894e0f5ba2dfc83d6cd3ace9": "backend/tests/test_gdelt_incident_extraction_runs.py",
    "eb686a952734e307b40424a67094adc7d6c6ba64": "backend/app/repositories/gdelt/article_aggregation_repository.py",
    "f940874d1a8106f8fa93df54ffe469ec6fb6ec1e": "backend/app/repositories/gdelt/relevance_repository.py",
    "fb8a07fbc521473f1ad05b5b48f59942f2c04bb7": "backend/app/services/gdelt/article_fetch_service.py",
    "056fe9a641ca8db05275622db9da0817acf40d38": "backend/app/services/gdelt/classification_service.py",
    "081756b2d4637ecbc710bf01e86e7aa3c33cb749": "backend/app/services/gdelt/content_quality_service.py",
    "2b099db2fb6a7a0f9c9a1b0dd15aa69535d4abfd": "backend/app/repositories/gdelt/article_content_repository.py",
    "50036391234e83634d166d0abe9fd2111507c1e8": "backend/tests/test_gdelt_content_quality.py",
    "566d32c98779e1380b13dd440eab397627ca98b3": "backend/tests/test_gdelt_incident_extraction.py",
    "5edb7ea7735c54456b3365b01a5b34f841f1614a": "backend/app/services/gdelt/relevance_service.py",
    "710d8ad91b355bb2d7a7167489cb5bcd0a87e244": "backend/app/api/routes/gdelt.py",
    "753da345a391562d786be154f2ac69cf1c09d24c": "backend/app/services/gdelt/aggregation_service.py",
    "c0db4e64b371de88e1b5089ecd911cd7a211308f": "backend/app/repositories/gdelt/incident_repository.py",
    "d147feb7b780aade02204ce831666a367a274b70": "backend/app/services/gdelt/normalization_service.py",
    "d2b55d7308c6296adbc2cc922a36861a4db8c484": "backend/app/services/gdelt/incident_pipeline_service.py",
    "f57789f849c2d0070c731215ce704e287dfe0405": "backend/app/main.py",
    "fd5548531c06e90cf71f2503a4b1b4bb68860210": "backend/tests/test_gdelt_incident_pipeline.py",
}

for object_hash, relative_path in mapping.items():
    source = blob_dir / f"{object_hash}.blob"
    destination = candidate / relative_path

    if not source.exists():
        raise FileNotFoundError(f"Missing recovered blob: {source}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)

# Create package markers where required.
for folder in [
    candidate / "backend/app/repositories/gdelt",
    candidate / "backend/app/services/gdelt",
]:
    folder.mkdir(parents=True, exist_ok=True)
    init_file = folder / "__init__.py"
    if not init_file.exists():
        init_file.write_text("", encoding="utf-8")

print(f"Candidate source created: {candidate}")
print(f"Recovered blobs mapped: {len(mapping)}")

for relative_path in mapping.values():
    path = candidate / relative_path
    print(f"{path.stat().st_size:>8} bytes  {relative_path}")
