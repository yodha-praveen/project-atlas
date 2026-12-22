import { apiRequest } from "./client";
import type {
  AdminOverviewResponse,
  AIScoutRequest,
  AIScoutResponse,
  AnalysisResponse,
  ApplicationCreate,
  ApplicationResponse,
  ApplicationStatus,
  ApplicationUpdate,
  BackchannelResponse,
  CoverLetterRequest,
  CoverLetterResponse,
  EligibilityResponse,
  EngineeringFrontierResponse,
  ExternalJobImportRequest,
  ExternalJobImportResponse,
  FeedSyncRunResponse,
  InferTargetRolesResponse,
  InterviewAnswerGrade,
  InterviewPrepResponse,
  MessageResponse,
  NotificationFeedResponse,
  NotificationPreferenceResponse,
  NotificationPreferenceUpdate,
  NotificationTestResponse,
  OpportunityResponse,
  Paginated,
  PostingPulseResponse,
  ProfileResponse,
  ProfileUpdate,
  PublicProfileResponse,
  RecommendationResponse,
  StartupOrbitResponse,
  StartupReadinessResponse,
  ResumeUploadResponse,
  SavedOpportunityResponse,
  SemanticSearchResponse,
  StartupResponse,
  TailorResponse,
  UserResponse,
  UserUpdate,
} from "./types";

function buildQuery(params: Record<string, string | number | boolean | undefined>) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      query.set(key, String(value));
    }
  }
  const text = query.toString();
  return text ? `?${text}` : "";
}

export const atlasApi = {
  resendVerification: () =>
    apiRequest<MessageResponse>("/api/v1/auth/resend-verification", {
      method: "POST",
    }),

  forgotPassword: (email: string) =>
    apiRequest<MessageResponse>("/api/v1/auth/forgot-password", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ email }),
    }),

  resetPassword: (token: string, new_password: string) =>
    apiRequest<MessageResponse>("/api/v1/auth/reset-password", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ token, new_password }),
    }),

  verifyEmail: (token: string) =>
    apiRequest<MessageResponse>("/api/v1/auth/verify-email", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ token }),
    }),

  getProfile: () => apiRequest<ProfileResponse>("/api/v1/profiles/me"),

  updateMe: (data: UserUpdate) =>
    apiRequest<UserResponse>("/api/v1/users/me", {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  getPublicProfile: (slug: string) =>
    apiRequest<PublicProfileResponse>(`/api/v1/profiles/public/${encodeURIComponent(slug)}`, {
      auth: false,
    }),

  updateProfile: (data: ProfileUpdate) =>
    apiRequest<ProfileResponse>("/api/v1/profiles/me", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  uploadResume: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<ResumeUploadResponse>("/api/v1/profiles/me/resume", {
      method: "POST",
      body: formData,
    });
  },

  deleteResume: () =>
    apiRequest<ProfileResponse>("/api/v1/profiles/me/resume", {
      method: "DELETE",
    }),

  syncGitHub: (github_username: string) =>
    apiRequest<ProfileResponse>("/api/v1/profiles/me/github", {
      method: "POST",
      body: JSON.stringify({ github_username }),
    }),

  listOpportunities: (params: {
    limit?: number;
    offset?: number;
    opportunity_type?: string;
    work_mode?: string;
    search?: string;
    startup_id?: number;
    include_closed?: boolean;
    country?: string;
    posted_within_days?: number;
    hide_stale?: boolean;
    experience_level?: string;
    target_roles_only?: boolean;
  }) =>
    apiRequest<Paginated<OpportunityResponse>>(
      `/api/v1/opportunities${buildQuery(params)}`,
    ),

  getOpportunity: (id: number) =>
    apiRequest<OpportunityResponse>(`/api/v1/opportunities/${id}`),

  getOpportunityEligibility: (id: number) =>
    apiRequest<EligibilityResponse>(`/api/v1/opportunities/${id}/eligibility`),

  getOpportunityPulse: (id: number) =>
    apiRequest<PostingPulseResponse>(`/api/v1/opportunities/${id}/pulse`),

  getOpportunityBackchannel: (id: number) =>
    apiRequest<BackchannelResponse>(`/api/v1/opportunities/${id}/backchannel`),

  analyzeOpportunity: (id: number) =>
    apiRequest<AnalysisResponse>(`/api/v1/opportunities/${id}/analysis`, {
      method: "POST",
    }),

  tailorOpportunity: (id: number) =>
    apiRequest<TailorResponse>(`/api/v1/opportunities/${id}/tailor`, {
      method: "POST",
    }),

  interviewPrepOpportunity: (id: number) =>
    apiRequest<InterviewPrepResponse>(
      `/api/v1/opportunities/${id}/interview-prep`,
      { method: "POST" },
    ),

  gradeInterviewAnswer: (
    id: number,
    payload: {
      question: string;
      what_interviewer_looks_for: string;
      answer: string;
    },
  ) =>
    apiRequest<InterviewAnswerGrade>(
      `/api/v1/opportunities/${id}/interview-prep/grade`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),

  listStartups: (params: {
    limit?: number;
    offset?: number;
    funding_stage?: string;
    is_hiring?: string;
    search?: string;
    country?: string;
    experience_level?: string;
    target_roles_only?: boolean;
  }) =>
    apiRequest<Paginated<StartupResponse>>(
      `/api/v1/startups${buildQuery(params)}`,
    ),

  getStartupOrbit: () =>
    apiRequest<StartupOrbitResponse>("/api/v1/startups/orbit"),

  getStartupReadiness: () =>
    apiRequest<StartupReadinessResponse>("/api/v1/startups/readiness"),

  listRecommendations: (params: {
    limit?: number;
    offset?: number;
    country?: string;
    opportunity_type?: string;
    work_mode?: string;
    posted_within_days?: number;
    experience_level?: string;
  }) =>
    apiRequest<Paginated<RecommendationResponse>>(
      `/api/v1/recommendations${buildQuery(params)}`,
    ),

  listSaved: (params: { limit?: number; offset?: number }) =>
    apiRequest<Paginated<SavedOpportunityResponse>>(
      `/api/v1/saved-opportunities${buildQuery(params)}`,
    ),

  saveOpportunity: (opportunityId: number) =>
    apiRequest<SavedOpportunityResponse>(
      `/api/v1/saved-opportunities/${opportunityId}`,
      { method: "PUT" },
    ),

  unsaveOpportunity: (opportunityId: number) =>
    apiRequest<void>(`/api/v1/saved-opportunities/${opportunityId}`, {
      method: "DELETE",
    }),

  listApplications: (params: {
    limit?: number;
    offset?: number;
    status?: ApplicationStatus | "";
  }) =>
    apiRequest<Paginated<ApplicationResponse>>(
      `/api/v1/applications${buildQuery(params)}`,
    ),

  createApplication: (data: ApplicationCreate) =>
    apiRequest<ApplicationResponse>("/api/v1/applications", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateApplication: (id: number, data: ApplicationUpdate) =>
    apiRequest<ApplicationResponse>(`/api/v1/applications/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteApplication: (id: number) =>
    apiRequest<void>(`/api/v1/applications/${id}`, { method: "DELETE" }),

  getNotificationPreferences: () =>
    apiRequest<NotificationPreferenceResponse>("/api/v1/notifications/preferences"),

  updateNotificationPreferences: (data: NotificationPreferenceUpdate) =>
    apiRequest<NotificationPreferenceResponse>("/api/v1/notifications/preferences", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  getNotificationFeed: () =>
    apiRequest<NotificationFeedResponse>("/api/v1/notifications/feed"),

  sendTestNotification: () =>
    apiRequest<NotificationTestResponse>("/api/v1/notifications/test", {
      method: "POST",
    }),

  getAdminOverview: () =>
    apiRequest<AdminOverviewResponse>("/api/v1/admin/overview"),

  triggerAdminSync: (preset = "india-core") =>
    apiRequest<FeedSyncRunResponse>("/api/v1/admin/sync-feeds", {
      method: "POST",
      body: JSON.stringify({ preset }),
    }),

  importExternalJob: (payload: ExternalJobImportRequest) =>
    apiRequest<ExternalJobImportResponse>("/api/v1/opportunities/import-url", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  generateCoverLetter: (opportunityId: number, payload: CoverLetterRequest = {}) =>
    apiRequest<CoverLetterResponse>(
      `/api/v1/opportunities/${opportunityId}/cover-letter`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),

  runAIScout: (payload: AIScoutRequest = {}) =>
    apiRequest<AIScoutResponse>("/api/v1/recommendations/ai-scout", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getEngineeringFrontiers: () =>
    apiRequest<EngineeringFrontierResponse>("/api/v1/startups/frontier"),

  inferTargetRoles: () =>
    apiRequest<InferTargetRolesResponse>("/api/v1/profiles/me/infer-roles", {
      method: "POST",
    }),

  semanticSearchOpportunities: (params: {
    q: string;
    limit?: number;
    country?: string;
    experience_level?: string;
  }) =>
    apiRequest<SemanticSearchResponse>(
      `/api/v1/opportunities/semantic-search${buildQuery(params)}`,
    ),
};
