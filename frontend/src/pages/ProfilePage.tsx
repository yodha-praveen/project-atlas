import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { ProfileResponse, ProfileUpdate } from "../api/types";

function splitCsv(text: string): string[] {
  return text
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function ProfileForm({
  initial,
  isNew,
}: {
  initial?: ProfileResponse;
  isNew: boolean;
}) {
  const queryClient = useQueryClient();
  const [headline, setHeadline] = useState(initial?.headline ?? "");
  const [targetRoles, setTargetRoles] = useState(
    (initial?.target_roles ?? []).join(", "),
  );
  const [skills, setSkills] = useState((initial?.skills ?? []).join(", "));
  const [location, setLocation] = useState(initial?.location ?? "");
  const [remotePreference, setRemotePreference] = useState<string>(
    initial?.remote_preference ?? "any",
  );
  const [education, setEducation] = useState(initial?.education ?? "");
  const [graduationYear, setGraduationYear] = useState(
    initial?.graduation_year ? String(initial.graduation_year) : "",
  );
  const [savedNotice, setSavedNotice] = useState(false);

  const mutation = useMutation({
    mutationFn: (payload: ProfileUpdate) => atlasApi.updateProfile(payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(["profile"], updated);
      queryClient.invalidateQueries({ queryKey: ["recommendations"] });
      setSavedNotice(true);
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSavedNotice(false);
    mutation.mutate({
      headline: headline.trim() || null,
      target_roles: splitCsv(targetRoles),
      skills: splitCsv(skills),
      location: location.trim() || null,
      remote_preference: (remotePreference || null) as ProfileUpdate["remote_preference"],
      education: education.trim() || null,
      graduation_year: graduationYear.trim() ? Number(graduationYear) : null,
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
      <form onSubmit={handleSubmit} className="stack">
        <label className="field">
          <span>Headline</span>
          <input
            value={headline}
            onChange={(e) => setHeadline(e.target.value)}
            placeholder="e.g. Mechanical / ECE / CS Student looking for 2027 Internships"
          />
        </label>
        <label className="field">
          <span>Target roles (comma-separated)</span>
          <input
            value={targetRoles}
            onChange={(e) => setTargetRoles(e.target.value)}
            placeholder="Software Engineer, Embedded Engineer, CAD Engineer, ML Engineer"
          />
        </label>
        <label className="field">
          <span>Skills (comma-separated)</span>
          <input
            value={skills}
            onChange={(e) => setSkills(e.target.value)}
            placeholder="Python, C++, SolidWorks, AutoCAD, VLSI, SQL"
          />
        </label>
        <div className="row-2">
          <label className="field">
            <span>Location</span>
            <input
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Bengaluru"
            />
          </label>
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
          <label className="field">
            <span>Education</span>
            <input
              value={education}
              onChange={(e) => setEducation(e.target.value)}
              placeholder="B.Tech in Mechanical / ECE / Computer Science"
            />
          </label>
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
