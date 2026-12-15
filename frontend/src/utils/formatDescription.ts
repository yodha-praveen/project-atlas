export interface FormattedJdSection {
  heading: string;
  paragraphs: string[];
  bullets: string[];
}

const KNOWN_HEADINGS = [
  "About the Company",
  "About Us",
  "Company Overview",
  "Who We Are",
  "Our Mission",
  "About the Role",
  "About the Opportunity",
  "Role Overview",
  "Job Description",
  "Job Summary",
  "Position Summary",
  "The Role",
  "Key Responsibilities",
  "What You'll Do",
  "What You Will Do",
  "Your Impact",
  "Responsibilities",
  "Duties",
  "Required Qualifications",
  "Minimum Qualifications",
  "What We're Looking For",
  "Who You Are",
  "Requirements",
  "Qualifications",
  "Technical Skills",
  "Required Skills",
  "Preferred Qualifications",
  "Nice to Have",
  "Bonus Points",
  "What We Offer",
  "Benefits & Perks",
  "Compensation & Benefits",
  "Why Join Us",
  "Benefits",
  "Perks",
  "Compensation",
];

const HEADING_PATTERN = new RegExp(
  `(?:^|\\n|\\s{1,2})(?=(?:${KNOWN_HEADINGS.map((h) =>
    h.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
  ).join("|")})(?:\\s*:|\\s+))`,
  "gi",
);

function splitIntoReadableParagraphs(text: string): string[] {
  const trimmed = text.trim();
  if (!trimmed) return [];
  if (trimmed.length <= 360) return [trimmed];

  const sentences = trimmed.match(/[^.!?]+[.!?]+(?:\s+|$)|[^.!?]+$/g) ?? [trimmed];
  const paragraphs: string[] = [];
  let bucket = "";
  let sentenceCount = 0;

  for (const s of sentences) {
    const clean = s.trim();
    if (!clean) continue;
    bucket = bucket ? `${bucket} ${clean}` : clean;
    sentenceCount += 1;
    if (sentenceCount >= 3 || bucket.length >= 340) {
      paragraphs.push(bucket);
      bucket = "";
      sentenceCount = 0;
    }
  }
  if (bucket) paragraphs.push(bucket);
  return paragraphs;
}

export function formatJobDescription(raw: string): FormattedJdSection[] {
  const normalized = raw.replace(/\r\n/g, "\n").trim();
  if (!normalized) return [];

  // Insert section breaks before known inline headings when text was flattened
  const withSectionBreaks = normalized.replace(HEADING_PATTERN, "\n\n");
  // Split inline bullet markers (" • " or " - " after sentence/colon) onto new lines
  const withBullets = withSectionBreaks
    .replace(/\s+•\s+/g, "\n• ")
    .replace(/:\s+-\s+/g, ":\n- ");

  const lines = withBullets.split("\n").map((l) => l.trim()).filter(Boolean);
  const sections: FormattedJdSection[] = [];
  let current: FormattedJdSection = {
    heading: "Role & Company Overview",
    paragraphs: [],
    bullets: [],
  };

  for (const line of lines) {
    const matchedHeading = KNOWN_HEADINGS.find((h) => {
      const lowerLine = line.toLowerCase();
      const lowerH = h.toLowerCase();
      return (
        lowerLine === lowerH ||
        lowerLine === `${lowerH}:` ||
        lowerLine.startsWith(`${lowerH}: `) ||
        lowerLine.startsWith(`${lowerH} `)
      );
    });

    if (matchedHeading) {
      const remainder = line
        .slice(matchedHeading.length)
        .replace(/^[:\s-]+/, "")
        .trim();
      if (current.paragraphs.length > 0 || current.bullets.length > 0) {
        sections.push(current);
      }
      current = {
        heading: matchedHeading,
        paragraphs: [],
        bullets: [],
      };
      if (remainder) {
        current.paragraphs.push(...splitIntoReadableParagraphs(remainder));
      }
      continue;
    }

    if (/^(?:[•*\-–]|\d+[.)])\s+/.test(line)) {
      const cleanedBullet = line.replace(/^(?:[•*\-–]|\d+[.)])\s+/, "").trim();
      if (cleanedBullet) current.bullets.push(cleanedBullet);
    } else {
      current.paragraphs.push(...splitIntoReadableParagraphs(line));
    }
  }

  if (current.paragraphs.length > 0 || current.bullets.length > 0) {
    sections.push(current);
  }

  return sections;
}
