import { useTranslation } from "react-i18next";
import type { Schemas } from "@/api/client";
import { useFormat, useTitle } from "@/i18n/format";
import { WEEK } from "./week";

type Slot = Schemas["ScheduleSlotView"];

/** Lessons by day. Days without lessons are left out, so a phone shows only what matters. */
export function Timetable({ slots, onPick }: { slots: Slot[]; onPick?: (slot: Slot) => void }) {
  const { t } = useTranslation();
  const title = useTitle();
  const format = useFormat();
  return (
    <ol className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {WEEK.map((weekday) => {
        const here = slots.filter((slot) => slot.weekday === weekday).sort((a, b) => a.start_minute - b.start_minute);
        if (!here.length) return null;
        return (
          <li key={weekday}>
            <h3 className="mb-2 border-b-2 border-accent pb-1 text-sm">{t(`common.day.${String(weekday) as "0"}`)}</h3>
            <ul className="grid gap-3">
              {here.map((slot) => {
                const inside = (
                  <>
                    <span className="num block text-sm text-muted">{format.clock(slot.start_minute)}، {format.clock(slot.end_minute)}</span>
                    <span className="block leading-snug font-semibold">{title(slot.subject_title)}</span>
                    <span className="block text-sm text-muted"><bdi>{slot.class_name}</bdi>{slot.room ? <>، <bdi>{slot.room}</bdi></> : null}</span>
                    {slot.teacher_name ? <span className="block text-sm text-muted"><bdi>{slot.teacher_name}</bdi></span> : null}
                  </>
                );
                return <li key={slot.id}>{onPick ? <button type="button" onClick={() => onPick(slot)} className="w-full rounded-control border border-line bg-raised p-3 text-start hover:border-edge">{inside}</button> : inside}</li>;
              })}
            </ul>
          </li>
        );
      })}
    </ol>
  );
}
