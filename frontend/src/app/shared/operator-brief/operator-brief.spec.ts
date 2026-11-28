import { provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { OperatorBrief } from './operator-brief';

describe('OperatorBrief', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [OperatorBrief],
      providers: [provideRouter([])]
    }).compileComponents();
  });

  it('renders the purpose, live state, and next action', () => {
    const fixture = TestBed.createComponent(OperatorBrief);
    fixture.componentRef.setInput('purpose', 'Review current exposure.');
    fixture.componentRef.setInput('stateLabel', 'Action required');
    fixture.componentRef.setInput('stateDetail', 'Two risks need review.');
    fixture.componentRef.setInput('nextAction', 'Open risk management');
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Review current exposure.');
    expect(text).toContain('Action required');
    expect(text).toContain('Two risks need review.');
    expect(text).toContain('Open risk management');
  });

  it('marks unavailable state separately from a ready state', () => {
    const fixture = TestBed.createComponent(OperatorBrief);
    fixture.componentRef.setInput('state', 'unavailable');
    fixture.componentRef.setInput('stateLabel', 'Unavailable');
    fixture.detectChanges();

    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('.operator-brief--unavailable')).toBeTruthy();
    expect(element.textContent).toContain('Live API state');
  });
});
