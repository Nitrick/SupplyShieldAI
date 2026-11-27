$ErrorActionPreference = "Stop"
$project = "D:\SupplyShieldAI"
$frontend = Join-Path $project "frontend"
$app = Join-Path $frontend "src\app"
if (-not (Test-Path $frontend)) {
    throw "Frontend directory not found: $frontend"
}
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
function Write-ProjectFile {
    param(
        [string]$Path,
        [string]$Content
    )
    $directory = Split-Path $Path -Parent
    if (-not (Test-Path $directory)) {
        New-Item -ItemType Directory -Path $directory -Force | Out-Null
    }
    [System.IO.File]::WriteAllText($Path, $Content, $utf8NoBom)
    Write-Host "Created/updated: $Path" -ForegroundColor Green
}
function Backup-ProjectFile {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        throw "Required file not found: $Path"
    }
    $backup = "$Path.bak_6E3_$timestamp"
    Copy-Item $Path $backup -Force
    Write-Host "Backup: $backup" -ForegroundColor DarkGray
}
function Replace-ExactlyOnce {
    param(
        [string]$Content,
        [string]$Old,
        [string]$New,
        [string]$Description
    )
    $count = ([regex]::Matches(
        $Content,
        [regex]::Escape($Old)
    )).Count
    if ($count -ne 1) {
        throw ("{0}: expected exactly one insertion point; found {1}. No replacement performed." -f $Description, $count)
    }
    return $Content.Replace($Old, $New)
}
# ------------------------------------------------------------
# 1. Models
# ------------------------------------------------------------
$model = @'
export type GdeltQualityStatus =
  | 'ACCEPTABLE'
  | 'REVIEW_REQUIRED'
  | 'LOW_QUALITY_CONTENT';
export interface GdeltArticleQualityAssessment {
  article_id: number;
  title?: string | null;
  canonical_url?: string | null;
  source_domain?: string | null;
  fetch_status?: string | null;
  fetched_at?: string | null;
  content_hash: string;
  quality_version: string;
  quality_status: GdeltQualityStatus;
  assessed_at: string;
  reason?: string | null;
  word_count?: number | null;
  unique_word_ratio?: number | null;
  title_match_ratio?: number | null;
  title_matches?: string[];
  paywall_matches?: string[];
  quality_flags?: string[];
  boilerplate_matches?: string[];
  duplicate_sentence_ratio?: number | null;
  rule_version?: string | null;
}
export interface GdeltQualityListResponse {
  total: number;
  total_returned: number;
  limit: number;
  offset: number;
  assessments: GdeltArticleQualityAssessment[];
  filters: {
    quality_status: string | null;
    quality_version: string | null;
  };
  current_rule_version: string;
}
export interface GdeltArticleQualityDetailResponse {
  article_id: number;
  total_assessments: number;
  current_rule_version: string;
  latest_assessment: GdeltArticleQualityAssessment | null;
  assessments: GdeltArticleQualityAssessment[];
}
'@
Write-ProjectFile `
    (Join-Path $app "core\models\gdelt-content-quality.models.ts") `
    $model
# ------------------------------------------------------------
# 2. API service
# ------------------------------------------------------------
$service = @'
import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  GdeltArticleQualityDetailResponse,
  GdeltQualityListResponse
} from '../models/gdelt-content-quality.models';
@Injectable({
  providedIn: 'root'
})
export class GdeltContentQualityService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'http://127.0.0.1:8001/api/gdelt';
  getAssessments(
    limit: number,
    offset: number,
    qualityStatus: string,
    qualityVersion: string
  ): Observable<GdeltQualityListResponse> {
    let params = new HttpParams()
      .set('limit', limit)
      .set('offset', offset);
    if (qualityStatus) {
      params = params.set('quality_status', qualityStatus);
    }
    if (qualityVersion) {
      params = params.set('quality_version', qualityVersion);
    }
    return this.http.get<GdeltQualityListResponse>(
      `${this.baseUrl}/articles/quality`,
      { params }
    );
  }
  getArticleQuality(
    articleId: number
  ): Observable<GdeltArticleQualityDetailResponse> {
    return this.http.get<GdeltArticleQualityDetailResponse>(
      `${this.baseUrl}/articles/${articleId}/quality`
    );
  }
}
'@
Write-ProjectFile `
    (Join-Path $app "core\services\gdelt-content-quality.ts") `
    $service
# ------------------------------------------------------------
# 3. Feature component TypeScript
# ------------------------------------------------------------
$componentTs = @'
import { Component, computed, inject, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { GdeltContentQualityService } from '../../core/services/gdelt-content-quality';
import {
  GdeltArticleQualityAssessment,
  GdeltArticleQualityDetailResponse,
  GdeltQualityStatus
} from '../../core/models/gdelt-content-quality.models';
@Component({
  selector: 'app-content-quality',
  standalone: true,
  imports: [DatePipe, DecimalPipe],
  templateUrl: './content-quality.html',
  styleUrl: './content-quality.scss'
})
export class ContentQuality {
  private readonly service = inject(GdeltContentQualityService);
  readonly pageSize = 25;
  readonly assessments = signal<GdeltArticleQualityAssessment[]>([]);
  readonly total = signal(0);
  readonly totalReturned = signal(0);
  readonly currentRuleVersion = signal('');
  readonly loading = signal(false);
  readonly error = signal('');
  readonly qualityStatus = signal('');
  readonly qualityVersionInput = signal('');
  readonly currentPage = signal(0);
  readonly selectedArticleId = signal<number | null>(null);
  readonly detail = signal<GdeltArticleQualityDetailResponse | null>(null);
  readonly detailLoading = signal(false);
  readonly detailError = signal('');
  readonly pageCount = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.pageSize))
  );
  readonly pageNumber = computed(() => this.currentPage() + 1);
  readonly acceptableCount = computed(() =>
    this.assessments().filter(x => x.quality_status === 'ACCEPTABLE').length
  );
  readonly reviewCount = computed(() =>
    this.assessments().filter(x => x.quality_status === 'REVIEW_REQUIRED').length
  );
  readonly lowQualityCount = computed(() =>
    this.assessments().filter(x => x.quality_status === 'LOW_QUALITY_CONTENT').length
  );
  constructor() {
    this.loadAssessments();
  }
  loadAssessments(): void {
    this.loading.set(true);
    this.error.set('');
    const offset = this.currentPage() * this.pageSize;
    this.service.getAssessments(
      this.pageSize,
      offset,
      this.qualityStatus(),
      this.qualityVersionInput().trim()
    ).subscribe({
      next: response => {
        this.assessments.set(response.assessments ?? []);
        this.total.set(response.total ?? 0);
        this.totalReturned.set(response.total_returned ?? 0);
        this.currentRuleVersion.set(response.current_rule_version ?? '');
        this.loading.set(false);
        const selected = this.selectedArticleId();
        if (selected !== null &&
            !response.assessments.some(x => x.article_id === selected)) {
          this.closeDetail();
        }
      },
      error: err => {
        this.error.set(
          err?.error?.detail ??
          err?.message ??
          'Unable to load content quality assessments. Check that the backend is running.'
        );
        this.loading.set(false);
      }
    });
  }
  applyFilters(): void {
    this.currentPage.set(0);
    this.closeDetail();
    this.loadAssessments();
  }
  clearFilters(): void {
    this.qualityStatus.set('');
    this.qualityVersionInput.set('');
    this.currentPage.set(0);
    this.closeDetail();
    this.loadAssessments();
  }
  previousPage(): void {
    if (this.currentPage() <= 0 || this.loading()) {
      return;
    }
    this.currentPage.update(value => value - 1);
    this.closeDetail();
    this.loadAssessments();
  }
  nextPage(): void {
    if (this.currentPage() + 1 >= this.pageCount() || this.loading()) {
      return;
    }
    this.currentPage.update(value => value + 1);
    this.closeDetail();
    this.loadAssessments();
  }
  inspectArticle(articleId: number): void {
    this.selectedArticleId.set(articleId);
    this.detail.set(null);
    this.detailError.set('');
    this.detailLoading.set(true);
    this.service.getArticleQuality(articleId).subscribe({
      next: response => {
        if (this.selectedArticleId() !== articleId) {
          return;
        }
        this.detail.set(response);
        this.detailLoading.set(false);
      },
      error: err => {
        if (this.selectedArticleId() !== articleId) {
          return;
        }
        this.detailError.set(
          err?.error?.detail ??
          err?.message ??
          'Unable to load article quality history.'
        );
        this.detailLoading.set(false);
      }
    });
  }
  closeDetail(): void {
    this.selectedArticleId.set(null);
    this.detail.set(null);
    this.detailError.set('');
    this.detailLoading.set(false);
  }
  statusClass(status: GdeltQualityStatus | string): string {
    switch (status) {
      case 'ACCEPTABLE':
        return 'status-acceptable';
      case 'REVIEW_REQUIRED':
        return 'status-review';
      case 'LOW_QUALITY_CONTENT':
        return 'status-low';
      default:
        return 'status-neutral';
    }
  }
  formatRatio(value: number | null | undefined): string {
    return value == null ? '—' : `${(value * 100).toFixed(1)}%`;
  }
  openArticle(url: string | null | undefined): void {
    if (!url) {
      return;
    }
    window.open(url, '_blank', 'noopener,noreferrer');
  }
  trackAssessment(
    _index: number,
    item: GdeltArticleQualityAssessment
  ): number {
    return item.article_id;
  }
}
'@
$featureDir = Join-Path $app "features\content-quality"
Write-ProjectFile `
    (Join-Path $featureDir "content-quality.ts") `
    $componentTs
# ------------------------------------------------------------
# 4. Feature HTML
# ------------------------------------------------------------
$componentHtml = @'
<section class="quality-page">
  <header class="page-heading">
    <div>
      <div class="eyebrow">GLOBAL INTELLIGENCE / DATA QUALITY</div>
      <h1>Content Quality Workbench</h1>
      <p>
        Inspect persisted article-content quality assessments, understand
        review reasons, and trace the rules applied to each article.
      </p>
    </div>
    <div class="rule-version" [class.version-muted]="!currentRuleVersion()">
      <span class="version-dot"></span>
      Current rules
      <strong>{{ currentRuleVersion() || 'Unavailable' }}</strong>
    </div>
  </header>
  <section class="summary-grid">
    <article class="summary-card total-card">
      <span class="summary-label">Matching assessments</span>
      <strong>{{ total() | number }}</strong>
      <span class="summary-caption">Across the current filters</span>
    </article>
    <article class="summary-card">
      <span class="summary-label">Acceptable</span>
      <strong class="value-acceptable">{{ acceptableCount() }}</strong>
      <span class="summary-caption">On this page</span>
    </article>
    <article class="summary-card">
      <span class="summary-label">Review required</span>
      <strong class="value-review">{{ reviewCount() }}</strong>
      <span class="summary-caption">On this page</span>
    </article>
    <article class="summary-card">
      <span class="summary-label">Low quality</span>
      <strong class="value-low">{{ lowQualityCount() }}</strong>
      <span class="summary-caption">On this page</span>
    </article>
  </section>
  <section class="filter-panel">
    <div class="filter-heading">
      <div>
        <h2>Assessment records</h2>
        <p>Filter persisted results. No assessment is recalculated here.</p>
      </div>
      <button class="refresh-button" type="button"
              (click)="loadAssessments()" [disabled]="loading()">
        <span aria-hidden="true">↻</span> Refresh
      </button>
    </div>
    <div class="filter-controls">
      <label>
        <span>Quality status</span>
        <select [value]="qualityStatus()"
                (change)="qualityStatus.set($any($event.target).value)">
          <option value="">All statuses</option>
          <option value="ACCEPTABLE">Acceptable</option>
          <option value="REVIEW_REQUIRED">Review required</option>
          <option value="LOW_QUALITY_CONTENT">Low quality content</option>
        </select>
      </label>
      <label>
        <span>Rule version</span>
        <input type="text"
               placeholder="e.g. GDELT-CONTENT-QUALITY-1.2"
               [value]="qualityVersionInput()"
               (input)="qualityVersionInput.set($any($event.target).value)">
      </label>
      <div class="filter-actions">
        <button class="primary-button" type="button"
                (click)="applyFilters()" [disabled]="loading()">
          Apply filters
        </button>
        <button class="clear-button" type="button"
                (click)="clearFilters()" [disabled]="loading()">
          Clear
        </button>
      </div>
    </div>
  </section>
  @if (error()) {
    <div class="error-panel">
      <strong>Unable to load assessments</strong>
      <p>{{ error() }}</p>
      <button class="primary-button" type="button" (click)="loadAssessments()">
        Retry
      </button>
    </div>
  }
  <section class="results-panel">
    @if (loading()) {
      <div class="loading-state">
        <span class="loader"></span>
        Loading persisted quality assessments...
      </div>
    } @else if (!error() && assessments().length === 0) {
      <div class="empty-state">
        <div class="empty-icon">◎</div>
        <h3>No quality assessments found</h3>
        <p>
          No persisted assessment records match these filters.
          Try clearing the filters or check again later.
        </p>
      </div>
    } @else if (!error()) {
      <div class="table-meta">
        <span>
          Showing {{ totalReturned() }} records
          <span class="meta-separator">·</span>
          {{ total() }} matching records
        </span>
        <span>Page {{ pageNumber() }} of {{ pageCount() }}</span>
      </div>
      <div class="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Article</th>
              <th>Source</th>
              <th>Quality status</th>
              <th>Words</th>
              <th>Quality flags</th>
              <th>Rule version</th>
              <th>Assessed</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            @for (item of assessments(); track item.article_id) {
              <tr [class.selected-row]="selectedArticleId() === item.article_id">
                <td class="article-cell">
                  <strong>Article #{{ item.article_id }}</strong>
                  <span>{{ item.title || 'Title unavailable' }}</span>
                  @if (item.canonical_url) {
                    <button class="article-link" type="button"
                            (click)="openArticle(item.canonical_url)">
                      Open source article ↗
                    </button>
                  }
                </td>
                <td class="source-cell">
                  {{ item.source_domain || 'Unknown source' }}
                </td>
                <td>
                  <span class="status-pill" [class]="statusClass(item.quality_status)">
                    {{ item.quality_status.replaceAll('_', ' ') }}
                  </span>
                </td>
                <td class="numeric-cell">
                  {{ item.word_count ?? '—' }}
                </td>
                <td class="flags-cell">
                  @if (item.quality_flags?.length) {
                    @for (flag of item.quality_flags; track flag) {
                      <span class="flag-chip">{{ flag }}</span>
                    }
                  } @else {
                    <span class="muted">No flags</span>
                  }
                </td>
                <td class="version-cell">{{ item.quality_version }}</td>
                <td class="date-cell">
                  {{ item.assessed_at | date:'dd MMM yyyy, HH:mm' }}
                </td>
                <td>
                  <button class="inspect-button" type="button"
                          (click)="inspectArticle(item.article_id)">
                    Inspect
                  </button>
                </td>
              </tr>
            }
          </tbody>
        </table>
      </div>
      <footer class="pagination">
        <span>
          Page {{ pageNumber() }} of {{ pageCount() }}
        </span>
        <div>
          <button type="button" class="page-button"
                  (click)="previousPage()"
                  [disabled]="currentPage() === 0 || loading()">
            Previous
          </button>
          <button type="button" class="page-button"
                  (click)="nextPage()"
                  [disabled]="currentPage() + 1 >= pageCount() || loading()">
            Next
          </button>
        </div>
      </footer>
    }
  </section>
  @if (selectedArticleId() !== null) {
    <section class="detail-panel">
      <header class="detail-heading">
        <div>
          <div class="eyebrow">ARTICLE QUALITY INSPECTION</div>
          <h2>Article #{{ selectedArticleId() }}</h2>
          <p>Persisted assessment details and rule history</p>
        </div>
        <button class="close-button" type="button" (click)="closeDetail()">
          Close ×
        </button>
      </header>
      @if (detailLoading()) {
        <div class="loading-state">
          <span class="loader"></span>
          Loading assessment history...
        </div>
      } @else if (detailError()) {
        <div class="error-panel">
          <p>{{ detailError() }}</p>
          <button class="primary-button" type="button"
                  (click)="inspectArticle(selectedArticleId()!)">
            Retry
          </button>
        </div>
      } @else if (detail(); as articleDetail) {
        @if (articleDetail.latest_assessment; as latest) {
          <div class="detail-status-row">
            <span class="status-pill" [class]="statusClass(latest.quality_status)">
              {{ latest.quality_status.replaceAll('_', ' ') }}
            </span>
            <span class="detail-version">{{ latest.quality_version }}</span>
            <span class="muted">
              {{ articleDetail.total_assessments }} persisted assessment(s)
            </span>
          </div>
          <div class="metric-grid">
            <article class="metric-card">
              <span>Word count</span>
              <strong>{{ latest.word_count ?? '—' }}</strong>
            </article>
            <article class="metric-card">
              <span>Unique word ratio</span>
              <strong>{{ formatRatio(latest.unique_word_ratio) }}</strong>
            </article>
            <article class="metric-card">
              <span>Title match ratio</span>
              <strong>{{ formatRatio(latest.title_match_ratio) }}</strong>
            </article>
            <article class="metric-card">
              <span>Duplicate sentence ratio</span>
              <strong>{{ formatRatio(latest.duplicate_sentence_ratio) }}</strong>
            </article>
          </div>
          <div class="reason-panel">
            <h3>Assessment explanation</h3>
            <p>{{ latest.reason || 'No explanation was persisted.' }}</p>
            <div class="detail-meta">
              <span>Assessed: {{ latest.assessed_at | date:'dd MMM yyyy, HH:mm:ss' }}</span>
              <span>Rule: {{ latest.rule_version || latest.quality_version }}</span>
            </div>
          </div>
          <div class="detail-columns">
            <article class="detail-card">
              <h3>Quality flags</h3>
              @if (latest.quality_flags?.length) {
                <ul>
                  @for (flag of latest.quality_flags; track flag) {
                    <li>{{ flag }}</li>
                  }
                </ul>
              } @else {
                <p class="muted">No quality flags recorded.</p>
              }
            </article>
            <article class="detail-card">
              <h3>Title matches</h3>
              @if (latest.title_matches?.length) {
                <div class="tag-list">
                  @for (value of latest.title_matches; track value) {
                    <span>{{ value }}</span>
                  }
                </div>
              } @else {
                <p class="muted">No title matches recorded.</p>
              }
            </article>
            <article class="detail-card">
              <h3>Paywall matches</h3>
              @if (latest.paywall_matches?.length) {
                <ul>
                  @for (value of latest.paywall_matches; track value) {
                    <li>{{ value }}</li>
                  }
                </ul>
              } @else {
                <p class="muted">No paywall matches recorded.</p>
              }
            </article>
            <article class="detail-card">
              <h3>Boilerplate matches</h3>
              @if (latest.boilerplate_matches?.length) {
                <ul>
                  @for (value of latest.boilerplate_matches; track value) {
                    <li>{{ value }}</li>
                  }
                </ul>
              } @else {
                <p class="muted">No boilerplate matches recorded.</p>
              }
            </article>
          </div>
          <div class="hash-panel">
            <span>Content fingerprint</span>
            <code>{{ latest.content_hash }}</code>
          </div>
        } @else {
          <div class="empty-state compact">
            <h3>No persisted quality assessment</h3>
            <p>This article does not currently have a saved assessment.</p>
          </div>
        }
        @if (articleDetail.assessments.length > 0) {
          <section class="history-section">
            <h3>Assessment history</h3>
            <div class="history-list">
              @for (entry of articleDetail.assessments; track entry.content_hash + entry.quality_version) {
                <article class="history-item">
                  <div>
                    <strong>{{ entry.quality_version }}</strong>
                    <span>{{ entry.assessed_at | date:'dd MMM yyyy, HH:mm:ss' }}</span>
                  </div>
                  <span class="status-pill" [class]="statusClass(entry.quality_status)">
                    {{ entry.quality_status.replaceAll('_', ' ') }}
                  </span>
                </article>
              }
            </div>
          </section>
        }
      }
    </section>
  }
  <aside class="quality-disclaimer">
    <strong>Important distinction</strong>
    <p>
      Content quality measures extraction integrity and article-text quality.
      It does not indicate supply-chain relevance, incident validity,
      supplier exposure, or operational impact. Those are separate assessment stages.
    </p>
  </aside>
</section>
'@
Write-ProjectFile `
    (Join-Path $featureDir "content-quality.html") `
    $componentHtml
# ------------------------------------------------------------
# 5. Feature SCSS
# ------------------------------------------------------------
$componentScss = @'
:host{display:block;color:#17243a}
.quality-page{max-width:1600px;margin:0 auto;padding:26px 30px 38px}
.page-heading,.filter-heading,.detail-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:20px}
.eyebrow{font-size:9px;font-weight:800;letter-spacing:1.4px;color:#71819a}
.page-heading h1{font-size:25px;letter-spacing:-.7px;margin:8px 0}
.page-heading p,.filter-heading p,.detail-heading p{font-size:12px;color:#748197;margin:0;line-height:1.6}
.rule-version{display:flex;align-items:center;gap:8px;padding:10px 13px;border:1px solid #dfe6ef;border-radius:9px;background:#fff;font-size:10px;color:#697991;white-space:nowrap}
.rule-version strong{color:#263b59}
.version-dot{width:7px;height:7px;border-radius:50%;background:#22a879}
.version-muted .version-dot{background:#9aa7b8}
.summary-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px;margin:25px 0 20px}
.summary-card,.filter-panel,.results-panel,.detail-panel{background:#fff;border:1px solid #e5eaf1;border-radius:11px}
.summary-card{padding:17px 18px}
.summary-label,.summary-caption{display:block;color:#77859a;font-size:10px}
.summary-card>strong{display:block;font-size:25px;line-height:1.5;color:#263a57}
.summary-caption{font-size:9px}
.value-acceptable{color:#16845e!important}.value-review{color:#b7791f!important}.value-low{color:#bd4c4c!important}
.filter-panel{padding:19px 20px;margin-bottom:16px}
.filter-heading h2,.detail-heading h2{font-size:15px;margin:0 0 5px;color:#243650}
.refresh-button,.clear-button,.close-button,.page-button{background:#fff;border:1px solid #dce3ec;color:#50627c;border-radius:7px;padding:8px 12px;font-size:10px;cursor:pointer}
.refresh-button:disabled,.page-button:disabled{opacity:.45;cursor:not-allowed}
.filter-controls{display:grid;grid-template-columns:minmax(180px,.8fr) minmax(220px,1.3fr) auto;align-items:end;gap:13px;margin-top:18px}
.filter-controls label{display:flex;flex-direction:column;gap:7px}
.filter-controls label>span{font-size:10px;font-weight:700;color:#65758c}
.filter-controls select,.filter-controls input{height:36px;border:1px solid #dce3ec;border-radius:7px;padding:0 10px;color:#33445d;background:#fff;font:inherit;font-size:11px;min-width:0}
.filter-actions{display:flex;gap:8px}
.primary-button{border:0;border-radius:7px;background:#315efb;color:#fff;padding:10px 15px;font-size:10px;font-weight:700;cursor:pointer}
.primary-button:disabled{opacity:.5;cursor:not-allowed}
.clear-button{height:36px}
.results-panel{overflow:hidden}
.table-meta{display:flex;justify-content:space-between;padding:13px 17px;color:#718097;font-size:10px;border-bottom:1px solid #edf0f5}
.meta-separator{padding:0 5px;color:#bdc6d2}
.table-scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;min-width:1050px}
th{text-align:left;background:#f8fafd;color:#738198;font-size:9px;text-transform:uppercase;letter-spacing:.6px;padding:12px 13px;white-space:nowrap}
td{padding:13px;border-top:1px solid #edf0f5;font-size:10px;color:#52637b;vertical-align:middle}
tbody tr:hover,tbody tr.selected-row{background:#f7f9ff}
.article-cell{min-width:230px;max-width:310px}
.article-cell strong,.article-cell>span{display:block}
.article-cell strong{color:#283b57;font-size:10px;margin-bottom:5px}
.article-cell>span{line-height:1.5;color:#65758c}
.article-link{border:0;padding:5px 0 0;background:none;color:#315efb;font-size:9px;cursor:pointer}
.source-cell{max-width:150px;overflow-wrap:anywhere}
.numeric-cell{font-variant-numeric:tabular-nums}
.status-pill{display:inline-block;border-radius:20px;padding:5px 8px;font-size:8px;font-weight:800;white-space:nowrap}
.status-acceptable{background:#e6f6ef;color:#16845e}
.status-review{background:#fff3df;color:#a76c16}
.status-low{background:#fdeaea;color:#b33e43}
.status-neutral{background:#eef1f5;color:#68778c}
.flags-cell{min-width:140px;max-width:210px}
.flag-chip{display:inline-block;background:#f0f3f8;color:#5c6c83;padding:4px 6px;border-radius:4px;font-size:8px;margin:2px;overflow-wrap:anywhere}
.muted{color:#9aa5b4;font-size:10px}
.version-cell{white-space:nowrap;font-size:9px}
.date-cell{white-space:nowrap;font-size:9px}
.inspect-button{border:1px solid #d6e0f4;border-radius:6px;background:#f5f8ff;color:#3157c5;padding:7px 10px;font-size:9px;font-weight:700;cursor:pointer}
.pagination{display:flex;align-items:center;justify-content:space-between;padding:13px 17px;border-top:1px solid #edf0f5;color:#748197;font-size:10px}
.pagination>div{display:flex;gap:7px}
.loading-state,.empty-state{text-align:center;padding:48px 20px;color:#75839a;font-size:11px}
.loader{display:inline-block;width:15px;height:15px;border:2px solid #dce5f6;border-top-color:#315efb;border-radius:50%;vertical-align:middle;margin-right:8px;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.empty-icon{font-size:28px;color:#a8b6c9}
.empty-state h3{font-size:13px;color:#354760;margin:10px 0 6px}
.empty-state p{font-size:10px;line-height:1.6;margin:0}
.empty-state.compact{padding:22px}
.error-panel{padding:16px;margin:12px 0;border:1px solid #f1d0d0;border-radius:9px;background:#fff8f8;color:#9c4141;font-size:11px}
.error-panel p{line-height:1.5}
.detail-panel{margin-top:18px;padding:21px}
.detail-heading{align-items:center;padding-bottom:17px;border-bottom:1px solid #edf0f5}
.detail-heading h2{font-size:17px;margin-top:7px}
.close-button{font-size:11px}
.detail-status-row{display:flex;align-items:center;gap:11px;flex-wrap:wrap;margin:17px 0}
.detail-version{font-size:10px;font-weight:700;color:#50627c}
.metric-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.metric-card{padding:14px;border:1px solid #e8edf3;border-radius:8px;background:#fafbfd}
.metric-card span,.metric-card strong{display:block}
.metric-card span{font-size:9px;color:#8290a3}
.metric-card strong{font-size:19px;color:#2d405d;margin-top:7px}
.reason-panel,.detail-card,.hash-panel{border:1px solid #e8edf3;border-radius:8px;padding:14px;margin-top:13px}
.reason-panel h3,.detail-card h3,.history-section h3{font-size:11px;color:#354760;margin:0 0 9px}
.reason-panel>p{font-size:11px;color:#61718a;line-height:1.6;margin:0}
.detail-meta{display:flex;flex-wrap:wrap;gap:18px;margin-top:12px;color:#8793a4;font-size:9px}
.detail-columns{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.detail-card ul{padding-left:17px;margin:0;color:#64748b;font-size:10px;line-height:1.8;overflow-wrap:anywhere}
.detail-card>p{font-size:10px}
.tag-list{display:flex;gap:6px;flex-wrap:wrap}
.tag-list span{padding:5px 7px;border-radius:5px;background:#eff3fa;color:#53647e;font-size:9px}
.hash-panel span,.hash-panel code{display:block}
.hash-panel span{font-size:9px;color:#8390a2;margin-bottom:7px}
.hash-panel code{font-size:9px;overflow-wrap:anywhere;color:#566982}
.history-section{margin-top:19px}
.history-list{border:1px solid #e8edf3;border-radius:8px;overflow:hidden}
.history-item{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 13px;border-bottom:1px solid #edf0f5}
.history-item:last-child{border-bottom:0}
.history-item strong,.history-item div span{display:block}
.history-item strong{font-size:10px;color:#40536e}
.history-item div span{font-size:9px;color:#8995a5;margin-top:4px}
.quality-disclaimer{margin-top:17px;padding:14px 16px;border:1px solid #e4eaf2;border-radius:9px;background:#f8fafd}
.quality-disclaimer strong{font-size:10px;color:#455872}
.quality-disclaimer p{font-size:10px;color:#78869a;line-height:1.6;margin:5px 0 0}
@media(max-width:1000px){.summary-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.filter-controls{grid-template-columns:1fr 1fr}.filter-actions{grid-column:1/-1}}
@media(max-width:650px){.quality-page{padding:18px 13px 28px}.page-heading,.filter-heading{flex-direction:column}.rule-version{align-self:flex-start}.summary-grid{gap:8px}.summary-card{padding:13px}.summary-card>strong{font-size:21px}.filter-controls{grid-template-columns:1fr}.filter-actions{grid-column:auto}.metric-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.detail-columns{grid-template-columns:1fr}.detail-panel{padding:14px}.detail-meta{flex-direction:column;gap:5px}}
'@
Write-ProjectFile `
    (Join-Path $featureDir "content-quality.scss") `
    $componentScss
# ------------------------------------------------------------
# 6. Add lazy route
# ------------------------------------------------------------
$routePath = Join-Path $app "app.routes.ts"
Backup-ProjectFile $routePath
$routeContent = Get-Content $routePath -Raw
$routeAnchor = @'
      {
        path: 'risk-management',
'@
$routeInsertion = @'
      {
        path: 'content-quality',
        loadComponent: () =>
          import('./features/content-quality/content-quality').then(m => m.ContentQuality)
      },
      {
        path: 'risk-management',
'@
$routeContent = Replace-ExactlyOnce `
    $routeContent `
    $routeAnchor `
    $routeInsertion `
    "App route insertion"
[System.IO.File]::WriteAllText($routePath, $routeContent, $utf8NoBom)
# ------------------------------------------------------------
# 7. Add sidebar navigation item
# ------------------------------------------------------------
$sidebarPath = Join-Path $app "layout\sidebar\sidebar.html"
Backup-ProjectFile $sidebarPath
$sidebarContent = Get-Content $sidebarPath -Raw
$sidebarAnchor = @'
      <span>Global Intelligence</span>
    </a>
    <a routerLink="/risk-management"
'@
$sidebarInsertion = @'
      <span>Global Intelligence</span>
    </a>
    <a routerLink="/content-quality" routerLinkActive="active"
       (click)="navigate.emit()">
      <svg viewBox="0 0 24 24">
        <path d="M4 4H20V20H4Z"/>
        <path d="M8 8H16M8 12H16M8 16H13"/>
        <path d="M17 15L19 17L22 13"/>
      </svg>
      <span>Content Quality</span>
    </a>
    <a routerLink="/risk-management"
'@
$sidebarContent = Replace-ExactlyOnce `
    $sidebarContent `
    $sidebarAnchor `
    $sidebarInsertion `
    "Sidebar navigation insertion"
[System.IO.File]::WriteAllText($sidebarPath, $sidebarContent, $utf8NoBom)
# ------------------------------------------------------------
# 8. Build
# ------------------------------------------------------------
Write-Host "`n========== PHASE 6E.3 FILES CREATED ==========" -ForegroundColor Cyan
$createdFiles = @(
    (Join-Path $app "core\models\gdelt-content-quality.models.ts"),
    (Join-Path $app "core\services\gdelt-content-quality.ts"),
    (Join-Path $featureDir "content-quality.ts"),
    (Join-Path $featureDir "content-quality.html"),
    (Join-Path $featureDir "content-quality.scss"),
    $routePath,
    $sidebarPath
)
$createdFiles | ForEach-Object {
    Write-Host $_ -ForegroundColor Gray
}
Write-Host "`n========== ANGULAR PRODUCTION BUILD ==========" -ForegroundColor Cyan
Push-Location $frontend
try {
    npm run build
    $buildExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}
if ($buildExitCode -ne 0) {
    Write-Host "`nAngular build failed. Backups are available with suffix .bak_6E3_$timestamp" -ForegroundColor Red
    exit $buildExitCode
}
Write-Host "`nPHASE 6E.3 ANGULAR BUILD PASSED." -ForegroundColor Green
Write-Host "No backend endpoints or database records were modified." -ForegroundColor Green
