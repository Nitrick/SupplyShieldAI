# Article Content Investigation
## Technical Design and Functional Specification

**Project:** SupplyShield AI  
**Module:** Global Intelligence  
**Feature:** Article Content Investigation  
**Document Version:** 1.0  
**Status:** Proposed – Pending Implementation  
**Backend:** FastAPI, Python, SQLite  
**Frontend:** Angular 21, TypeScript, SCSS

---

# 1. Executive Summary

Article Content Investigation transforms raw GDELT source articles into structured, quality-checked, evidence-backed information that can support supply-chain disruption detection.

The system currently has separate capabilities for:

1. Source article collection.
2. Article content retrieval.
3. Content quality assessment.
4. Supply-chain context analysis.
5. Incident extraction.
6. Incident and evidence persistence.

The objective of this feature is to expose these capabilities through a unified investigation workflow, improve visibility into processing states, and establish a reliable foundation for future AI-assisted investigation.

The existing deterministic processing services must be preserved. New functionality must reuse existing services and repositories wherever possible.

# 2. Business Problem

GDELT provides a large volume of global events and related source articles. However, raw event records and article metadata alone are insufficient to establish whether a real supply-chain disruption has occurred.

An article may discuss:

- Political developments without operational consequences.
- Natural disasters affecting infrastructure.
- Port closures and shipping interruptions.
- Manufacturing shutdowns.
- Trade restrictions and export bans.
- Commodity shortages.
- Energy supply disruptions.
- General economic or political developments unrelated to supply chains.

The system must retrieve the underlying article content, evaluate its quality, identify supply-chain indicators, retain supporting evidence, and determine whether further investigation is justified.

The system must avoid treating keyword matches or preliminary relevance assessments as confirmed disruptions.

# 3. Objectives

## 3.1 Primary objectives

- Retrieve original article content.
- Extract readable article text.
- Evaluate extracted content quality.
- Identify supply-chain and disruption indicators.
- Preserve evidence and assessment explanations.
- Support controlled batch processing.
- Support retry and reprocessing.
- Expose investigation results through Angular.
- Provide traceability across processing stages.

## 3.2 Secondary objectives

- Maintain rule and pipeline version information.
- Prevent duplicate incident extraction.
- Support investigation history.
- Provide operational monitoring.
- Prepare the architecture for future AI-based analysis.

# 4. Existing Architecture

The following capabilities are already implemented.

| Component | Responsibility | Existing status |
|---|---|---|
| GDELT source articles | Source article collection | Implemented |
| Article fetch service | Retrieve and extract content | Implemented |
| Content quality service | Evaluate content quality | Implemented |
| Context analysis service | Identify supply-chain indicators | Implemented |
| Incident extraction service | Extract structured incidents | Implemented |
| Incident pipeline service | Coordinate quality and extraction | Implemented |
| Article content repository | Persist fetched content | Implemented |
| Context analysis repository | Persist context assessments | Implemented |
| Incident repository | Persist extraction runs and incidents | Implemented |
| Angular investigation workspace | Unified investigation interface | Planned |

## 4.1 Existing backend services

### Article Fetch Service

File:

`backend/app/services/gdelt/article_fetch_service.py`

Responsibilities:

- Validate article URLs.
- Retrieve publisher HTML.
- Extract readable text using Trafilatura.
- Extract article metadata.
- Handle HTTP and network errors.
- Persist fetch results.
- Execute batch processing.

Existing batch limits:

- Default: 25 articles.
- Minimum: 1 article.
- Maximum: 100 articles.

Existing fetch outcomes:

- `FETCHED`
- `HTTP_ERROR`
- `FETCH_FAILED`
- `EXTRACTION_FAILED`

### Content Quality Service

File:

`backend/app/services/gdelt/content_quality_service.py`

Rule version:

`GDELT-CONTENT-QUALITY-1.1`

Quality thresholds:

| Metric | Threshold |
|---|---:|
| Minimum acceptable words | 150 |
| Minimum review words | 80 |
| Minimum unique-word ratio | 0.25 |
| Maximum duplicate-sentence ratio | 0.25 |

Quality outcomes:

- `ACCEPTABLE`
- `REVIEW_REQUIRED`
- `LOW_QUALITY_CONTENT`

Additional checks:

- Boilerplate content.
- Title/content mismatch.
- Duplicate sentences.
- Unique-word ratio.
- Article length.

**Important:** The supplied implementation demonstrates this quality service inside the incident pipeline. Integration into the independent article-fetch and context-analysis workflows has not yet been established.

### Context Analysis Service

File:

`backend/app/services/gdelt/context_analysis_service.py`

Rule version:

`GDELT-CONTEXT-2.0`

Supply-chain indicator groups:

- LOGISTICS
- MANUFACTURING
- TRADE
- COMMODITIES
- SUPPLIERS
- ENERGY
- CLIMATE_AND_INFRASTRUCTURE
- SUPPLY_CHAIN_IMPACT

Disruption indicator groups:

- NATURAL_DISASTER
- TRANSPORT_DISRUPTION
- PRODUCTION_DISRUPTION
- TRADE_DISRUPTION
- SHORTAGE
- ENERGY_DISRUPTION
- CLIMATE_IMPACT
- OPERATIONAL_IMPACT

Context outcomes:

- `POTENTIAL_SUPPLY_CHAIN_RELEVANCE`
- `INSUFFICIENT_CONTEXT`
- `NOT_SUPPLY_CHAIN_RELEVANT`

The current classification rules require at least two supply-chain categories and one disruption category for potential relevance.

Exclusion phrases can override positive indicators.

The service stores evidence snippets, category scores, reasons, and rule versions.

### Incident Pipeline Service

File:

`backend/app/services/gdelt/incident_pipeline_service.py`

Pipeline version:

`GDELT-INCIDENT-PIPELINE-1.1`

Processing sequence:

1. Retrieve article content.
2. Calculate content fingerprint.
3. Check for an existing extraction run.
4. Evaluate content quality.
5. Stop extraction if quality is not acceptable.
6. Extract incidents when quality is acceptable.
7. Persist extraction results and incidents.

Existing extraction outcomes:

- `CONTENT_NOT_FOUND`
- `QUALITY_REVIEW_REQUIRED`
- `INSUFFICIENT_CONTENT`
- `INCIDENTS_SAVED`
- `NO_INCIDENTS_FOUND`

The pipeline uses content and rule-version-aware idempotency.

# 5. Business Workflow

The proposed user-facing workflow is:

1. Select source articles.
2. Fetch article content.
3. Review fetch results.
4. Inspect content quality.
5. Investigate supply-chain context.
6. Review supporting evidence.
7. Initiate incident extraction.
8. Review extracted incidents.
9. Inspect processing history.

Each operation must be explicit and observable.

Opening the investigation page must not automatically trigger batch processing.

# 6. Functional Requirements

## FR-01: Article Processing Overview

The system must provide a consolidated overview of article processing.

Required metrics:

- Total source articles.
- Articles pending fetch.
- Successfully fetched articles.
- Fetch failures.
- Extraction failures.
- Quality assessment outcomes, when available.
- Context assessments.
- Potentially relevant articles.
- Incident extraction outcomes.

The UI must distinguish actual backend values from unavailable metrics.

It must not display fabricated values or infer processing completion from unrelated counts.

## FR-02: Article Content Fetching

Existing endpoint:

`POST /api/gdelt/articles/fetch`

Parameters:

- `limit`: 1–100, default 25.
- `retry_failed`: Boolean, default false.

Requirements:

- Allow users to initiate a controlled batch.
- Show batch size before execution.
- Display the number requested and processed.
- Display results by fetch status.
- Display individual errors.
- Refresh processing summaries after completion.

The frontend must prevent accidental repeated submissions while a batch is running.

## FR-03: Failed Article Retry

The existing backend supports retrying:

- `FETCH_FAILED`
- `EXTRACTION_FAILED`
- `HTTP_ERROR`

Retry behavior must be explicitly controlled.

The UI must distinguish normal pending processing from retry processing.

A retry must update the existing article content record rather than create duplicate records.

## FR-04: Article Content Explorer

Existing endpoint:

`GET /api/gdelt/articles/{article_id}/content`

Requirements:

- Display article title.
- Display source URL.
- Display final URL.
- Display fetch status.
- Display HTTP status.
- Display content type.
- Display extracted article text.
- Display content hash.
- Display fetch timestamp.
- Display extraction version.
- Display error details.

If content has not been fetched, handle HTTP 404 without treating it as an application crash.

A paginated article-content listing endpoint is proposed because the current supplied implementation does not demonstrate one.

## FR-05: Content Quality Assessment

The existing quality service must be reused.

Requirements:

- Display quality status.
- Display word count.
- Display unique-word ratio.
- Display title match ratio.
- Display duplicate sentence ratio.
- Display quality flags.
- Display boilerplate matches.
- Display quality rule version.

Quality assessment must remain separate from supply-chain relevance.

A high-quality article is not necessarily relevant to supply chains.

A potentially relevant article with insufficient content quality must not be treated as reliable evidence.

A separate persistent quality-assessment history is a proposed enhancement, not an existing demonstrated capability.

## FR-06: Context Investigation

Existing endpoint:

`POST /api/gdelt/articles/analyze`

Parameters:

- `limit`: 1–500, default 100.

Requirements:

- Execute controlled investigation batches.
- Display processed article count.
- Display assessments saved.
- Display results by context status.
- Display rule version.
- Refresh context summaries after execution.

The existing analysis repository selects articles without an existing context record.

Explicit reprocessing for updated rule versions is a proposed enhancement.

## FR-07: Context Investigation Explorer

Existing endpoint:

`GET /api/gdelt/articles/context`

Parameters:

- `limit`
- `offset`
- `status`

Supported statuses:

- `POTENTIAL_SUPPLY_CHAIN_RELEVANCE`
- `INSUFFICIENT_CONTEXT`
- `NOT_SUPPLY_CHAIN_RELEVANT`

Required fields:

- Article ID.
- Article title.
- Canonical URL.
- Context status.
- Supply-chain score.
- Disruption score.
- Evidence.
- Reason.
- Rule version.
- Assessment timestamp.

The current API response does not provide a verified total matching the pagination filters. A proper total-count query must be implemented before presenting complete pagination information.

## FR-08: Incident Extraction

Existing endpoint:

`POST /api/gdelt/incidents/extract?article_id={article_id}`

Requirements:

- Allow extraction for a selected article.
- Display content-quality outcome.
- Display extraction outcome.
- Display incident count.
- Display extracted incidents.
- Display evidence.
- Display pipeline and rule versions.
- Display whether an existing run was reused.

Quality outcomes other than `ACCEPTABLE` must prevent incident extraction, as implemented in the existing pipeline.

Context relevance is not currently demonstrated as a mandatory extraction prerequisite. That behavior must be reviewed before changing the pipeline.

## FR-09: Investigation History

Existing endpoint:

`GET /api/gdelt/incidents/runs`

Parameters:

- `article_id` (optional)
- `limit`
- `offset`

The frontend should expose:

- Run ID.
- Article ID.
- Content hash.
- Pipeline version.
- Quality version.
- Extraction version.
- Quality status.
- Extraction status.
- Incident count.
- Start and completion timestamps.
- Error details, where available.

## FR-10: Evidence Inspection

Evidence must be traceable to its source article and extraction result.

The UI should display:

- Evidence category.
- Evidence text.
- Source article.
- Incident relationship.
- Relevant offsets, where available.

Evidence must not be presented as independently verified facts without supporting source context.

# 7. Processing Scenarios

## Scenario 1: New article

1. Article exists in the source collection.
2. No content record exists.
3. Fetch operation selects the article.
4. Publisher content is retrieved.
5. Readable content is extracted.
6. Fetch result is persisted.
7. The article becomes available for subsequent processing.

Expected result: `FETCHED`, or an appropriate failure status.

## Scenario 2: Successful fetch

1. Publisher responds successfully.
2. HTML is extracted.
3. Sufficient readable text is found.
4. Content is persisted.
5. Content hash is calculated.

Expected result: `FETCHED`.

## Scenario 3: Publisher HTTP error

1. Publisher returns an HTTP error.
2. Fetch service records the error.
3. HTTP status and error details are retained.
4. The article becomes eligible for retry when retry is enabled.

Expected result: `HTTP_ERROR`.

## Scenario 4: Network timeout

1. Publisher request times out.
2. Fetch service records the timeout.
3. Error code and message are retained.

Expected result: `FETCH_FAILED`.

## Scenario 5: Insufficient extracted text

1. HTML retrieval succeeds.
2. Text extraction returns less than the required minimum.
3. Extraction result is persisted without usable article text.

Expected result: `EXTRACTION_FAILED`.

## Scenario 6: Poor content quality

1. Article content exists.
2. Quality assessment runs.
3. Quality checks identify one or more problems.
4. Incident extraction is prevented.

Expected result: `QUALITY_REVIEW_REQUIRED`.

## Scenario 7: High-quality but irrelevant article

1. Article passes quality assessment.
2. Context analysis finds no configured supply-chain indicators.
3. Context result is retained.
4. Incident extraction may return no incidents.

Expected context result: `NOT_SUPPLY_CHAIN_RELEVANT`.

## Scenario 8: Potential supply-chain relevance

1. Article passes quality assessment.
2. Multiple supply-chain categories are identified.
3. At least one disruption category is identified.
4. Evidence snippets are retained.

Expected context result: `POTENTIAL_SUPPLY_CHAIN_RELEVANCE`.

This does not establish a confirmed disruption.

## Scenario 9: Insufficient context

1. Article contains some relevant indicators.
2. The evidence does not satisfy the potential-relevance threshold.
3. The system records the reason and evidence.

Expected result: `INSUFFICIENT_CONTEXT`.

## Scenario 10: No incident extracted

1. Article passes quality assessment.
2. Incident extraction executes.
3. No qualifying incidents are identified.
4. Extraction result is persisted.

Expected result: `NO_INCIDENTS_FOUND`.

## Scenario 11: Existing extraction run

1. An article has already been processed.
2. The same content fingerprint and pipeline/rule versions are supplied.
3. The existing extraction result is found.
4. The previous result is returned.

Expected result: `reused = true`.

## Scenario 12: Updated article content

1. Article content changes.
2. Content fingerprint changes.
3. The previous extraction run does not match the new fingerprint.
4. A new extraction run is permitted.

Expected result: New processing history.

## Scenario 13: Rule version changes

1. A quality, extraction, or pipeline version changes.
2. Existing run version identifiers no longer match.
3. A new extraction run is permitted.

Expected result: New version-specific processing history.

## Scenario 14: Concurrent extraction requests

1. Two requests attempt to process the same article.
2. Repository transaction locking serializes writers.
3. The second operation checks for an existing run.
4. Duplicate persistence is prevented.

Expected result: One effective extraction run for the same processing identity.

# 8. Data and Persistence

## Existing article content table

`gdelt_article_content`

Stores:

- Article ID.
- Fetch status.
- Final URL.
- HTTP status.
- Content type.
- Title.
- Extracted text.
- Content hash.
- Fetch timestamp.
- Extractor version.
- Error code.
- Error message.

## Existing context table

`gdelt_article_context`

Stores:

- Article ID.
- Context status.
- Supply-chain score.
- Disruption score.
- Evidence JSON.
- Reason.
- Rule version.
- Assessment timestamp.

## Existing extraction-run table

`supply_chain_incident_extraction_runs`

Stores:

- Run ID.
- Article ID.
- Content hash.
- Pipeline version.
- Quality version.
- Extraction version.
- Quality status.
- Extraction status.
- Incident count.
- Result JSON.
- Start timestamp.
- Completion timestamp.

## Proposed persistence enhancement

A dedicated article quality assessment record may be introduced if quality results need to be independently queried, filtered, reviewed, and tracked.

This must be evaluated against existing incident-run persistence to avoid unnecessary duplicate data.

# 9. API Inventory

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/gdelt/articles/content/summary` | Content processing summary |
| GET | `/api/gdelt/articles/{id}/content` | Article content detail |
| POST | `/api/gdelt/articles/fetch` | Fetch content batch |
| POST | `/api/gdelt/articles/analyze` | Context analysis batch |
| GET | `/api/gdelt/articles/context/summary` | Context summary |
| GET | `/api/gdelt/articles/context` | Context investigation results |
| POST | `/api/gdelt/incidents/extract` | Extract incidents for one article |
| GET | `/api/gdelt/incidents/runs` | Extraction history |
| GET | `/api/gdelt/incidents/summary` | Incident summary |
| GET | `/api/gdelt/incidents` | Incident listing |
| GET | `/api/gdelt/incidents/{id}` | Incident details |

Proposed API additions:

- Paginated article-content listing.
- Independent quality assessment listing, if required.
- Explicit context reprocessing.
- Extraction batch orchestration, if operationally required.

New endpoints must follow existing naming conventions and validation patterns.

# 10. Angular Implementation

Proposed workspace:

**Global Intelligence → Article Investigation**

Sections:

1. Processing Overview.
2. Content Explorer.
3. Quality Assessment.
4. Context Investigation.
5. Extraction History.

## Processing Overview

Display:

- Source article count.
- Pending fetch count.
- Fetch results by status.
- Quality results when available.
- Context results by status.
- Incident extraction results.

## Content Explorer

Display a searchable, paginated article list with:

- Article ID.
- Title.
- Source domain.
- Fetch status.
- HTTP status.
- Fetch date.
- Available actions.

Article detail should display extracted text and metadata.

## Quality Assessment

Display:

- Quality status.
- Word count.
- Quality flags.
- Title matching.
- Duplicate sentence ratio.
- Rule version.

## Context Investigation

Display:

- Context status.
- Supply-chain score.
- Disruption score.
- Evidence categories.
- Supporting snippets.
- Assessment reason.

## Extraction History

Display:

- Article ID.
- Extraction status.
- Quality status.
- Incident count.
- Pipeline version.
- Processing timestamp.
- Reuse status.

All batch actions must provide execution feedback and protect against duplicate submissions.

# 11. Non-Functional Requirements

## Performance

- Use pagination for article lists.
- Avoid loading full article text in table responses.
- Retrieve full content only when requested.
- Keep batch sizes within backend validation limits.
- Avoid unnecessary repeated database queries.

## Reliability

- Preserve existing transaction-safe persistence.
- Preserve idempotency.
- Record processing failures.
- Support controlled retries.
- Prevent duplicate incident creation.

## Traceability

- Retain article identifiers.
- Retain content fingerprints.
- Retain processing versions.
- Retain assessment reasons.
- Retain evidence snippets.
- Retain processing timestamps.

## Security

- Validate publisher URLs.
- Preserve existing URL safety checks.
- Avoid exposing unrestricted internal filesystem or database details.
- Validate all API parameters.
- Apply appropriate authorization to processing actions when authentication is introduced.

# 12. Known Gaps and Planned Improvements

| ID | Gap | Proposed action |
|---|---|---|
| GAP-01 | Quality service integration into initial fetching is not demonstrated | Preserve current pipeline integration; evaluate independent quality workflow |
| GAP-02 | Independent quality history is not demonstrated | Evaluate dedicated persistence |
| GAP-03 | Context analysis does not automatically reprocess existing assessments | Add controlled version-aware reprocessing |
| GAP-04 | Context listing lacks a true total count | Add count query |
| GAP-05 | Context listing performs duplicate retrieval | Retrieve once and reuse result |
| GAP-06 | No paginated content listing is demonstrated | Add listing endpoint |
| GAP-07 | Fetching is sequential | Evaluate bounded concurrency |
| GAP-08 | Context relevance is not an extraction prerequisite | Define explicit eligibility policy before changing behavior |

# 13. Acceptance Criteria

The feature is considered complete when:

- [ ] Source article counts match backend summaries.
- [ ] Fetch batches execute within configured limits.
- [ ] Fetch results are persisted correctly.
- [ ] Failed articles can be retried.
- [ ] Content details can be inspected.
- [ ] Quality results are available wherever the implemented workflow requires them.
- [ ] Context analysis results are displayed accurately.
- [ ] Evidence snippets are traceable to source articles.
- [ ] Context pagination uses a correct total count.
- [ ] Incident extraction respects content quality.
- [ ] Repeated extraction requests do not create duplicate runs for the same processing identity.
- [ ] Changed content can be processed again.
- [ ] Rule-version changes permit new extraction runs.
- [ ] Processing errors are visible and understandable.
- [ ] The UI does not report preliminary relevance as confirmed disruption.
- [ ] Existing dashboard and Global Intelligence functionality remain operational.

# 14. Testing Strategy

## Unit testing

Test:

- URL validation.
- HTML extraction.
- Content quality thresholds.
- Duplicate sentence detection.
- Boilerplate detection.
- Context classification.
- Exclusion rules.
- Content fingerprinting.
- Incident extraction.
- Idempotency.

## Integration testing

Test:

- Fetch API and repository.
- Content detail API.
- Context analysis and persistence.
- Incident pipeline and quality service.
- Extraction history.
- Concurrent extraction requests.
- Retry behavior.

## Frontend testing

Test:

- Loading states.
- Empty states.
- API error states.
- Batch submission.
- Duplicate submission protection.
- Pagination.
- Filters.
- Article detail.
- Evidence inspection.
- Extraction history.

# 15. Future AI Investigation Capabilities

The deterministic pipeline provides the initial foundation for AI-assisted investigation.

Future capabilities may include:

- Named entity extraction.
- Supplier and manufacturer identification.
- Commodity identification.
- Location and infrastructure identification.
- Disruption severity estimation.
- Impact duration estimation.
- Supply-chain dependency analysis.
- Cross-article evidence correlation.
- Contradictory evidence detection.
- Confidence scoring.
- Explainable investigation summaries.

AI-generated conclusions must retain source references and supporting evidence.

The AI layer must not replace deterministic validation, content-quality checks, or evidence persistence.

# 16. Implementation Roadmap

| Phase | Description | Priority |
|---|---|---|
| 1 | Finalize backend contracts and close critical API gaps | Critical |
| 2 | Implement article-content listing and investigation APIs | High |
| 3 | Finalize quality and context workflow integration decisions | Critical |
| 4 | Implement Angular models and services | High |
| 5 | Build Article Investigation workspace | High |
| 6 | Implement processing history and evidence exploration | High |
| 7 | Integration and regression testing | Critical |
| 8 | Prepare AI-assisted investigation extension | Future |

# 17. Architectural Principles

The implementation must follow these principles:

1. Reuse existing services before introducing new ones.
2. Keep content fetching, quality assessment, context analysis, and incident extraction as separate responsibilities.
3. Preserve source evidence and processing history.
4. Keep processing operations explicit and controlled.
5. Preserve idempotency and transaction safety.
6. Make rule and pipeline versions visible.
7. Never treat potential relevance as a confirmed disruption.
8. Keep the deterministic processing foundation independent of future AI services.
9. Introduce new database structures only when existing persistence cannot satisfy the requirement.
10. Test existing functionality after every backend change.

---

**End of Document**

**Document status:** Proposed technical specification. Existing implementation details are based on inspected backend source code; proposed enhancements and acceptance criteria are not claims of completed functionality.