import { useContext, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { ProfileResponse, ProfileUpdate } from "../api/types";
import { AuthContext } from "../auth/useAuth";
import {
  SearchableMultiSelect,
  SearchableSingleSelect,
} from "../components/SearchableSelect";
import {
  EDUCATION_OPTIONS,
  ENGINEERING_ROLES,
  ENGINEERING_SKILLS,
  LOCATION_OPTIONS,
} from "../data/profileOptions";

function ProfileForm({
  initial,
  isNew,
}: {
  initial?: ProfileResponse;
  isNew: boolean;
}) {
  const queryClient = useQueryClient();
  const auth = useContext(AuthContext);
  const [fullName, setFullName] = useState(auth?.user?.full_name ?? "");
  const [headline, setHeadline] = useState(initial?.headline ?? "");
  const [targetRoles, setTargetRoles] = useState<string[]>(
    initial?.target_roles ?? [],
  );
  const [skills, setSkills] = useState<string[]>(initial?.skills ?? []);
  const [location, setLocation] = useState(initial?.location ?? "");
  const [remotePreference, setRemotePreference] = useState<string>(
    initial?.remote_preference ?? "any",
  );
  const [education, setEducation] = useState(initial?.education ?? "");
  const [graduationYear, setGraduationYear] = useState(
    initial?.graduation_year ? String(initial.graduation_year) : "",
  );
  const [portfolioUrl, setPortfolioUrl] = useState(initial?.portfolio_url ?? "");
  const [publicSlug, setPublicSlug] = useState(initial?.public_slug ?? "");
  const [isPublic, setIsPublic] = useState(initial?.is_public ?? false);
  const [copiedPublicUrl, setCopiedPublicUrl] = useState(false);
  const [githubUsername, setGithubUsername] = useState(
    initial?.github_username ?? "",
  );
  const [verifiedSkills, setVerifiedSkills] = useState<string[]>(
    initial?.verified_skills ?? [],
  );
  const [proofSummary, setProofSummary] = useState(
    initial?.proof_of_work_summary ?? null,
  );
  const [githubNotice, setGithubNotice] = useState<string | null>(null);
  const [resumeFilename, setResumeFilename] = useState<string | null>(
    initial?.resume_filename ?? null,
  );
  const [resumeUpdatedAt, setResumeUpdatedAt] = useState<string | null>(
    initial?.resume_updated_at ?? null,
  );
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [resumeNotice, setResumeNotice] = useState<string | null>(null);
  const [rolesNotice, setRolesNotice] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  const mutation = useMutation({
    mutationFn: async (payload: ProfileUpdate) => {
      const trimmedName = fullName.trim();
      if (auth?.user && trimmedName && trimmedName !== auth.user.full_name) {
        await atlasApi.updateMe({ full_name: trimmedName });
        await auth.refreshUser();
      }
      return atlasApi.updateProfile(payload);
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(["profile"], updated);
      queryClient.invalidateQueries({ queryKey: ["recommendations"] });
      setSavedNotice(true);
    },
  });

  const uploadResumeMutation = useMutation({
    mutationFn: (file: File) => atlasApi.uploadResume(file),
    onSuccess: (res) => {
      setResumeFilename(res.resume_filename);
      setResumeUpdatedAt(res.resume_updated_at);
      setSelectedFile(null);

      const synced = res.profile;
      if (synced) {
        queryClient.setQueryData(["profile"], synced);
        if (synced.headline) setHeadline(synced.headline);
        if (synced.target_roles.length > 0) setTargetRoles(synced.target_roles);
        if (synced.skills.length > 0) setSkills(synced.skills);
        if (synced.location) setLocation(synced.location);
        if (synced.education) setEducation(synced.education);
        if (synced.graduation_year) setGraduationYear(String(synced.graduation_year));
        if (synced.github_username) setGithubUsername(synced.github_username);
        if (synced.verified_skills) setVerifiedSkills(synced.verified_skills);
        if (synced.proof_of_work_summary !== undefined) {
          setProofSummary(synced.proof_of_work_summary ?? null);
        }
        if (synced.public_slug) setPublicSlug(synced.public_slug);
        setIsPublic(Boolean(synced.is_public));
        queryClient.invalidateQueries({ queryKey: ["recommendations"] });
        queryClient.invalidateQueries({ queryKey: ["opportunities"] });
        queryClient.invalidateQueries({ queryKey: ["notification-feed"] });
        queryClient.invalidateQueries({ queryKey: ["startups"] });
        setResumeNotice(
          res.ai_warning
            ? `${res.ai_warning} Profile roles, skills, GitHub & public link were synced automatically.`
            : `Uploaded "${res.resume_filename}" and automatically synced your target roles, skills, GitHub proof-of-work, and public profile link! You can still edit any field below anytime.`,
        );
        return;
      }

      if (initial) {
        queryClient.setQueryData(["profile"], {
          ...initial,
          resume_filename: res.resume_filename,
          resume_updated_at: res.resume_updated_at,
        });
      }
      const s = res.suggested_profile;
      if (s) {
        if (s.headline) setHeadline(s.headline);
        if (s.target_roles.length > 0) setTargetRoles(s.target_roles);
        if (s.skills.length > 0) setSkills(s.skills);
        if (s.location) setLocation(s.location);
        if (s.education) setEducation(s.education);
        if (s.graduation_year) setGraduationYear(String(s.graduation_year));
        setResumeNotice(
          `Uploaded "${res.resume_filename}" and auto-filled profile fields below.`,
        );
      } else {
        setResumeNotice(
          res.ai_warning ?? `Uploaded "${res.resume_filename}".`,
        );
      }
    },
  });

  const deleteResumeMutation = useMutation({
    mutationFn: () => atlasApi.deleteResume(),
    onSuccess: (updated) => {
      setResumeFilename(null);
      setResumeUpdatedAt(null);
      setResumeNotice("Removed uploaded resume.");
      queryClient.setQueryData(["profile"], updated);
    },
  });

  const inferRolesMutation = useMutation({
    mutationFn: () => atlasApi.inferTargetRoles(),
    onSuccess: (res) => {
      if (res.target_roles.length > 0) {
        setTargetRoles((prev) => {
          const seen = new Set(prev.map((r) => r.toLowerCase()));
          const merged = [...prev];
          for (const role of res.target_roles) {
            if (!seen.has(role.toLowerCase())) {
              seen.add(role.toLowerCase());
              merged.push(role);
            }
          }
          return merged;
        });
      }
      if (res.detected_skills.length > 0) {
        setSkills((prev) => {
          const seen = new Set(prev.map((s) => s.toLowerCase()));
          const merged = [...prev];
          for (const sk of res.detected_skills) {
            if (!seen.has(sk.toLowerCase())) {
              seen.add(sk.toLowerCase());
              merged.push(sk);
            }
          }
          return merged;
        });
      }
      setRolesNotice(
        res.target_roles.length > 0
          ? `Fetched ${res.target_roles.length} matching target roles from your resume & skills. Click Save Profile to apply.`
          : "No matching roles detected yet. Upload a resume or add skills first.",
      );
    },
  });

  const githubMutation = useMutation({
    mutationFn: (username: string) => atlasApi.syncGitHub(username),
    onSuccess: (updated) => {
      setGithubUsername(updated.github_username ?? "");
      setVerifiedSkills(updated.verified_skills ?? []);
      setProofSummary(updated.proof_of_work_summary ?? null);
      setGithubNotice(
        `Synced ${updated.proof_of_work_summary?.repo_count ?? 0} public repos and verified ${updated.verified_skills?.length ?? 0} skills.`,
      );
      if (initial) {
        queryClient.setQueryData(["profile"], updated);
      }
      queryClient.invalidateQueries({ queryKey: ["recommendations"] });
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSavedNotice(false);
    mutation.mutate({
      headline: headline.trim() || null,
      target_roles: targetRoles,
      skills,
      location: location.trim() || null,
      remote_preference: (remotePreference || null) as ProfileUpdate["remote_preference"],
      education: education.trim() || null,
      graduation_year: graduationYear.trim() ? Number(graduationYear) : null,
      portfolio_url: portfolioUrl.trim() || null,
      public_slug: publicSlug.trim().toLowerCase() || null,
      is_public: isPublic,
    });
  }

  return (
    <div className="card">
      <h1>Career Profile</h1>
      {isNew && (
        <div className="alert-info">
          Set up your career profile to unlock ranked recommendations and AI fit analysis.
        </div>
      )}
      {mutation.error && (
        <div className="alert-error">
          {mutation.error instanceof ApiError
            ? mutation.error.detail
            : "Could not save profile"}
        </div>
      )}
      {savedNotice && (
        <div className="alert-success">Profile saved! Recommendations updated.</div>
      )}
      <div className="card stack" style={{ marginBottom: "1rem" }}>
        <div className="item-header">
          <div>
            <h3>PDF Resume &amp; Auto-Fill</h3>
            <p className="muted">
              Upload your PDF resume to auto-fill your skills, roles, and education, and unlock tailored resume bullets on every job.
            </p>
          </div>
          {resumeFilename && (
            <button
              type="button"
              className="btn btn-secondary"
              disabled={deleteResumeMutation.isPending}
              onClick={() => deleteResumeMutation.mutate()}
            >
              {deleteResumeMutation.isPending ? "Removing..." : "Remove Resume"}
            </button>
          )}
        </div>
        {resumeFilename && (
          <div className="muted">
            Current resume: <strong>{resumeFilename}</strong>
            {resumeUpdatedAt
              ? ` · Updated ${new Date(resumeUpdatedAt).toLocaleDateString()}`
              : ""}
          </div>
        )}
        <div className="item-actions">
          <input
            type="file"
            accept=".pdf,application/pdf"
            aria-label="Upload PDF resume"
            onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
          />
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!selectedFile || uploadResumeMutation.isPending}
            onClick={() => {
              if (selectedFile) {
                setResumeNotice(null);
                uploadResumeMutation.mutate(selectedFile);
              }
            }}
          >
            {uploadResumeMutation.isPending
              ? "Extracting..."
              : "Upload PDF & Auto-Fill"}
          </button>
        </div>
        {resumeNotice && <div className="alert-success">{resumeNotice}</div>}
        {uploadResumeMutation.error && (
          <div className="alert-error">
            {uploadResumeMutation.error instanceof ApiError
              ? uploadResumeMutation.error.detail
              : "Could not process PDF resume"}
          </div>
        )}
      </div>

      <div className="card stack" style={{ marginBottom: "1rem" }}>
        <div>
          <h3>GitHub &amp; Proof-of-Work Verifier</h3>
          <p className="muted">
            Link your GitHub username to verify your real engineering skills from public repositories and boost job matching.
          </p>
        </div>
        <div className="item-actions">
          <input
            type="text"
            value={githubUsername}
            onChange={(e) => setGithubUsername(e.target.value)}
            placeholder="GitHub username (e.g. octocat)"
            style={{ minWidth: "220px" }}
          />
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!githubUsername.trim() || githubMutation.isPending}
            onClick={() => {
              setGithubNotice(null);
              githubMutation.mutate(githubUsername.trim());
            }}
          >
            {githubMutation.isPending ? "Syncing..." : "Sync GitHub Proof-of-Work"}
          </button>
        </div>
        {githubNotice && <div className="alert-success">{githubNotice}</div>}
        {githubMutation.error && (
          <div className="alert-error">
            {githubMutation.error instanceof ApiError
              ? githubMutation.error.detail
              : "Could not sync GitHub repositories"}
          </div>
        )}
        {verifiedSkills.length > 0 && (
          <div>
            <strong>Verified Skills from GitHub:</strong>
            <div className="badges" style={{ marginTop: "0.35rem" }}>
              {verifiedSkills.map((skill) => (
                <span key={skill} className="badge badge-success">
                  {skill}
                </span>
              ))}
            </div>
          </div>
        )}
        {proofSummary && proofSummary.top_repos.length > 0 && (
          <div>
            <strong>Top Public Projects ({proofSummary.repo_count} total):</strong>
            <ul style={{ marginTop: "0.35rem" }}>
              {proofSummary.top_repos.map((repo) => (
                <li key={repo.url}>
                  <a href={repo.url} target="_blank" rel="noreferrer">
                    {repo.name}
                  </a>
                  {repo.language ? ` · ${repo.language}` : ""}
                  {repo.stars > 0 ? ` · ★ ${repo.stars}` : ""}
                  {repo.description ? ` — ${repo.description}` : ""}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="stack">
        {auth?.user && (
          <div className="row-2">
            <label className="field">
              <span>Full Name</span>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your full name (shown on resumes & outreach)"
              />
            </label>
            <label className="field">
              <span>Account Email</span>
              <input type="email" value={auth.user.email} disabled />
            </label>
          </div>
        )}

        <label className="field">
          <span>Headline</span>
          <input
            value={headline}
            onChange={(e) => setHeadline(e.target.value)}
            placeholder="e.g. Mechanical / ECE / CS Student looking for 2027 Internships"
          />
        </label>

        <div className="stack" style={{ gap: "0.45rem" }}>
          <SearchableMultiSelect
            label="Target roles"
            options={ENGINEERING_ROLES}
            selected={targetRoles}
            onChange={setTargetRoles}
            placeholder="Search roles (e.g. Software, Mechanical, VLSI, CAD, ML)..."
          />
          <div className="item-actions" style={{ alignItems: "center" }}>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={inferRolesMutation.isPending}
              onClick={() => inferRolesMutation.mutate()}
              style={{ fontSize: "0.84rem" }}
            >
              {inferRolesMutation.isPending
                ? "Fetching roles..."
                : "Fetch Roles from Resume & Skills"}
            </button>
            {rolesNotice && (
              <span className="muted" style={{ fontSize: "0.84rem" }}>
                {rolesNotice}
              </span>
            )}
          </div>
          {inferRolesMutation.error && (
            <div className="alert-error">
              {inferRolesMutation.error instanceof ApiError
                ? inferRolesMutation.error.detail
                : "Failed to fetch roles from resume"}
            </div>
          )}
        </div>

        <SearchableMultiSelect
          label="Skills"
          options={ENGINEERING_SKILLS}
          selected={skills}
          onChange={setSkills}
          placeholder="Search skills (e.g. Python, SolidWorks, AutoCAD, Verilog, SQL)..."
        />

        <div className="row-2">
          <SearchableSingleSelect
            label="Location"
            options={LOCATION_OPTIONS}
            value={location}
            onChange={setLocation}
            placeholder="Search India, state, city, or country..."
          />
          <label className="field">
            <span>Work mode preference</span>
            <select
              value={remotePreference}
              onChange={(e) => setRemotePreference(e.target.value)}
            >
              <option value="any">Any</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>
          </label>
        </div>

        <div className="row-2">
          <SearchableSingleSelect
            label="Education"
            options={EDUCATION_OPTIONS}
            value={education}
            onChange={setEducation}
            placeholder="Search degree & engineering stream..."
          />
          <label className="field">
            <span>Graduation year</span>
            <input
              type="number"
              min={2000}
              max={2100}
              value={graduationYear}
              onChange={(e) => setGraduationYear(e.target.value)}
              placeholder="2027"
            />
          </label>
        </div>

        <label className="field">
          <span>Portfolio / CAD / Project Showcase URL (optional)</span>
          <input
            type="url"
            value={portfolioUrl}
            onChange={(e) => setPortfolioUrl(e.target.value)}
            placeholder="https://github.com/you or GrabCAD / Behance / portfolio link"
          />
        </label>

        <div className="card stack sub-card">
          <label className="checkbox-inline">
            <input
              type="checkbox"
              checked={isPublic}
              onChange={(e) => setIsPublic(e.target.checked)}
            />
            <strong>Make my Proof-of-Work card public</strong>
          </label>
          <label className="field">
            <span>Public handle (3–60 lowercase letters, numbers, hyphens)</span>
            <input
              value={publicSlug}
              onChange={(e) => {
                setCopiedPublicUrl(false);
                setPublicSlug(e.target.value);
              }}
              placeholder="e.g. praveen-mech"
            />
          </label>
          {isPublic && publicSlug.trim() && (
            <div className="item-actions">
              <span className="muted" style={{ fontSize: "0.9rem" }}>
                {`${window.location.origin}/u/${publicSlug.trim().toLowerCase()}`}
              </span>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  navigator.clipboard?.writeText(
                    `${window.location.origin}/u/${publicSlug.trim().toLowerCase()}`,
                  );
                  setCopiedPublicUrl(true);
                }}
              >
                {copiedPublicUrl ? "Copied!" : "Copy Public Link"}
              </button>
              <a
                href={`/u/${publicSlug.trim().toLowerCase()}`}
                target="_blank"
                rel="noreferrer"
                className="btn btn-secondary"
              >
                Open Card
              </a>
            </div>
          )}
        </div>

        <div>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={mutation.isPending}
          >
            {mutation.isPending ? "Saving..." : "Save Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}

export function ProfilePage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["profile"],
    queryFn: atlasApi.getProfile,
    retry: false,
  });

  if (isLoading) return <div className="page-loading">Loading profile...</div>;

  const isNotFound = error instanceof ApiError && error.status === 404;
  if (error && !isNotFound) {
    return (
      <div className="alert-error">
        {error instanceof ApiError ? error.detail : "Failed to load profile"}
      </div>
    );
  }

  return <ProfileForm key={data?.id ?? "new"} initial={data} isNew={isNotFound} />;
}
