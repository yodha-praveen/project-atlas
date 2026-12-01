import type { components } from "./schema";

type Schemas = components["schemas"];

export type TokenResponse = Schemas["TokenResponse"];
export type UserResponse = Schemas["UserResponse"];
export type UserCreate = Schemas["UserCreate"];
export type UserLogin = Schemas["UserLogin"];
export type ProfileResponse = Schemas["ProfileResponse"];
export type ProfileUpdate = Schemas["ProfileUpdate"];
export type OpportunityResponse = Schemas["OpportunityResponse"];
export type StartupResponse = Schemas["StartupResponse"];
export type SavedOpportunityResponse = Schemas["SavedOpportunityResponse"];
export type ApplicationResponse = Schemas["ApplicationResponse"];
export type ApplicationCreate = Schemas["ApplicationCreate"];
export type ApplicationUpdate = Schemas["ApplicationUpdate"];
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
