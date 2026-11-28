import { CommonModule, DatePipe } from '@angular/common';
import { Component, Input } from '@angular/core';
import { RouterLink } from '@angular/router';

export type OperatorBriefState = 'loading' | 'ready' | 'attention' | 'unavailable';

@Component({
  selector: 'app-operator-brief',
  standalone: true,
  imports: [CommonModule, DatePipe, RouterLink],
  templateUrl: './operator-brief.html',
  styleUrl: './operator-brief.scss'
})
export class OperatorBrief {
  @Input() eyebrow = 'LIVE OPERATIONS';
  @Input() purpose = '';
  @Input() state: OperatorBriefState = 'ready';
  @Input() stateLabel = 'Live';
  @Input() stateDetail = '';
  @Input() nextAction = '';
  @Input() nextActionHint = '';
  @Input() actionLabel = '';
  @Input() actionRoute: string | readonly unknown[] | null = null;
  @Input() sourceLabel = 'Live API state';
  @Input() updatedAt: Date | string | null = null;
}
