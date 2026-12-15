import { useRef, useState, type RefObject } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/useAuth";
import { formatJobDescription } from "../utils/formatDescription";
import type {
  AnalysisResponse,
  BackchannelResponse,
  CoverLetterResponse,
  CoverLetterTone,
  InterviewAnswerGrade,
  InterviewPrepResponse,
  InterviewQuestion,
  QuestionDifficulty,
  TailoredResumeDraft,
  TailorResponse,
} from "../api/types";
import {
  getFreshnessBadge,
  isCoreEngineeringRole,
} from "../utils/opportunitySignals";

function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function openTailoredPrintSheet(params: {
  fullName: string;
  email: string;
  headline: string | null;
  education: string | null;
  graduationYear: number | null;
  location: string | null;
  jobTitle: string;
  bullets: string[];
  keywords: string[];
  draft: TailoredResumeDraft | null | undefined;
}) {
  const win = window.open("", "_blank", "width=850,height=1000");
  if (!win) return;

  const d = params.draft;
  const contactParts = [
    d?.phone ? escapeHtml(d.phone) : "",
    params.email ? `<a href="mailto:${escapeHtml(params.email)}">${escapeHtml(params.email)}</a>` : "",
    params.location ? escapeHtml(params.location) : "",
    ...(d?.links ?? []).map((link) => {
      const safe = escapeHtml(link);
      return /^https?:\/\//i.test(link)
        ? `<a href="${safe}" target="_blank" rel="noreferrer">${safe.replace(/^https?:\/\/(www\.)?/i, "")}</a>`
        : safe;
    }),
  ].filter(Boolean);

  const summaryHtml = d?.professional_summary
    ? `<section><h2>Summary</h2><p>${escapeHtml(d.professional_summary)}</p></section>`
    : params.headline
      ? `<section><h2>Summary</h2><p>${escapeHtml(params.headline)}</p></section>`
      : "";

  const eduEntries = d?.education_entries ?? [];
  const educationHtml =
    eduEntries.length > 0
      ? `<section><h2>Education</h2>${eduEntries
          .map(
            (e) => `<div class="entry">
              <div class="entry-row"><strong>${escapeHtml(e.institution)}</strong><span>${escapeHtml(e.year)}</span></div>
              <div class="entry-sub">${escapeHtml(e.degree)}${e.details ? ` · ${escapeHtml(e.details)}` : ""}</div>
            </div>`,
          )
          .join("")}</section>`
      : params.education
        ? `<section><h2>Education</h2><div class="entry"><div class="entry-row"><strong>${escapeHtml(params.education)}</strong><span>${params.graduationYear ?? ""}</span></div></div></section>`
        : "";

  const expEntries = d?.experience ?? [];
  const experienceHtml =
    expEntries.length > 0
      ? `<section><h2>Experience</h2>${expEntries
          .map(
            (exp) => `<div class="entry">
              <div class="entry-row"><strong>${escapeHtml(exp.role)}</strong><span>${escapeHtml(exp.duration)}</span></div>
              <div class="entry-sub">${escapeHtml(exp.company)}</div>
              <ul>${exp.bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>
            </div>`,
          )
          .join("")}</section>`
      : "";

  const projEntries = d?.projects ?? [];
  const projectsHtml =
    projEntries.length > 0
      ? `<section><h2>Projects</h2>${projEntries
          .map(
            (proj) => `<div class="entry">
              <div class="entry-row"><strong>${escapeHtml(proj.name)}</strong><span class="tech">${escapeHtml(proj.tech_stack)}</span></div>
              <ul>${proj.bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>
            </div>`,
          )
          .join("")}</section>`
      : `<section><h2>Relevant Highlights</h2><ul>${params.bullets
          .map((b) => `<li>${escapeHtml(b)}</li>`)
          .join("")}</ul></section>`;

  const skillGroups = d?.skills_grouped ?? [];
  const skillsHtml =
    skillGroups.length > 0
      ? `<section><h2>Technical Skills</h2>${skillGroups
          .map(
            (g) => `<p class="skill-line"><strong>${escapeHtml(g.category)}:</strong> ${g.items.map(escapeHtml).join(", ")}</p>`,
          )
          .join("")}</section>`
      : params.keywords.length > 0
        ? `<section><h2>Technical Skills</h2><p>${params.keywords.map(escapeHtml).join(", ")}</p></section>`
        : "";

  const achievements = d?.achievements ?? [];
  const achievementsHtml =
    achievements.length > 0
      ? `<section><h2>Certifications &amp; Achievements</h2><ul>${achievements
          .map((a) => `<li>${escapeHtml(a)}</li>`)
          .join("")}</ul></section>`
      : "";

  const html = `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>${escapeHtml(params.fullName)} — ${escapeHtml(params.jobTitle)}</title>
  <style>
    @page { size: letter; margin: 0; }
    * { box-sizing: border-box; }
    body { font-family: "Inter", "Segoe UI", Arial, Helvetica, sans-serif; color: #111827; max-width: 790px; margin: 22px auto; padding: 0 20px; line-height: 1.36; font-size: 10pt; }
    header { text-align: center; margin-bottom: 10px; padding-bottom: 6px; border-bottom: 2px solid #111827; }
    h1 { font-size: 19pt; font-weight: 700; margin: 0 0 4px; letter-spacing: 0.03em; text-transform: uppercase; }
    .contact { font-size: 9.2pt; color: #374151; }
    .contact a { color: #1d4ed8; text-decoration: none; }
    section { margin-top: 9px; }
    h2 { font-size: 10pt; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; border-bottom: 1px solid #374151; padding-bottom: 2px; margin: 0 0 5px; color: #111827; }
    .entry { margin-bottom: 7px; page-break-inside: avoid; }
    .entry-row { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
    .entry-sub { font-size: 9.3pt; color: #374151; font-style: italic; margin-bottom: 2px; }
    .tech { font-size: 9.2pt; color: #374151; font-style: italic; }
    ul { margin: 2.5px 0 0; padding-left: 16px; }
    li { margin-bottom: 2.5px; text-align: left; }
    p { margin: 2px 0; }
    .skill-line { margin: 2.5px 0; }
    @media print { body { max-width: none; margin: 0; padding: 0.42in 0.5in; } }
  </style>
</head>
<body>
  <header>
    <h1>${escapeHtml(params.fullName)}</h1>
    <div class="contact">${contactParts.join(" &nbsp;|&nbsp; ")}</div>
  </header>
  ${summaryHtml}
  ${educationHtml}
  ${experienceHtml}
  ${projectsHtml}
  ${skillsHtml}
  ${achievementsHtml}
</body>
</html>`;
  win.document.open();
  win.document.write(html);
  win.document.close();
  win.focus();
  win.print();
}

function PracticeQuestionCard({
  opportunityId,
  q,
}: {
  opportunityId: number;
  q: InterviewQuestion;
}) {
  const [answer, setAnswer] = useState("");
  const [grade, setGrade] = useState<InterviewAnswerGrade | null>(null);
  const [listening, setListening] = useState(false);

  const gradeMutation = useMutation({
    mutationFn: () =>
      atlasApi.gradeInterviewAnswer(opportunityId, {
        question: q.question,
        what_interviewer_looks_for: q.what_interviewer_looks_for,
        answer: answer.trim(),
      }),
    onSuccess: (result) => setGrade(result),
  });

  function handleVoiceInput() {
    const win = window as unknown as {
      SpeechRecognition?: new () => {
        lang: string;
        interimResults: boolean;
        onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
        onend: (() => void) | null;
        start: () => void;
      };
      webkitSpeechRecognition?: new () => {
        lang: string;
        interimResults: boolean;
        onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
        onend: (() => void) | null;
        start: () => void;
      };
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = false;
    setListening(true);
    rec.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript ?? "";
      if (transcript) {
        setAnswer((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    rec.onend = () => setListening(false);
    rec.start();
  }

  const hasSpeechApi =
    typeof window !== "undefined" &&
    ("SpeechRecognition" in window || "webkitSpeechRecognition" in window);

  return (
    <div className="card sub-card stack">
      <div className="item-header">
        <strong>{q.question}</strong>
        <div className="badges">
          {q.difficulty && (
            <span
              className={`badge ${
                q.difficulty === "easy"
                  ? "badge-success"
                  : q.difficulty === "advanced"
                    ? "badge-danger"
                    : "badge-warn"
              }`}
            >
              {q.difficulty}
            </span>
          )}
          <span className="badge">{q.category}</span>
        </div>
      </div>
      <p className="muted" style={{ margin: 0 }}>
        <strong>What interviewers look for:</strong> {q.what_interviewer_looks_for}
      </p>
      <textarea
        rows={3}
        value={answer}
        onChange={(e) => setAnswer(e.target.value)}
        placeholder="Type your practice answer (at least 10 characters)..."
      />
      <div className="item-actions">
        <button
          type="button"
          className="btn btn-primary"
          disabled={answer.trim().length < 10 || gradeMutation.isPending}
          onClick={() => gradeMutation.mutate()}
        >
          {gradeMutation.isPending ? "Grading..." : "Grade My Answer"}
        </button>
        {hasSpeechApi && (
          <button
            type="button"
            className="btn btn-secondary"
            disabled={listening}
            onClick={handleVoiceInput}
          >
            {listening ? "Listening..." : "Speak Answer"}
          </button>
        )}
      </div>
      {gradeMutation.error && (
        <div className="alert-error">
          {gradeMutation.error instanceof ApiError
            ? gradeMutation.error.detail
            : "Could not grade answer"}
        </div>
      )}
      {grade && (
        <div className="card stack sub-card">
          <div className="item-header">
            <strong>Live Rubric Feedback</strong>
            <span
              className={`badge ${
                grade.score >= 8
                  ? "badge-success"
                  : grade.score >= 5
                    ? "badge-warn"
                    : "badge-danger"
              }`}
            >
              {grade.score} / 10 · {grade.verdict}
            </span>
          </div>
          {grade.strengths.length > 0 && (
            <div>
              <strong>What you nailed:</strong>
              <ul>
                {grade.strengths.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
          )}
          {grade.missed_points.length > 0 && (
            <div>
              <strong>Missed points:</strong>
              <ul>
                {grade.missed_points.map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
            </div>
          )}
          <div>
            <strong>Upgraded sample answer:</strong>
            <p className="pre-wrap" style={{ marginTop: "0.25rem" }}>
              {grade.improved_sample_answer}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

export function OpportunityDetailPage() {
  const { id } = useParams();
  const opportunityId = Number(id);
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [tailoring, setTailoring] = useState<TailorResponse | null>(null);
  const [interviewPrep, setInterviewPrep] = useState<InterviewPrepResponse | null>(null);
  const [backchannel, setBackchannel] = useState<BackchannelResponse | null>(null);
  const [coverLetter, setCoverLetter] = useState<CoverLetterResponse | null>(null);
  const [coverTone, setCoverTone] = useState<CoverLetterTone>("concise");
  const [prepDifficulty, setPrepDifficulty] = useState<"all" | QuestionDifficulty>("all");
  const [copiedNote, setCopiedNote] = useState(false);
  const [copiedBullet, setCopiedBullet] = useState(false);
  const [copiedDm, setCopiedDm] = useState(false);
  const [copiedEmail, setCopiedEmail] = useState(false);
  const [copiedWhyUs, setCopiedWhyUs] = useState(false);
  const [copiedCover, setCopiedCover] = useState(false);
  const [showCopyKit, setShowCopyKit] = useState(false);
  const [copiedKitField, setCopiedKitField] = useState<string | null>(null);
  const [showRawDescription, setShowRawDescription] = useState(false);
  const [trackNotice, setTrackNotice] = useState<string | null>(null);
  const analysisRef = useRef<HTMLDivElement | null>(null);
  const tailorRef = useRef<HTMLDivElement | null>(null);
  const coverRef = useRef<HTMLDivElement | null>(null);
  const prepRef = useRef<HTMLDivElement | null>(null);
  const backchannelRef = useRef<HTMLDivElement | null>(null);

  function scrollToSection(ref: RefObject<HTMLDivElement | null>) {
    requestAnimationFrame(() => {
      ref.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  const { data: opp, isLoading, error } = useQuery({
    queryKey: ["opportunity", opportunityId],
    queryFn: () => atlasApi.getOpportunity(opportunityId),
    enabled: Number.isFinite(opportunityId) && opportunityId > 0,
  });

  const { data: eligibility } = useQuery({
    queryKey: ["opportunity-eligibility", opportunityId],
    queryFn: () => atlasApi.getOpportunityEligibility(opportunityId),
    enabled: Number.isFinite(opportunityId) && opportunityId > 0,
  });

  const { data: pulse } = useQuery({
    queryKey: ["opportunity-pulse", opportunityId],
    queryFn: () => atlasApi.getOpportunityPulse(opportunityId),
    enabled: Number.isFinite(opportunityId) && opportunityId > 0,
  });

  const { data: profile } = useQuery({
    queryKey: ["profile"],
    queryFn: atlasApi.getProfile,
    retry: false,
  });

  const analyzeMutation = useMutation({
    mutationFn: () => atlasApi.analyzeOpportunity(opportunityId),
    onSuccess: (result) => {
      setCopiedBullet(false);
      setAnalysis(result);
      scrollToSection(analysisRef);
    },
    onError: () => scrollToSection(analysisRef),
  });

  const tailorMutation = useMutation({
    mutationFn: () => atlasApi.tailorOpportunity(opportunityId),
    onSuccess: (result) => {
      setCopiedNote(false);
      setTailoring(result);
      scrollToSection(tailorRef);
    },
    onError: () => scrollToSection(tailorRef),
  });

  const prepMutation = useMutation({
    mutationFn: () => atlasApi.interviewPrepOpportunity(opportunityId),
    onSuccess: (result) => {
      setInterviewPrep(result);
      scrollToSection(prepRef);
    },
    onError: () => scrollToSection(prepRef),
  });

  const backchannelMutation = useMutation({
    mutationFn: () => atlasApi.getOpportunityBackchannel(opportunityId),
    onSuccess: (result) => {
      setCopiedDm(false);
      setCopiedEmail(false);
      setBackchannel(result);
      scrollToSection(backchannelRef);
    },
    onError: () => scrollToSection(backchannelRef),
  });

  const coverMutation = useMutation({
    mutationFn: (toneOverride?: CoverLetterTone) =>
      atlasApi.generateCoverLetter(opportunityId, {
        tone: toneOverride ?? coverTone,
      }),
    onSuccess: (result) => {
      setCopiedWhyUs(false);
      setCopiedCover(false);
      setCoverLetter(result);
      scrollToSection(coverRef);
    },
    onError: () => scrollToSection(coverRef),
  });

  const saveMutation = useMutation({
    mutationFn: () => atlasApi.saveOpportunity(opportunityId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["saved"] });
      setTrackNotice("Saved to your bookmarks.");
    },
  });

  const trackMutation = useMutation({
    mutationFn: () =>
      atlasApi.createApplication({
        opportunity_id: opportunityId,
        status: "planned",
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      setTrackNotice("Added to Applications as 'planned'.");
    },
  });

  if (isLoading) return <div className="page-loading">Loading opportunity...</div>;
  if (error || !opp) {
    return (
      <div className="alert-error">
        {error instanceof ApiError ? error.detail : "Opportunity not found"}
      </div>
    );
  }

  return (
    <div className="stack">
      <div>
        <Link to="/opportunities">&larr; Back to Opportunities</Link>
      </div>

      <div className="card stack">
        <div className="item-header">
          <div>
            <h1>{opp.title}</h1>
            <div className="muted">
              {opp.company_name}
              {opp.location ? ` · ${opp.location}` : ""}
              {opp.posted_date ? ` · Posted ${opp.posted_date}` : ""}
            </div>
          </div>
          <div className="badges">
            {getFreshnessBadge(opp.posted_date) && (
              <span
                className={`badge ${
                  getFreshnessBadge(opp.posted_date)?.tone === "success"
                    ? "badge-success"
                    : ""
                }`}
              >
                {getFreshnessBadge(opp.posted_date)?.label}
              </span>
            )}
            {isCoreEngineeringRole(opp.title) && (
              <span className="badge">Core Engineering</span>
            )}
            <span className="badge">{opp.opportunity_type}</span>
            {opp.work_mode && <span className="badge">{opp.work_mode}</span>}
            {opp.closed_at && <span className="badge badge-danger">Closed</span>}
          </div>
        </div>

        {eligibility && (
          <div className="card sub-card">
            <div className="item-header" style={{ marginBottom: "0.5rem" }}>
              <strong>Am I Eligible?</strong>
              <span
                className={`badge ${
                  eligibility.status === "eligible"
                    ? "badge-success"
                    : eligibility.status === "caution"
                      ? "badge-warn"
                      : "badge-danger"
                }`}
              >
                {eligibility.status === "eligible"
                  ? "Likely Eligible"
                  : eligibility.status === "caution"
                    ? "Check Requirements"
                    : "Eligibility Mismatch"}
              </span>
            </div>
            <ul style={{ margin: 0, paddingLeft: "1.2rem" }}>
              {eligibility.checks.map((c, idx) => (
                <li key={idx}>
                  <strong>{c.label}:</strong> {c.detail}
                </li>
              ))}
            </ul>
          </div>
        )}

        {pulse && (
          <div className="card sub-card">
            <div className="item-header" style={{ marginBottom: "0.35rem" }}>
              <strong>Hiring Pulse &amp; Ghost-Job Check</strong>
              <span
                className={`badge ${
                  pulse.status === "active_hiring"
                    ? "badge-success"
                    : pulse.status === "aging"
                      ? "badge-warn"
                      : pulse.status === "ghost_risk" || pulse.status === "closed"
                        ? "badge-danger"
                        : ""
                }`}
              >
                {pulse.label}
              </span>
            </div>
            <p className="muted" style={{ margin: 0 }}>
              {pulse.detail}
            </p>
          </div>
        )}

        <div className="item-actions">
          <a
            href={opp.application_url}
            target="_blank"
            rel="noreferrer"
            className="btn btn-primary"
          >
            Apply Externally
          </a>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={saveMutation.isPending}
            onClick={() => saveMutation.mutate()}
          >
            Save
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={trackMutation.isPending}
            onClick={() => trackMutation.mutate()}
          >
            Plan to Apply
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={analyzeMutation.isPending}
            onClick={() => analyzeMutation.mutate()}
          >
            {analyzeMutation.isPending ? "Analyzing..." : "Explain My Fit"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={tailorMutation.isPending}
            onClick={() => tailorMutation.mutate()}
          >
            {tailorMutation.isPending ? "Tailoring..." : "Tailor My Resume"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={coverMutation.isPending}
            onClick={() => coverMutation.mutate(undefined)}
          >
            {coverMutation.isPending ? "Writing..." : "Cover Letter & Why Us"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={prepMutation.isPending}
            onClick={() => prepMutation.mutate()}
          >
            {prepMutation.isPending ? "Preparing..." : "Interview Prep"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={backchannelMutation.isPending}
            onClick={() => backchannelMutation.mutate()}
          >
            {backchannelMutation.isPending ? "Loading..." : "Backchannel Playbook"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setShowCopyKit((prev) => !prev)}
          >
            {showCopyKit ? "Hide Quick-Apply Kit" : "Quick-Apply Copy Kit"}
          </button>
        </div>

        {showCopyKit && (() => {
          const allSkills = Array.from(
            new Set([
              ...(profile?.skills ?? []),
              ...(profile?.verified_skills ?? []),
            ]),
          );
          const eduSummary = [
            profile?.education ?? "",
            profile?.graduation_year ? `Class of ${profile.graduation_year}` : "",
          ]
            .filter(Boolean)
            .join(" · ");
          const topRepos = profile?.proof_of_work_summary?.top_repos ?? [];
          const projectsSummary = topRepos
            .slice(0, 4)
            .map(
              (r) =>
                `${r.name}${r.language ? ` (${r.language})` : ""} — ${r.url}${r.description ? `: ${r.description}` : ""}`,
            )
            .join("\n");
          const githubUrl = profile?.github_username
            ? `https://github.com/${profile.github_username}`
            : "";
          const publicCardUrl =
            profile?.is_public && profile?.public_slug
              ? `${window.location.origin}/u/${profile.public_slug}`
              : "";
          const shortBio = [
            user?.full_name ? `${user.full_name}` : "",
            profile?.headline ? `— ${profile.headline}` : "",
            eduSummary ? `(${eduSummary})` : "",
            allSkills.length > 0
              ? `Core skills: ${allSkills.slice(0, 8).join(", ")}.`
              : "",
            topRepos[0]
              ? `Featured project: ${topRepos[0].name} (${topRepos[0].url}).`
              : "",
          ]
            .filter(Boolean)
            .join(" ");

          const kitItems = [
            { label: "Full Name", value: user?.full_name || "" },
            { label: "Email", value: user?.email || "" },
            { label: "Location", value: profile?.location || "" },
            { label: "Headline", value: profile?.headline || "" },
            { label: "Education", value: eduSummary },
            {
              label: "Graduation Year",
              value: profile?.graduation_year ? String(profile.graduation_year) : "",
            },
            {
              label: "Target Roles",
              value: (profile?.target_roles ?? []).join(", "),
            },
            { label: "Work Preference", value: profile?.remote_preference || "" },
            { label: "GitHub URL", value: githubUrl },
            { label: "Portfolio / URL", value: profile?.portfolio_url || "" },
            { label: "Public Card URL", value: publicCardUrl },
            { label: "All Skills", value: allSkills.join(", ") },
            { label: "Top GitHub Projects", value: projectsSummary },
            { label: "Short Intro / Bio", value: shortBio },
          ].filter((item) => item.value);

          const fullBundle = kitItems
            .map((item) => `${item.label}:\n${item.value}`)
            .join("\n\n");

          return (
            <div className="card sub-card stack">
              <div className="item-header">
                <div>
                  <strong>Quick-Apply Form Copy Kit</strong>
                  <div className="muted">
                    1-click copy your full profile, education, skills, and GitHub
                    projects into any external ATS form.
                  </div>
                </div>
                {kitItems.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => {
                      navigator.clipboard?.writeText(fullBundle);
                      setCopiedKitField("__ALL__");
                    }}
                  >
                    {copiedKitField === "__ALL__"
                      ? "Copied Full Kit!"
                      : "Copy All Details"}
                  </button>
                )}
              </div>
              {kitItems.length === 0 ? (
                <div className="muted">
                  Complete your <Link to="/profile">Profile</Link> to populate
                  Quick-Apply fields.
                </div>
              ) : (
                <div className="row-2">
                  {kitItems.map((item) => (
                    <div
                      key={item.label}
                      className="card"
                      style={{
                        padding: "0.75rem 0.9rem",
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: "0.75rem",
                      }}
                    >
                      <div style={{ minWidth: 0, flex: 1 }}>
                        <div style={{ fontSize: "0.82rem", fontWeight: 600 }}>
                          {item.label}
                        </div>
                        <div
                          className="muted"
                          style={{
                            fontSize: "0.82rem",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                            whiteSpace: "nowrap",
                          }}
                          title={item.value}
                        >
                          {item.value}
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        style={{ padding: "0.35rem 0.75rem", fontSize: "0.82rem" }}
                        onClick={() => {
                          navigator.clipboard?.writeText(item.value);
                          setCopiedKitField(item.label);
                        }}
                      >
                        {copiedKitField === item.label ? "Copied!" : "Copy"}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })()}

        {trackNotice && <div className="alert-success">{trackNotice}</div>}
        {trackMutation.error && (
          <div className="alert-error">
            {trackMutation.error instanceof ApiError
              ? trackMutation.error.detail
              : "Could not track application"}
          </div>
        )}

        <div className="stack">
          <div className="item-header">
            <h3 style={{ margin: 0 }}>Role &amp; Company Overview</h3>
            {opp.description && (
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: "0.3rem 0.75rem", fontSize: "0.82rem" }}
                onClick={() => setShowRawDescription((prev) => !prev)}
              >
                {showRawDescription ? "Formatted View" : "Raw Text"}
              </button>
            )}
          </div>
          {!opp.description ? (
            <p className="muted">No description provided.</p>
          ) : showRawDescription ? (
            <p className="pre-wrap">{opp.description}</p>
          ) : (
            <div className="stack">
              {formatJobDescription(opp.description).map((sec, idx) => (
                <div key={idx} className="card sub-card stack" style={{ gap: "0.5rem" }}>
                  <h4 style={{ margin: 0, color: "var(--primary)" }}>
                    {sec.heading}
                  </h4>
                  {sec.paragraphs.map((p, pIdx) => (
                    <p key={pIdx} style={{ margin: 0, lineHeight: 1.6 }}>
                      {p}
                    </p>
                  ))}
                  {sec.bullets.length > 0 && (
                    <ul style={{ margin: "0.25rem 0 0", paddingLeft: "1.25rem", lineHeight: 1.6 }}>
                      {sec.bullets.map((b, bIdx) => (
                        <li key={bIdx} style={{ marginBottom: "0.3rem" }}>
                          {b}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div ref={analysisRef} style={{ scrollMarginTop: "80px" }} />
      {analyzeMutation.error && (
        <div className="alert-error">
          {analyzeMutation.error instanceof ApiError ? (
            <>
              {analyzeMutation.error.detail}
              {analyzeMutation.error.status === 404 && (
                <>
                  {" "}
                  <Link to="/profile">Set up your profile first</Link>.
                </>
              )}
            </>
          ) : (
            "AI analysis failed"
          )}
        </div>
      )}

      {analysis && (
        <div className="card stack">
          <div className="item-header">
            <h2>AI Fit Analysis</h2>
            <span className="badge">
              {analysis.cached ? "Cached" : "Fresh"}
            </span>
          </div>
          <p>{analysis.analysis.summary}</p>
          <div className="row-3">
            <div>
              <h4>Strengths</h4>
              <ul>
                {analysis.analysis.strengths.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
            <div>
              <h4>Gaps</h4>
              <ul>
                {analysis.analysis.gaps.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
            <div>
              <h4>Tailoring Tips</h4>
              <ul>
                {analysis.analysis.tailoring_tips.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
          {analysis.analysis.micro_project && analysis.analysis.micro_project.title && (
            <div className="card stack sub-card">
              <div className="item-header">
                <h3>Weekend Micro-Project Blueprint: {analysis.analysis.micro_project.title}</h3>
                {analysis.analysis.micro_project.estimated_hours && (
                  <span className="badge badge-warn">
                    {analysis.analysis.micro_project.estimated_hours}
                  </span>
                )}
              </div>
              {analysis.analysis.micro_project.skills_covered.length > 0 && (
                <div className="badges">
                  {analysis.analysis.micro_project.skills_covered.map((sk, idx) => (
                    <span key={idx} className="badge badge-success">
                      Closes gap: {sk}
                    </span>
                  ))}
                </div>
              )}
              {analysis.analysis.micro_project.deliverables.length > 0 && (
                <div>
                  <strong>Build Deliverables:</strong>
                  <ul>
                    {analysis.analysis.micro_project.deliverables.map((d, idx) => (
                      <li key={idx}>{d}</li>
                    ))}
                  </ul>
                </div>
              )}
              {analysis.analysis.micro_project.resume_bullet_unlocked && (
                <div>
                  <div className="item-header">
                    <strong>Resume Bullet You&apos;ll Unlock:</strong>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => {
                        navigator.clipboard?.writeText(
                          analysis.analysis.micro_project?.resume_bullet_unlocked ?? "",
                        );
                        setCopiedBullet(true);
                      }}
                    >
                      {copiedBullet ? "Copied!" : "Copy Bullet"}
                    </button>
                  </div>
                  <p style={{ marginTop: "0.25rem" }}>
                    {analysis.analysis.micro_project.resume_bullet_unlocked}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      )}
      <div ref={tailorRef} style={{ scrollMarginTop: "80px" }} />
      {tailorMutation.error && (
        <div className="alert-error">
          {tailorMutation.error instanceof ApiError ? (
            <>
              {tailorMutation.error.detail}
              {(tailorMutation.error.status === 400 ||
                tailorMutation.error.status === 404) && (
                <>
                  {" "}
                  <Link to="/profile">Go to Profile</Link>.
                </>
              )}
            </>
          ) : (
            "Resume tailoring failed"
          )}
        </div>
      )}

      {tailoring && (
        <div className="card stack">
          <div className="item-header">
            <h2>Tailored Resume &amp; Outreach</h2>
            <div className="item-actions">
              <span className="badge">
                {tailoring.cached ? "Cached" : "Fresh"}
              </span>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  openTailoredPrintSheet({
                    fullName: user?.full_name ?? "Candidate",
                    email: user?.email ?? "",
                    headline: profile?.headline ?? null,
                    education: profile?.education ?? null,
                    graduationYear: profile?.graduation_year ?? null,
                    location: profile?.location ?? null,
                    jobTitle: opp.title,
                    bullets: tailoring.tailoring.tailored_bullets,
                    keywords: tailoring.tailoring.keywords_to_highlight,
                    draft: tailoring.tailoring.resume_draft,
                  })
                }
              >
                Print / Save Resume PDF
              </button>
            </div>
          </div>
          <div>
            <h4>Tailored Resume Bullets</h4>
            <ul>
              {tailoring.tailoring.tailored_bullets.map((bullet, idx) => (
                <li key={idx}>{bullet}</li>
              ))}
            </ul>
          </div>
          <div>
            <h4>Verified Keywords to Highlight</h4>
            <div className="badges">
              {tailoring.tailoring.keywords_to_highlight.map((kw, idx) => (
                <span key={idx} className="badge badge-success">
                  {kw}
                </span>
              ))}
            </div>
          </div>
          {(tailoring.tailoring.gap_keywords_not_on_resume?.length ?? 0) > 0 && (
            <div>
              <h4>New JD Keywords (add only if you have experience)</h4>
              <div className="badges">
                {tailoring.tailoring.gap_keywords_not_on_resume?.map((kw, idx) => (
                  <span key={idx} className="badge badge-warn">
                    {kw}
                  </span>
                ))}
              </div>
            </div>
          )}
          <div>
            <div className="item-header">
              <h4>Recruiter / Referral Outreach Note</h4>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  navigator.clipboard?.writeText(tailoring.tailoring.outreach_note);
                  setCopiedNote(true);
                }}
              >
                {copiedNote ? "Copied!" : "Copy Note"}
              </button>
            </div>
            <p className="pre-wrap">{tailoring.tailoring.outreach_note}</p>
          </div>
        </div>
      )}

      <div ref={coverRef} style={{ scrollMarginTop: "80px" }} />
      {coverMutation.error && (
        <div className="alert-error">
          {coverMutation.error instanceof ApiError
            ? coverMutation.error.detail
            : "Cover letter generation failed"}
        </div>
      )}

      {coverLetter && (
        <div className="card stack">
          <div className="item-header">
            <div>
              <h2>Tailored Cover Letter &amp; &ldquo;Why Us?&rdquo;</h2>
              <div className="muted">Subject: {coverLetter.subject_line}</div>
            </div>
            <div className="filters-row">
              <select
                value={coverTone}
                onChange={(e) => {
                  const next = e.target.value as CoverLetterTone;
                  setCoverTone(next);
                  coverMutation.mutate(next);
                }}
              >
                <option value="concise">Tone: Concise</option>
                <option value="technical">Tone: Technical</option>
                <option value="storytelling">Tone: Storytelling</option>
              </select>
            </div>
          </div>

          {coverLetter.key_proof_points.length > 0 && (
            <div className="badges">
              {coverLetter.key_proof_points.map((pt, idx) => (
                <span key={idx} className="badge badge-success">
                  {pt}
                </span>
              ))}
            </div>
          )}

          <div className="card sub-card stack">
            <div className="item-header">
              <strong>
                ATS Form Answer (&ldquo;Why do you want to work here?&rdquo;)
              </strong>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  navigator.clipboard?.writeText(coverLetter.why_us_answer);
                  setCopiedWhyUs(true);
                }}
              >
                {copiedWhyUs ? "Copied!" : "Copy Answer"}
              </button>
            </div>
            <p className="pre-wrap">{coverLetter.why_us_answer}</p>
          </div>

          <div className="card sub-card stack">
            <div className="item-header">
              <strong>Full Cover Letter</strong>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  navigator.clipboard?.writeText(coverLetter.cover_letter);
                  setCopiedCover(true);
                }}
              >
                {copiedCover ? "Copied!" : "Copy Cover Letter"}
              </button>
            </div>
            <p className="pre-wrap">{coverLetter.cover_letter}</p>
          </div>
        </div>
      )}

      <div ref={prepRef} style={{ scrollMarginTop: "80px" }} />
      {prepMutation.error && (
        <div className="alert-error">
          {prepMutation.error instanceof ApiError ? (
            <>
              {prepMutation.error.detail}
              {prepMutation.error.status === 404 && (
                <>
                  {" "}
                  <Link to="/profile">Set up your profile first</Link>.
                </>
              )}
            </>
          ) : (
            "Interview prep failed"
          )}
        </div>
      )}

      {interviewPrep && (
        <div className="card stack">
          <div className="item-header">
            <h2>Stream-Specific Interview Prep</h2>
            <span className="badge">
              {interviewPrep.cached ? "Cached" : "Fresh"}
            </span>
          </div>
          {interviewPrep.prep.focus_areas.length > 0 && (
            <div>
              <h4>Focus Areas</h4>
              <div className="badges">
                {interviewPrep.prep.focus_areas.map((area, idx) => (
                  <span key={idx} className="badge">
                    {area}
                  </span>
                ))}
              </div>
            </div>
          )}
          <div>
            <div className="item-header" style={{ marginBottom: "0.75rem" }}>
              <h4 style={{ margin: 0 }}>Practice Questions</h4>
              <div className="badges">
                {(["all", "easy", "medium", "advanced"] as const).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    className={`btn ${prepDifficulty === lvl ? "btn-primary" : "btn-secondary"}`}
                    style={{ padding: "0.3rem 0.75rem", fontSize: "0.82rem" }}
                    onClick={() => setPrepDifficulty(lvl)}
                  >
                    {lvl === "all"
                      ? `All (${interviewPrep.prep.questions.length})`
                      : `${lvl[0].toUpperCase()}${lvl.slice(1)} (${
                          interviewPrep.prep.questions.filter(
                            (q) => (q.difficulty ?? "medium") === lvl,
                          ).length
                        })`}
                  </button>
                ))}
              </div>
            </div>
            <div className="stack">
              {interviewPrep.prep.questions
                .filter(
                  (q) =>
                    prepDifficulty === "all" ||
                    (q.difficulty ?? "medium") === prepDifficulty,
                )
                .map((q, idx) => (
                  <PracticeQuestionCard
                    key={`${q.question.slice(0, 24)}-${idx}`}
                    opportunityId={opportunityId}
                    q={q}
                  />
                ))}
            </div>
          </div>
          {interviewPrep.prep.gap_closing_plan.length > 0 && (
            <div className="stack">
              <h4 style={{ margin: 0 }}>Detailed Gap-Closing Prep Plan</h4>
              <div className="stack">
                {interviewPrep.prep.gap_closing_plan.map((step, idx) => (
                  <div key={idx} className="card sub-card stack">
                    <div className="item-header">
                      <strong>{step.topic}</strong>
                      {step.timeframe && (
                        <span className="badge badge-warn">{step.timeframe}</span>
                      )}
                    </div>
                    <p style={{ margin: 0 }}>{step.action}</p>
                    {step.deliverable && (
                      <div className="muted" style={{ fontSize: "0.9rem" }}>
                        <strong>Deliverable:</strong> {step.deliverable}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <div ref={backchannelRef} style={{ scrollMarginTop: "80px" }} />
      {backchannel && (
        <div className="card stack">
          <div className="item-header">
            <h2>Bypass the Black Hole: {backchannel.company_name} Playbook</h2>
            <span className="badge badge-success">Direct Outreach</span>
          </div>
          <div>
            <h4>Who to Reach Out To</h4>
            <div className="stack">
              {backchannel.targets.map((t, idx) => (
                <div key={idx} className="card sub-card item-header">
                  <div>
                    <strong>{t.role_title}</strong>
                    <div className="muted" style={{ fontSize: "0.9rem" }}>
                      {t.why_reach_out}
                    </div>
                  </div>
                  <div className="item-actions">
                    <a
                      href={t.linkedin_search_url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-primary"
                    >
                      Find on LinkedIn
                    </a>
                    {t.xray_search_url && (
                      <a
                        href={t.xray_search_url}
                        target="_blank"
                        rel="noreferrer"
                        className="btn btn-secondary"
                      >
                        Google X-Ray
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div>
            <div className="item-header">
              <h4>Project-Backed LinkedIn DM (&lt;300 chars)</h4>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  navigator.clipboard?.writeText(backchannel.linkedin_dm);
                  setCopiedDm(true);
                }}
              >
                {copiedDm ? "Copied!" : "Copy DM"}
              </button>
            </div>
            <p className="pre-wrap">{backchannel.linkedin_dm}</p>
          </div>
          <div>
            <div className="item-header">
              <h4>Cold Email ({backchannel.cold_email_subject})</h4>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  navigator.clipboard?.writeText(
                    `Subject: ${backchannel.cold_email_subject}\n\n${backchannel.cold_email_body}`,
                  );
                  setCopiedEmail(true);
                }}
              >
                {copiedEmail ? "Copied!" : "Copy Email"}
              </button>
            </div>
            <p className="pre-wrap">{backchannel.cold_email_body}</p>
          </div>
        </div>
      )}
    </div>
  );
}
