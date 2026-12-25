import { useQuery } from "@tanstack/react-query";
import { NotebookPen, Pause, X } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router";
import { universeQuery } from "@/api/queries";
import { Mark } from "@/app/shell/Shell";
import { studyPath } from "@/app/paths";
import { Button, ButtonLink, IconButton } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Dialog } from "@/ds/dialog";
import { DemoTag, Empty, Loaded, Skeleton } from "@/ds/layout";
import { Niche } from "@/features/home/Arcade";
import { useFormat, useTitle } from "@/i18n/format";
import { NoteDialog } from "./question/NoteDialog";
import { sessionByIdQuery, useElapsed, useSessionMoves, type Session } from "./session/data";
import { Path } from "./session/Path";
import { isWide, StepView } from "./session/Steps";

export function Component() {
  const { sessionId = "" } = useParams();
  const query = useQuery(sessionByIdQuery(sessionId));
  return (
    <Loaded query={query} skeleton={<div className="mx-auto grid max-w-2xl gap-5 px-4 pt-28"><Skeleton className="h-12" /><Skeleton className="h-72" /></div>}>
      {(session) => <Running session={session} updatedAt={query.dataUpdatedAt} />}
    </Loaded>
  );
}

function Running({ session, updatedAt }: { session: Session; updatedAt: number }) {
  const { t } = useTranslation();
  const title = useTitle();
  const navigate = useNavigate();
  const moves = useSessionMoves(session);
  const [leaving, setLeaving] = useState(false);
  const [writing, setWriting] = useState(false);
  const open = session.status === "active" || session.status === "paused";
  const name = title(session.concept.title);
  return (
    <div className="min-h-dvh">
      <title>{`${name} | ASCEND STUDY`}</title>
      <header className="sticky top-0 z-30 border-b border-line bg-canvas/95">
        <div className="mx-auto flex min-h-16 max-w-7xl items-center gap-3 px-3 sm:px-6">
          {open ? <IconButton icon={X} label={t("session.exit")} onClick={() => setLeaving(true)} /> : <Mark className="h-10 w-7" />}
          <div className="min-w-0 flex-1">
            <p className="truncate font-semibold">{name}</p>
            <p className="truncate text-xs text-muted">{title(session.subject_title)}، {t(`common.mode.${session.mode}`)}</p>
          </div>
          <span className="hidden sm:block"><DemoTag show={session.concept.synthetic} /></span>
          {open && session.rules.timer ? <Clock session={session} updatedAt={updatedAt} /> : null}
          {open ? (
            <>
              <IconButton icon={NotebookPen} label={t("session.noteAdd")} onClick={() => setWriting(true)} />
              <IconButton icon={Pause} label={t("session.pause")} disabled={session.status === "paused"} onClick={() => moves.pause.mutate()} />
            </>
          ) : null}
        </div>
        <div className="px-4 pb-2 lg:hidden"><Path step={session.step} /></div>
      </header>
      <div className={cx("mx-auto max-w-7xl px-4 pt-8 sm:px-6 lg:grid lg:grid-cols-[9rem_minmax(0,1fr)] lg:gap-10 lg:pt-12", !isWide(session) && "xl:grid-cols-[9rem_minmax(0,1fr)_19rem]")}>
        <aside className="hidden lg:block"><div className="sticky top-28"><Path step={session.step} /></div></aside>
        {session.status === "paused" ? (
          <Empty
            title={t("session.paused")} body={t("session.pausedBody", { step: t(`session.step.${session.step}`) })}
            action={<><Button tone="primary" size="lg" busy={moves.resume.isPending} onClick={() => moves.resume.mutate()}>{t("session.resume")}</Button><ButtonLink to="/" size="lg">{t("common.do.goHome")}</ButtonLink></>}
          />
        ) : session.status === "abandoned" ? (
          <Empty title={t("session.closed")} body={t("session.closedBody")} action={<ButtonLink tone="primary" to={studyPath(session.concept.id)}>{t("session.again")}</ButtonLink>} />
        ) : (
          <StepView key={`${session.step}-${session.question_number}`} session={session} moves={moves} />
        )}
        {isWide(session) || session.step === "done" ? null : <Beside session={session} />}
      </div>
      <Dialog
        open={leaving} onClose={() => setLeaving(false)} title={t("session.leaveTitle")}
        footer={
          <>
            <Button tone="danger" busy={moves.end.isPending} onClick={() => moves.end.mutate(undefined, { onSuccess: () => void navigate("/study") })}>{t("session.end")}</Button>
            <Button tone="primary" busy={moves.pause.isPending} onClick={() => moves.pause.mutate(undefined, { onSuccess: () => void navigate("/") })}>{t("session.pause")}</Button>
          </>
        }
      >
        <p className="text-muted">{t("session.leaveBody")}</p>
      </Dialog>
      <NoteDialog open={writing} onClose={() => setWriting(false)} title={t("session.noteTitle", { title: name })} about={{ concept_id: session.concept.id, subject_id: session.concept.subject_id }} />
    </div>
  );
}

/** The subject's own niche keeps the learner company, and its lantern grows with every phase behind them. */
function Beside({ session }: { session: Session }) {
  const { data } = useQuery(universeQuery);
  const subject = data?.subjects.find((item) => item.subject_id === session.concept.subject_id);
  return (
    <aside aria-hidden className="hidden xl:block">
      <div className="sticky top-28 aspect-[24/38] overflow-hidden rounded-t-full rounded-b-card shadow-lift">
        {subject ? <Niche code={subject.code} stage={Math.max(1, subject.stage)} className="absolute inset-x-0 -top-[14%] h-[122%] w-full max-w-none object-cover" /> : null}
        <span className="flame top-[14%]! inset-x-[14%]!" style={{ opacity: 0.15 + session.progress * 0.85 }} />
      </div>
    </aside>
  );
}

function Clock({ session, updatedAt }: { session: Session; updatedAt: number }) {
  const { t } = useTranslation();
  const format = useFormat();
  const left = session.planned_minutes * 60 - useElapsed(session, updatedAt);
  const shown = format.text(`${Math.floor(Math.abs(left) / 60)}:${String(Math.abs(left) % 60).padStart(2, "0")}`);
  return (
    <span role="timer" aria-label={left >= 0 ? t("session.left", { time: format.duration(Math.ceil(left / 60)) }) : t("session.over")} title={left < 0 ? t("session.over") : undefined} className="num text-sm text-muted">
      <bdi dir="ltr">{left < 0 ? `+${shown}` : shown}</bdi>
    </span>
  );
}
