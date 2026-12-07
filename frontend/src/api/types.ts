import type { components } from "./schema";

type Schemas = components["schemas"];

export type TokenResponse = Schemas["TokenResponse"];
export type UserResponse = Schemas["UserResponse"] & {
  is_verified?: boolean;
};

export interface MessageResponse {
  detail: string;
}
export type UserCreate = Schemas["UserCreate"];
export type UserLogin = Schemas["UserLogin"];
export type ProfileResponse = Schemas["ProfileResponse"] & {
  resume_filename?: string | null;
  resume_updated_at?: string | null;
};
export type ProfileUpdate = Schemas["ProfileUpdate"];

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
}

export interface TailorContent {
  tailored_bullets: string[];
  keywords_to_highlight: string[];
  gap_keywords_not_on_resume?: string[];
  outreach_note: string;
}

export interface TailorResponse {
  opportunity_id: number;
  cached: boolean;
  created_at: string;
  tailoring: TailorContent;
}

export interface InterviewQuestion {
  question: string;
  category: string;
  what_interviewer_looks_for: string;
}

export interface PrepRoadmapStep {
  topic: string;
  action: string;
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
export type AnalysisResponse = Schemas["AnalysisResponse"];
export type NotificationPreferenceResponse =
  Schemas["NotificationPreferenceResponse"];
export type NotificationPreferenceUpdate =
  Schemas["NotificationPreferenceUpdate"];

export interface Paginated<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}
