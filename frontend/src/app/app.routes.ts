
import { Routes } from '@angular/router';

import { MainLayout } from './layout/main-layout/main-layout';
import { authGuard } from './core/guards/auth.guard';

export const routes: Routes = [
  {
    path: 'login',
    loadComponent: () =>
      import('./features/auth/login/login').then(m => m.Login)
  },
  {
    path: '',
    component: MainLayout,
    canActivate: [authGuard],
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
        path: 'settings/api-configuration',
        loadComponent: () =>
          import('./features/settings/api-configuration/api-configuration')
            .then(m => m.ApiConfiguration)
      },
      {
        path: 'intelligence',
        loadComponent: () =>
          import('./features/intelligence/intelligence').then(m => m.Intelligence)
      },
      {
        path: 'content-quality',
        loadComponent: () =>
          import('./features/content-quality/content-quality')
            .then(m => m.ContentQuality)
      },
      {
        path: 'risk-management',
        loadComponent: () =>
          import('./features/risk-management/risk-management')
            .then(m => m.RiskManagement)
      },
      {
        path: 'operations',
        loadComponent: () =>
          import('./features/operational-supply-chain/operational-supply-chain')
            .then(m => m.OperationalSupplyChain)
      },
      {
        path: 'research-copilot',
        loadComponent: () =>
          import('./features/research-copilot/research-copilot')
            .then(m => m.ResearchCopilot)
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
