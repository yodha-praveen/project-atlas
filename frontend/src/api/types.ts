import type { components } from "./schema";

type Schemas = components["schemas"];

export type TokenResponse = Schemas["TokenResponse"];
export type UserResponse = Schemas["UserResponse"] & {
  is_admin?: boolean;
  is_verified?: boolean;
};

export interface UserUpdate {
  full_name: string;
}

export interface MessageResponse {
  detail: string;
}
export type UserCreate = Schemas["UserCreate"];
export type UserLogin = Schemas["UserLogin"];
export interface GitHubRepoSummary {
  name: string;
  url: string;
  description?: string | null;
  language?: string | null;
  stars: number;
}

export interface ProofOfWorkSummary {
  synced_at: string;
  repo_count: number;
  top_repos: GitHubRepoSummary[];
}

export type ProfileResponse = Schemas["ProfileResponse"] & {
  resume_filename?: string | null;
  resume_updated_at?: string | null;
  github_username?: string | null;
  portfolio_url?: string | null;
  verified_skills?: string[];
  proof_of_work_summary?: ProofOfWorkSummary | null;
  public_slug?: string | null;
  is_public?: boolean;
};
export type ProfileUpdate = Schemas["ProfileUpdate"] & {
  portfolio_url?: string | null;
  public_slug?: string | null;
  is_public?: boolean;
};

export interface PublicProfileResponse {
  full_name: string;
  headline: string | null;
  education: string | null;
  graduation_year: number | null;
  location: string | null;
  target_roles: string[];
  skills: string[];
  verified_skills: string[];
  github_username: string | null;
  portfolio_url: string | null;
  proof_of_work_summary: ProofOfWorkSummary | null;
  public_slug: string;
}

export interface ResumeSuggestedProfile {
  headline: string | null;
  target_roles: string[];
  skills: string[];
  location: string | null;
  education: string | null;
  graduation_year: number | null;
}

export interface ResumeUploadResponse {
  resume_filename: string;
  resume_updated_at: string;
  extracted_chars: number;
  suggested_profile: ResumeSuggestedProfile | null;
  ai_warning: string | null;
  profile?: ProfileResponse | null;
}

export interface ResumeExperienceItem {
  role: string;
  company: string;
  duration: string;
  bullets: string[];
}

export interface ResumeProjectItem {
  name: string;
  tech_stack: string;
  bullets: string[];
}

export interface ResumeEducationItem {
  degree: string;
  institution: string;
  year: string;
  details: string;
}

export interface ResumeSkillGroup {
  category: string;
  items: string[];
}

export interface TailoredResumeDraft {
  phone?: string | null;
  links: string[];
  professional_summary: string;
  education_entries: ResumeEducationItem[];
  experience: ResumeExperienceItem[];
  projects: ResumeProjectItem[];
  skills_grouped: ResumeSkillGroup[];
  achievements: string[];
}

export interface TailorContent {
  tailored_bullets: string[];
  keywords_to_highlight: string[];
  gap_keywords_not_on_resume?: string[];
  outreach_note: string;
  resume_draft?: TailoredResumeDraft | null;
}

export interface TailorResponse {
  opportunity_id: number;
  cached: boolean;
  created_at: string;
  tailoring: TailorContent;
}

export type QuestionDifficulty = "easy" | "medium" | "advanced";

export interface InterviewQuestion {
  question: string;
  category: string;
  difficulty?: QuestionDifficulty;
  what_interviewer_looks_for: string;
}

export interface PrepRoadmapStep {
  topic: string;
  timeframe?: string;
  action: string;
  deliverable?: string;
}

export interface InterviewPrepContent {
  focus_areas: string[];
  questions: InterviewQuestion[];
  gap_closing_plan: PrepRoadmapStep[];
}

export interface InterviewPrepResponse {
  opportunity_id: number;
  cached: boolean;
  created_at: string;
  prep: InterviewPrepContent;
}

export interface InterviewAnswerGrade {
  score: number;
  verdict: string;
  strengths: string[];
  missed_points: string[];
  improved_sample_answer: string;
}

export interface EligibilityCheck {
  label: string;
  status: "pass" | "caution" | "fail";
  detail: string;
}

export interface EligibilityResponse {
  opportunity_id: number;
  status: "eligible" | "caution" | "unlikely";
  checks: EligibilityCheck[];
}

export interface PostingPulseResponse {
  opportunity_id: number;
  status: "active_hiring" | "steady" | "aging" | "ghost_risk" | "closed";
  label: string;
  detail: string;
  age_days: number | null;
  company_open_roles: number;
  company_recent_30d: number;
  company_closed_30d: number;
}
export type OpportunityResponse = Schemas["OpportunityResponse"];
export type StartupResponse = Schemas["StartupResponse"];
export type SavedOpportunityResponse = Schemas["SavedOpportunityResponse"];
export type ApplicationResponse = Schemas["ApplicationResponse"] & {
  referral_contact?: string | null;
  next_step?: string | null;
};
export type ApplicationCreate = Schemas["ApplicationCreate"] & {
  referral_contact?: string | null;
  next_step?: string | null;
};
export type ApplicationUpdate = Schemas["ApplicationUpdate"] & {
  referral_contact?: string | null;
  next_step?: string | null;
};
export type ApplicationStatus = ApplicationResponse["status"];
export type RecommendationResponse = Schemas["RecommendationResponse"];
export interface MicroProjectBlueprint {
  title: string;
  estimated_hours: string;
  skills_covered: string[];
  deliverables: string[];
  resume_bullet_unlocked: string;
}

export interface BackchannelTarget {
  role_title: string;
  why_reach_out: string;
  linkedin_search_url: string;
  xray_search_url?: string;
}

export interface BackchannelResponse {
  opportunity_id: number;
  company_name: string;
  targets: BackchannelTarget[];
  linkedin_dm: string;
  cold_email_subject: string;
  cold_email_body: string;
}

export type AnalysisResponse = Omit<Schemas["AnalysisResponse"], "analysis"> & {
  analysis: Schemas["AnalysisResponse"]["analysis"] & {
    micro_project?: MicroProjectBlueprint | null;
  };
};
export type DigestFrequency = "daily" | "every_3_days" | "weekly";

export type NotificationPreferenceResponse =
  Schemas["NotificationPreferenceResponse"] & {
    frequency?: DigestFrequency;
    min_match_score?: number;
    include_deadlines?: boolean;
    include_followups?: boolean;
    include_matches?: boolean;
    preferred_country?: string | null;
  };
export type NotificationPreferenceUpdate =
  Schemas["NotificationPreferenceUpdate"] & {
    frequency?: DigestFrequency;
    min_match_score?: number;
    include_deadlines?: boolean;
    include_followups?: boolean;
    include_matches?: boolean;
    preferred_country?: string | null;
  };

export interface NotificationFeedItem {
  category: "deadline" | "followup" | "match";
  title: string;
  detail: string;
  opportunity_id: number | null;
  application_id: number | null;
  score: number | null;
}

export interface NotificationFeedResponse {
  total_count: number;
  deadlines: NotificationFeedItem[];
  followups: NotificationFeedItem[];
  top_matches: NotificationFeedItem[];
}

export interface NotificationTestResponse {
  emails_sent: number;
  discord_sent: number;
  detail: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface FailedSourceItem {
  company_name: string;
  provider: string;
  board: string;
  error: string;
}

export interface FeedSyncRunResponse {
  id: number;
  trigger: string;
  preset: string;
  status: string;
  sources_total: number;
  sources_succeeded: number;
  sources_failed: number;
  fetched: number;
  created: number;
  duplicates: number;
  closed: number;
  failed_sources: FailedSourceItem[];
  started_at: string;
  finished_at: string | null;
}

export interface AdminOverviewResponse {
  total_users: number;
  verified_users: number;
  total_opportunities: number;
  active_opportunities: number;
  closed_opportunities: number;
  stale_opportunities: number;
  total_startups: number;
  hiring_startups: number;
  total_applications: number;
  auto_sync_enabled: boolean;
  auto_sync_interval_hours: number;
  recent_sync_runs: FeedSyncRunResponse[];
}

export type OpportunityType = "internship" | "job";
export type WorkMode = "remote" | "hybrid" | "onsite";

export interface ExternalJobImportRequest {
  url: string;
  title?: string;
  company_name?: string;
  opportunity_type?: OpportunityType;
  location?: string;
  work_mode?: WorkMode;
  description?: string;
}

export interface ExternalJobImportResponse {
  opportunity: OpportunityResponse;
  already_existed: boolean;
}

export type CoverLetterTone = "concise" | "storytelling" | "technical";

export interface CoverLetterRequest {
  tone?: CoverLetterTone;
  custom_note?: string;
}

export interface CoverLetterResponse {
  subject_line: string;
  why_us_answer: string;
  cover_letter: string;
  key_proof_points: string[];
}

export interface AIScoutRequest {
  min_score?: number;
  target_roles?: string[];
  resume_text?: string;
  country?: string;
  opportunity_type?: OpportunityType;
  work_mode?: WorkMode;
  posted_within_days?: number;
  experience_level?: string;
}

export interface AIScoutDimensionBreakdown {
  role_alignment: number;
  skill_overlap: number;
  seniority_fit: number;
  proof_of_work: number;
  role_clarity: number;
}

export interface AIScoutItem {
  opportunity: OpportunityResponse;
  ai_score: number;
  verdict: string;
  breakdown: AIScoutDimensionBreakdown;
  matched_highlights: string[];
  missing_or_risks: string[];
}

export interface AIScoutResponse {
  min_score: number;
  evaluated_count: number;
  qualified_count: number;
  highest_score_found: number | null;
  items: AIScoutItem[];
}

export type OrbitRing = "inner" | "middle" | "outer";

export interface OrbitStartupNode {
  id: number;
  name: string;
  focus_area: string | null;
  sector: string;
  funding_stage: string | null;
  location: string | null;
  website: string;
  careers_url: string | null;
  is_hiring: boolean;
  open_roles_count: number;
  best_match_score: number;
  matched_role_title: string | null;
  matched_skills: string[];
  ring: OrbitRing;
}

export interface StartupOrbitResponse {
  total_startups: number;
  inner_count: number;
  middle_count: number;
  outer_count: number;
  target_roles_count: number;
  skills_count: number;
  nodes: OrbitStartupNode[];
}

export interface UnlockedStartupPreview {
  id: number;
  name: string;
  sector: string;
  focus_area: string | null;
  open_roles_count: number;
}

export interface SkillUnlockOption {
  skill: string;
  newly_unlocked_count: number;
  matching_roles_count: number;
  newly_unlocked_startup_ids: number[];
  sample_startups: UnlockedStartupPreview[];
}

export interface StartupReadinessResponse {
  total_startups: number;
  unlocked_now: number;
  readiness_percent: number;
  suggestions: SkillUnlockOption[];
}

export interface FrontierRoleSample {
  opportunity_id: number;
  title: string;
  startup_id: number;
  startup_name: string;
  opportunity_type: string;
  experience_level: string | null;
}

export interface FrontierStartupItem {
  id: number;
  name: string;
  focus_area: string | null;
  funding_stage: string | null;
  location: string | null;
  website: string;
  careers_url: string | null;
  is_hiring: boolean;
  open_roles_count: number;
  best_match_score: number;
}

export interface EngineeringFrontierTrack {
  sector: string;
  tagline: string;
  startup_count: number;
  hiring_startups_count: number;
  open_roles_count: number;
  fresher_roles_count: number;
  your_fit_percent: number;
  top_skills: string[];
  sample_roles: FrontierRoleSample[];
  featured_startups: FrontierStartupItem[];
}

export interface EngineeringFrontierResponse {
  total_startups: number;
  total_open_roles: number;
  tracks: EngineeringFrontierTrack[];
}

export interface InferTargetRolesResponse {
  target_roles: string[];
  detected_skills: string[];
}

export interface SemanticSearchItem {
  opportunity: OpportunityResponse;
  similarity_score: number;
}

export interface SemanticSearchResponse {
  query: string;
  total: number;
  items: SemanticSearchItem[];
}
