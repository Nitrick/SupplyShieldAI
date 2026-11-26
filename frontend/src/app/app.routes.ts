
import { Routes } from '@angular/router';

import { MainLayout } from './layout/main-layout/main-layout';

export const routes: Routes = [
  {
    path: '',
    component: MainLayout,
    children: [
      {
        path: '',
        redirectTo: 'dashboard',
        pathMatch: 'full'
      },
      {
        path: 'dashboard',
        loadComponent: () =>
          import('./features/dashboard/dashboard').then(m => m.Dashboard)
      },
      {
        path: 'intelligence',
        loadComponent: () =>
          import('./features/intelligence/intelligence').then(m => m.Intelligence)
      },
      {
        path: 'content-quality',
        loadComponent: () =>
          import('./features/content-quality/content-quality').then(m => m.ContentQuality)
      },
      {
        path: 'risk-management',
        loadComponent: () =>
          import('./features/risk-management/risk-management').then(m => m.RiskManagement)
      },
      {
        path: 'documents',
        loadComponent: () =>
          import('./features/documents/documents').then(m => m.Documents)
      },
      {
        path: 'supplier-intelligence',
        loadComponent: () =>
          import('./features/supplier-intelligence/supplier-intelligence')
            .then(m => m.SupplierIntelligence)
      },
      {
        path: 'recovery-planning',
        loadComponent: () =>
          import('./features/recovery-planning/recovery-planning')
            .then(m => m.RecoveryPlanning)
      },
      {
        path: 'agentic-control-centre',
        loadComponent: () =>
          import('./features/agentic-control-centre/agentic-control-centre')
            .then(m => m.AgenticControlCentre)
      }
    ]
  },
  {
    path: '**',
    redirectTo: 'dashboard'
  }
];
