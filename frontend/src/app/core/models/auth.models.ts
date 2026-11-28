export type UserRole = 'ADMIN' | 'ANALYST' | 'DOMAIN_EXPERT';

export interface PublicUser {
  user_id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
  user: PublicUser;
}
