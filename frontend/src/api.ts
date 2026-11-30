export const API = 'http://127.0.0.1:8000';

export interface WorkExperience { role: string; company: string; location: string; start_date: string; end_date: string; description: string; bullets: string[] }
export interface Project { name: string; description: string; tech: string[]; link: string }
export interface Hackathon { name: string; project: string; award: string; date: string }
export interface Profile {
  full_name: string; email: string; phone: string; location: string; university: string; degree: string; major: string; gpa: string; graduation_date: string;
  skills_technical: string[]; skills_soft: string[]; work_experience: WorkExperience[]; projects: Project[]; hackathons: Hackathon[];
  awards: string[]; certifications: string[]; coursework: string[]; github: string; linkedin: string; portfolio: string;
  career_interests: string[]; preferred_locations: string[]; work_type_preference: string; preferred_industries: string[];
  graduation_eligibility: string; internship_seasons: string[]; confirmed: boolean;
}
export interface CompanyPreferences { dream_companies: string[]; interest_companies: string[]; excluded_companies: string[]; allow_recommendations: boolean }
export interface Goals { daily_goal: number; weekly_goal: number; min_compatibility: number; discovery_frequency_min: number; agent_enabled: number | boolean; notifications_enabled?: boolean }
export interface RankingDetails {
  score?: number; breakdown?: Record<string, number>; matching_qualifications?: string[]; missing_qualifications?: string[];
  relevant_projects?: { name: string; description: string }[]; warnings?: string[]; company_status?: 'Dream' | 'Interest' | 'Excluded' | 'Other'; explanation?: string;
}
export interface Internship {
  id: number; source_id: string; source: string; company: string; title: string; location: string; description: string; url: string;
  skills_required: string[] | string; discovered_at: string; status: string; compatibility_score: number; ranking_details: RankingDetails;
}
export interface Activity { action: string; details: string; timestamp: string }
export interface AgentStatus { enabled: boolean; status: string; last_search: string | null; next_search: string | null; total_discovered: number; new_matches: number; is_demo_data: boolean; recent_activity: Activity[] }
export interface Application { id: number; internship_id: number; company: string; position: string; compatibility_score: number; tailored_resume_url: string | null; application_answers: Record<string, string>; status: string; applied_at: string | null; notes: string; created_at: string }
export interface DashboardStats {
  profile: Partial<Profile>; goals: Goals;
  applications: { total: number; today: number; this_week: number; daily_goal: number; weekly_goal: number; daily_progress: number; weekly_progress: number; streak_days: number; in_progress: number; completed: number };
  internships: { total: number; new_matches: number; avg_compatibility: number; dream_company_matches: number; top_matches: Internship[] };
  activity: Activity[]; agent: { status: string; last_search: string | null; next_search: string | null };
}
export interface ResumeSections { header?: Record<string, unknown>; education?: unknown[]; experience?: unknown[]; projects?: unknown[]; skills?: unknown[]; awards?: unknown[]; [key: string]: unknown }
export interface TailoredResume { status: string; resume_id: string; template: string; template_reason: string; sections: ResumeSections; changes: { type: string; detail: string }[]; keywords_added: string[]; source: string; pdf_url: string }
export interface ResumeTemplate { id: string; name: string; description: string; best_for: string[] }

export const emptyProfile: Profile = {
  full_name: '', email: '', phone: '', location: '', university: '', degree: '', major: '', gpa: '', graduation_date: '', skills_technical: [], skills_soft: [],
  work_experience: [], projects: [], hackathons: [], awards: [], certifications: [], coursework: [], github: '', linkedin: '', portfolio: '',
  career_interests: [], preferred_locations: [], work_type_preference: '', preferred_industries: [], graduation_eligibility: '', internship_seasons: [], confirmed: false,
};
export const defaultCompanies: CompanyPreferences = { dream_companies: [], interest_companies: [], excluded_companies: [], allow_recommendations: true };
export const defaultGoals: Goals = { daily_goal: 5, weekly_goal: 25, min_compatibility: 60, discovery_frequency_min: 30, agent_enabled: 1, notifications_enabled: true };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, { ...init, headers: { 'Content-Type': 'application/json', ...init?.headers } });
  const text = await response.text();
  let data: unknown = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!response.ok) {
    const detail = typeof data === 'object' && data && 'detail' in data ? String(data.detail) : text || `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data as T;
}
const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export const getProfile = () => request<Partial<Profile>>('/api/profile');
export const putProfile = (profile: Profile) => request<{ status: string }>('/api/profile', json('PUT', profile));
export const getDemoProfile = () => request<Profile>('/api/demo/profile');
export const getCompanyPreferences = () => request<CompanyPreferences>('/api/preferences/companies');
export const putCompanyPreferences = (value: CompanyPreferences) => request<{ status: string }>('/api/preferences/companies', json('PUT', value));
export const getGoals = () => request<Goals>('/api/goals');
export const putGoals = (goals: Goals) => request<{ status: string }>('/api/goals', json('PUT', goals));
export const dismissInternship = (id: number) => request<{ status: string }>(`/api/internships/${id}`, json('PATCH', { status: 'dismissed' }));
export const getInternships = () => request<Internship[]>('/api/internships?status=all&limit=50');
export const triggerDiscovery = () => request<{ status: string; internships_found: number; is_demo_data: boolean }>('/api/discover/trigger', json('POST'));
export const rankInternships = () => request<{ status: string; ranked: number }>('/api/rank', json('POST'));
export const getAgentStatus = () => request<AgentStatus>('/api/agent/status');
export const toggleAgent = (enabled: boolean) => request<{ status: string; enabled: boolean }>('/api/agent/toggle', json('POST', { enabled }));
export const getApplications = () => request<Application[]>('/api/applications');
export const createApplication = (internship: Internship, status: string) => request<{ id: number; status: string }>('/api/applications', json('POST', { internship_id: internship.id, company: internship.company, position: internship.title, compatibility_score: internship.compatibility_score, status }));
export const updateApplication = (id: number, patch: Partial<Pick<Application, 'status' | 'notes' | 'tailored_resume_url' | 'application_answers' | 'compatibility_score'>>) => request<{ status: string }>(`/api/applications/${id}`, json('PATCH', patch));
export const getDashboardStats = () => request<DashboardStats>('/api/dashboard/stats');
export const tailorResume = (profile: Profile, internship: Internship, template: string) => request<TailoredResume>('/api/resume/tailor', json('POST', { profile, internship: { id: internship.id, company: internship.company, title: internship.title, description: internship.description, skills_required: internship.skills_required, location: internship.location }, template }));
export const getResumeTemplates = () => request<{ templates: ResumeTemplate[] }>('/api/resume/templates');
export const answerAI = (question: string, internship: Internship, profile: Profile) => request<{ answer: string; source: string }>('/api/ai/answer', json('POST', { question, job_description: internship.description, profile }));
