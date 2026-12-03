import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { ProfileResponse, ProfileUpdate } from "../api/types";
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
      target_roles: targetRoles,
      skills,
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

        <SearchableMultiSelect
          label="Target roles"
          options={ENGINEERING_ROLES}
          selected={targetRoles}
          onChange={setTargetRoles}
          placeholder="Search roles (e.g. Software, Mechanical, VLSI, CAD, ML)..."
        />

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
