import {
  BookOpenText, Brain, Building2, CalendarClock, CalendarDays, CircleQuestionMark, ClipboardCheck, ClipboardList, Compass, FilePenLine,
  FlaskConical, House, IdCard, LayoutGrid, LibraryBig, Network, NotebookPen, ScrollText, Settings2, UsersRound, Waypoints, type LucideIcon,
} from "lucide-react";
import type { Role } from "@/api/session";
import type { Words } from "@/i18n";

export interface Place {
  to: string;
  label: keyof Words["shell"]["nav"];
  icon: LucideIcon;
  /** Paths that belong to this place although they live elsewhere. */
  also?: string[];
}

const home: Place = { to: "/", label: "home", icon: House };
const library: Place = { to: "/library", label: "library", icon: LibraryBig, also: ["/notes"] };
const settings: Place = { to: "/settings", label: "settings", icon: Settings2 };

export const STUDENT: Place[] = [
  home,
  { to: "/study", label: "study", icon: BookOpenText, also: ["/practice", "/questions", "/room"] },
  { to: "/universe", label: "universe", icon: Waypoints, also: ["/concepts"] },
  library,
  { to: "/labs", label: "labs", icon: FlaskConical },
  { to: "/memory", label: "memory", icon: Brain, also: ["/achievements"] },
  { to: "/exams", label: "exams", icon: FilePenLine, also: ["/mistakes"] },
  { to: "/plan", label: "plan", icon: CalendarDays, also: ["/classes"] },
  { to: "/cortex", label: "cortex", icon: Compass },
];

const TEACHER: Place[] = [
  { to: "/studio", label: "dashboard", icon: House },
  { to: "/studio/classes", label: "classes", icon: UsersRound, also: ["/studio/learners"] },
  { to: "/studio/assignments", label: "assignments", icon: ClipboardList, also: ["/studio/exams"] },
  { to: "/studio/questions", label: "questions", icon: CircleQuestionMark },
  { to: "/studio/content", label: "content", icon: NotebookPen },
  { to: "/studio/reviews", label: "reviews", icon: ClipboardCheck },
  library,
  { to: "/labs", label: "labs", icon: FlaskConical },
];

const INSTITUTION: Place[] = [
  { to: "/institution", label: "dashboard", icon: House },
  { to: "/institution/members", label: "members", icon: IdCard, also: ["/studio/learners"] },
  { to: "/institution/classes", label: "classes", icon: UsersRound, also: ["/studio/classes"] },
  { to: "/institution/schedule", label: "schedule", icon: CalendarClock },
  { to: "/institution/departments", label: "departments", icon: Network },
  { to: "/studio/content", label: "content", icon: NotebookPen, also: ["/studio/questions"] },
  library,
  { to: "/institution/audit", label: "audit", icon: ScrollText },
  { to: "/institution/settings", label: "institution", icon: Building2 },
];

export const placesFor = (role: Role): Place[] => (role === "student" ? STUDENT : role === "teacher" ? TEACHER : INSTITUTION);

/** Five thumbs' worth on a phone. Everything else is one tap away under "More". */
export function pocketFor(role: Role): Place[] {
  const more: Place = { to: "/more", label: "more", icon: LayoutGrid };
  if (role === "student") {
    const pick = (to: string) => STUDENT.find((place) => place.to === to) ?? home;
    return [home, { ...library, label: "materials", also: ["/notes", "/universe", "/concepts"] }, pick("/study"), pick("/plan"), more];
  }
  return [...placesFor(role).slice(0, 4), more];
}

export const extras = { settings, more: { to: "/more", label: "more", icon: LayoutGrid } satisfies Place };

export function isAt(place: Place, path: string, places: Place[]): boolean {
  const within = (root: string) => path === root || path.startsWith(`${root}/`);
  const longer = places.some((other) => other !== place && other.to.length > place.to.length && other.to.startsWith(place.to) && within(other.to));
  if (place.to === "/") return path === "/";
  return (within(place.to) && !longer) || Boolean(place.also?.some(within) && !places.some((other) => other !== place && within(other.to)));
}
