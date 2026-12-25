import { QueryClientProvider } from "@tanstack/react-query";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Suspense } from "react";
import { useTranslation } from "react-i18next";
import { createBrowserRouter, Navigate, Outlet, useLocation, useRouteError, type RouteObject } from "react-router";
import { RouterProvider } from "react-router/dom";
import { ApiError, forgetToken } from "@/api/client";
import { queries, whenExpired } from "@/api/query";
import { sessionQuery, type Role } from "@/api/session";
import { need, type Pack } from "@/i18n";
import { Button, ButtonLink } from "@/ds/button";
import { Empty, ErrorState, Page } from "@/ds/layout";
import { homeOf } from "./paths";
import { Mark, Shell, type Handle } from "./shell/Shell";

const quiet: Handle = { quiet: true };

/** A screen's code and its words arrive together. */
const screen = <Module extends object>(pack: Pack, load: () => Promise<Module>) => async () => (await Promise.all([load(), need(pack)]))[0];

function Waiting() {
  const { t } = useTranslation();
  return (
    <div role="status" className="grid min-h-dvh place-items-center">
      <Mark className="h-20 w-14 animate-pulse calm:animate-none" />
      <span className="sr-only">{t("common.loading")}</span>
    </div>
  );
}

/** Signed in, own password chosen, workspace chosen: only then do the screens inside open. */
function Signed() {
  const { data } = useSuspenseQuery(sessionQuery);
  const { pathname, search } = useLocation();
  if (!data) return <Navigate to="/login" replace state={{ from: pathname + search }} />;
  if (data.must_change_password) return <Navigate to="/password" replace />;
  if (!data.active_membership_id) return <Navigate to="/workspaces" replace />;
  return <Shell />;
}

/** The server refuses anyway; this only spares people a screen that could never load for them. */
function Only({ roles }: { roles: Role[] }) {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const { data } = useSuspenseQuery(sessionQuery);
  const role = data?.memberships.find((item) => item.membership_id === data.active_membership_id)?.role;
  if (!role || roles.includes(role)) return <Outlet />;
  if (pathname === "/") return <Navigate to={homeOf(role)} replace />;
  return (
    <Page title={t("common.error.denied")} hideTitle>
      <Empty title={t("common.error.denied")} body={t("common.error.deniedBody")} action={<ButtonLink to={homeOf(role)}>{t("common.do.goHome")}</ButtonLink>} />
    </Page>
  );
}

function Missing() {
  const { t } = useTranslation();
  return (
    <Page title={t("common.error.missing")} hideTitle>
      <ErrorState error={new ApiError(404, { code: "not_found" })} />
    </Page>
  );
}

function Broken() {
  const { t } = useTranslation();
  const error = useRouteError();
  if (error instanceof ApiError) return <div className="p-6"><ErrorState error={error} onRetry={() => location.reload()} /></div>;
  return (
    <div role="alert" className="p-6">
      <Empty title={t("common.error.crash")} body={t("common.error.crashBody")} action={<Button onClick={() => location.reload()}>{t("common.do.retry")}</Button>} />
    </div>
  );
}

const student: RouteObject[] = [
  { index: true, lazy: () => import("@/features/home/Home") },
  { path: "study", lazy: screen("learn", () => import("@/features/learn/Studio")) },
  { path: "study/:sessionId", handle: quiet, lazy: screen("learn", () => import("@/features/learn/Session")) },
  { path: "universe/:subjectId?", lazy: screen("learn", () => import("@/features/learn/Universe")) },
  { path: "questions", lazy: screen("learn", () => import("@/features/learn/Questions")) },
  { path: "practice", lazy: screen("learn", () => import("@/features/learn/Practice")) },
  { path: "mistakes", lazy: screen("learn", () => import("@/features/learn/Mistakes")) },
  { path: "memory", lazy: screen("learn", () => import("@/features/memory/Memory")) },
  { path: "memory/review", handle: quiet, lazy: screen("learn", () => import("@/features/memory/Review")) },
  { path: "memory/mindmap/:subjectId", lazy: screen("learn", () => import("@/features/memory/Mindmap")) },
  { path: "memory/palace", lazy: screen("learn", () => import("@/features/memory/Palace")) },
  { path: "memory/history/:conceptId", lazy: screen("learn", () => import("@/features/memory/History")) },
  { path: "exams", lazy: screen("learn", () => import("@/features/exams/Exams")) },
  { path: "exams/new", lazy: screen("learn", () => import("@/features/exams/NewExam")) },
  { path: "exams/attempts/:attemptId", handle: quiet, lazy: screen("learn", () => import("@/features/exams/Attempt")) },
  { path: "exams/attempts/:attemptId/result", lazy: screen("learn", () => import("@/features/exams/Result")) },
  { path: "exams/rescue/:subjectId?", lazy: screen("learn", () => import("@/features/exams/Rescue")) },
  { path: "plan", lazy: screen("learn", () => import("@/features/plan/Plan")) },
  { path: "plan/availability", lazy: screen("learn", () => import("@/features/plan/Availability")) },
  { path: "plan/exam-dates", lazy: screen("learn", () => import("@/features/plan/ExamDates")) },
  { path: "classes", lazy: screen("learn", () => import("@/features/plan/MyClasses")) },
  { path: "cortex", lazy: screen("learn", () => import("@/features/cortex/Cortex")) },
  { path: "cortex/decisions", lazy: screen("learn", () => import("@/features/cortex/Decisions")) },
  { path: "cortex/strategy", lazy: screen("learn", () => import("@/features/cortex/Strategy")) },
  { path: "notes", lazy: screen("learn", () => import("@/features/library/Notes")) },
  { path: "achievements", lazy: screen("learn", () => import("@/features/account/Achievements")) },
  { path: "room", lazy: screen("learn", () => import("@/features/room/Room")) },
];

const everyone: RouteObject[] = [
  { path: "concepts/:conceptId", lazy: screen("learn", () => import("@/features/learn/Concept")) },
  { path: "library", lazy: screen("learn", () => import("@/features/library/Library")) },
  { path: "library/search", lazy: screen("learn", () => import("@/features/library/Search")) },
  { path: "library/:documentId", lazy: screen("learn", () => import("@/features/library/Reader")) },
  { path: "labs", lazy: screen("learn", () => import("@/features/labs/Labs")) },
  { path: "labs/:labId/:scenarioId?", lazy: screen("learn", () => import("@/features/labs/Lab")) },
  { path: "settings", lazy: screen("learn", () => import("@/features/account/Settings")) },
  { path: "more", lazy: screen("learn", () => import("@/features/account/More")) },
  { path: "*", Component: Missing },
];

const studio: RouteObject[] = [
  { path: "studio", lazy: screen("staff", () => import("@/features/studio/Dashboard")) },
  { path: "studio/classes", lazy: screen("staff", () => import("@/features/studio/Classes")) },
  { path: "studio/classes/:classId", lazy: screen("staff", () => import("@/features/studio/ClassRoom")) },
  { path: "studio/learners/:learnerId", lazy: screen("staff", () => import("@/features/studio/Learner")) },
  { path: "studio/assignments", lazy: screen("staff", () => import("@/features/studio/Assignments")) },
  { path: "studio/assignments/:assignmentId", lazy: screen("staff", () => import("@/features/studio/Assignment")) },
  { path: "studio/questions", lazy: screen("staff", () => import("@/features/studio/QuestionBank")) },
  { path: "studio/questions/new", lazy: screen("staff", () => import("@/features/studio/QuestionEditor")) },
  { path: "studio/questions/:questionId", lazy: screen("staff", () => import("@/features/studio/QuestionEditor")) },
  { path: "studio/content/:subjectId?", lazy: screen("staff", () => import("@/features/studio/Content")) },
  { path: "studio/exams/new", lazy: screen("staff", () => import("@/features/studio/ExamBuilder")) },
  { path: "studio/reviews", lazy: screen("staff", () => import("@/features/studio/Reviews")) },
];

const institution: RouteObject[] = [
  { path: "institution", lazy: screen("staff", () => import("@/features/studio/Institution")) },
  { path: "institution/members", lazy: screen("staff", () => import("@/features/studio/Members")) },
  { path: "institution/classes", lazy: screen("staff", () => import("@/features/studio/Classes")) },
  { path: "institution/departments", lazy: screen("staff", () => import("@/features/studio/Departments")) },
  { path: "institution/schedule", lazy: screen("staff", () => import("@/features/studio/Schedule")) },
  { path: "institution/audit", lazy: screen("staff", () => import("@/features/studio/Audit")) },
  { path: "institution/settings", lazy: screen("staff", () => import("@/features/studio/Tenant")) },
];

const router = createBrowserRouter([
  {
    ErrorBoundary: Broken,
    HydrateFallback: Waiting,
    children: [
      { path: "login", lazy: () => import("@/features/auth/Login") },
      { path: "workspaces", lazy: () => import("@/features/auth/Workspaces") },
      { path: "password", lazy: () => import("@/features/auth/Password") },
      { path: "install", lazy: () => import("@/features/auth/Install") },
      {
        path: "/",
        Component: Signed,
        children: [
          {
            ErrorBoundary: Broken,
            children: [
              { Component: () => <Only roles={["student"]} />, children: student },
              { Component: () => <Only roles={["teacher", "institution_admin", "owner"]} />, children: studio },
              { Component: () => <Only roles={["institution_admin", "owner"]} />, children: institution },
              ...everyone,
            ],
          },
        ],
      },
    ],
  },
]);

whenExpired(() => {
  if (router.state.location.pathname === "/login") return;
  const { pathname, search } = router.state.location;
  forgetToken();
  queries.clear();
  void router.navigate("/login?reason=expired", { state: { from: pathname + search } });
});

export function App() {
  return (
    <QueryClientProvider client={queries}>
      <Suspense fallback={<Waiting />}>
        <RouterProvider router={router} />
      </Suspense>
    </QueryClientProvider>
  );
}

