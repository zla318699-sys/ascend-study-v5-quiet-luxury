import { QueryClientProvider } from "@tanstack/react-query";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Suspense } from "react";
import { useTranslation } from "react-i18next";
import { createBrowserRouter, Navigate, Outlet, useLocation, useRouteError, type RouteObject } from "react-router";
import { RouterProvider } from "react-router/dom";
import { ApiError, forgetToken } from "@/api/client";
import { queries, whenExpired } from "@/api/query";
import { sessionQuery, type Role } from "@/api/session";
import { Button, ButtonLink } from "@/ds/button";
import { Empty, ErrorState, Page } from "@/ds/layout";
import { homeOf } from "./paths";
import { Mark, Shell, type Handle } from "./shell/Shell";

const quiet: Handle = { quiet: true };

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
  { path: "study", lazy: () => import("@/features/learn/Studio") },
  { path: "study/:sessionId", handle: quiet, lazy: () => import("@/features/learn/Session") },
  { path: "universe/:subjectId?", lazy: () => import("@/features/learn/Universe") },
  { path: "questions", lazy: () => import("@/features/learn/Questions") },
  { path: "practice", lazy: () => import("@/features/learn/Practice") },
  { path: "mistakes", lazy: () => import("@/features/learn/Mistakes") },
  { path: "memory", lazy: () => import("@/features/memory/Memory") },
  { path: "memory/review", handle: quiet, lazy: () => import("@/features/memory/Review") },
  { path: "memory/mindmap/:subjectId", lazy: () => import("@/features/memory/Mindmap") },
  { path: "memory/palace", lazy: () => import("@/features/memory/Palace") },
  { path: "memory/history/:conceptId", lazy: () => import("@/features/memory/History") },
  { path: "exams", lazy: () => import("@/features/exams/Exams") },
  { path: "exams/new", lazy: () => import("@/features/exams/NewExam") },
  { path: "exams/attempts/:attemptId", handle: quiet, lazy: () => import("@/features/exams/Attempt") },
  { path: "exams/attempts/:attemptId/result", lazy: () => import("@/features/exams/Result") },
  { path: "exams/rescue/:subjectId?", lazy: () => import("@/features/exams/Rescue") },
  { path: "plan", lazy: () => import("@/features/plan/Plan") },
  { path: "plan/availability", lazy: () => import("@/features/plan/Availability") },
  { path: "plan/exam-dates", lazy: () => import("@/features/plan/ExamDates") },
  { path: "classes", lazy: () => import("@/features/plan/MyClasses") },
  { path: "cortex", lazy: () => import("@/features/cortex/Cortex") },
  { path: "cortex/decisions", lazy: () => import("@/features/cortex/Decisions") },
  { path: "cortex/strategy", lazy: () => import("@/features/cortex/Strategy") },
  { path: "achievements", lazy: () => import("@/features/account/Achievements") },
  { path: "room", lazy: () => import("@/features/room/Room") },
];

const everyone: RouteObject[] = [
  { path: "concepts/:conceptId", lazy: () => import("@/features/learn/Concept") },
  { path: "library", lazy: () => import("@/features/library/Library") },
  { path: "library/search", lazy: () => import("@/features/library/Search") },
  { path: "library/:documentId", lazy: () => import("@/features/library/Reader") },
  { path: "notes", lazy: () => import("@/features/library/Notes") },
  { path: "labs", lazy: () => import("@/features/labs/Labs") },
  { path: "labs/:labId/:scenarioId?", lazy: () => import("@/features/labs/Lab") },
  { path: "settings", lazy: () => import("@/features/account/Settings") },
  { path: "more", lazy: () => import("@/features/account/More") },
  { path: "*", Component: Missing },
];

const studio: RouteObject[] = [
  { path: "studio", lazy: () => import("@/features/studio/Dashboard") },
  { path: "studio/classes", lazy: () => import("@/features/studio/Classes") },
  { path: "studio/classes/:classId", lazy: () => import("@/features/studio/ClassRoom") },
  { path: "studio/learners/:learnerId", lazy: () => import("@/features/studio/Learner") },
  { path: "studio/assignments", lazy: () => import("@/features/studio/Assignments") },
  { path: "studio/assignments/:assignmentId", lazy: () => import("@/features/studio/Assignment") },
  { path: "studio/questions", lazy: () => import("@/features/studio/QuestionBank") },
  { path: "studio/questions/new", lazy: () => import("@/features/studio/QuestionEditor") },
  { path: "studio/questions/:questionId", lazy: () => import("@/features/studio/QuestionEditor") },
  { path: "studio/content/:subjectId?", lazy: () => import("@/features/studio/Content") },
  { path: "studio/exams/new", lazy: () => import("@/features/studio/ExamBuilder") },
  { path: "studio/reviews", lazy: () => import("@/features/studio/Reviews") },
];

const institution: RouteObject[] = [
  { path: "institution", lazy: () => import("@/features/studio/Institution") },
  { path: "institution/members", lazy: () => import("@/features/studio/Members") },
  { path: "institution/classes", lazy: () => import("@/features/studio/Classes") },
  { path: "institution/departments", lazy: () => import("@/features/studio/Departments") },
  { path: "institution/schedule", lazy: () => import("@/features/studio/Schedule") },
  { path: "institution/audit", lazy: () => import("@/features/studio/Audit") },
  { path: "institution/settings", lazy: () => import("@/features/studio/Tenant") },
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

