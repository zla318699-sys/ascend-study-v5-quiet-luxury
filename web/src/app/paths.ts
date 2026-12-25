import type { Role } from "@/api/session";
import type { Schemas } from "@/api/client";

type Target = Schemas["Target"];
type Kind = Schemas["Recommendation"]["kind"];
type Page = Schemas["OpenPage"]["page"];

export const homeOf = (role: Role): string => (role === "student" ? "/" : role === "teacher" ? "/studio" : "/institution");

export const labPath = (lab?: string | null, scenario?: string | null, concept?: string | null): string =>
  lab ? `/labs/${lab}${scenario ? `/${scenario}` : ""}${concept ? `?concept=${concept}` : ""}` : "/labs";

export const studyPath = (concept: string, extra: Record<string, string> = {}): string =>
  `/study?${new URLSearchParams({ concept, ...extra })}`;

/** Where a piece of advice leads. Every kind has a destination, so no suggestion is a dead end. */
export function advicePath(kind: Kind, target: Target): string {
  switch (kind) {
    case "learn_next":
    case "one_more_day":
      return target.concept_id ? studyPath(target.concept_id, kind === "one_more_day" ? { mode: "revision" } : {}) : "/universe";
    case "review_due":
      return "/memory/review";
    case "set_availability":
      return "/plan/availability";
    case "set_exam_dates":
      return "/plan/exam-dates";
    case "build_plan":
      return "/plan";
    case "take_mock":
      return target.subject_id ? `/exams?subject=${target.subject_id}` : "/exams";
    case "confirm_mistake":
    case "repair_mistake":
      return target.mistake_id ? `/mistakes?open=${target.mistake_id}` : "/mistakes";
    case "see_it":
      return target.concept_id ? `/concepts/${target.concept_id}?view=figure` : "/universe";
    case "try_lab":
      return labPath(target.lab_id, target.scenario_id, target.concept_id);
    case "slow_down":
    case "trust_yourself":
      return "/practice";
    case "accuracy_up":
    case "accuracy_down":
      return "/cortex";
  }
}

export function nextPath(next: Schemas["NextAction"]): string {
  const { target } = next;
  switch (next.kind) {
    case "running_exam":
      return `/exams/attempts/${next.exam_attempt_id}`;
    case "continue_session":
      return `/study/${next.session_id}`;
    case "review":
      return "/memory/review";
    case "assignment":
      if (target.lab_id) return labPath(target.lab_id, target.scenario_id);
      return target.concept_id ? studyPath(target.concept_id) : "/classes";
    case "learn":
      return target.concept_id ? studyPath(target.concept_id) : "/universe";
    case "plan":
      return "/plan/availability";
    case "explore":
      return "/universe";
  }
}

export function pagePath(page: Page, subject?: string | null, lab?: string | null): string {
  switch (page) {
    case "home":
      return "/";
    case "planner":
      return "/plan";
    case "mindmap":
      return subject ? `/memory/mindmap/${subject}` : "/memory?tab=maps";
    case "palace":
      return "/memory/palace";
    case "labs":
      return labPath(lab);
    case "universe":
      return subject ? `/universe/${subject}` : "/universe";
    case "library":
      return subject ? `/library?subject=${subject}` : "/library";
    case "exams":
      return subject ? `/exams?subject=${subject}` : "/exams";
    default:
      return `/${page}`;
  }
}
