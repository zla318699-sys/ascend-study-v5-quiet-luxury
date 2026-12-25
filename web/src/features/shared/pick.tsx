import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { subjectQuery, subjectsQuery } from "@/api/queries";
import { Field, Select } from "@/ds/field";
import { useTitle } from "@/i18n/format";

interface PickProps {
  value: string;
  onChange: (id: string) => void;
  label: string;
  /** The words for "no filter". Without them a choice is required. */
  all?: string;
  error?: string | undefined;
  silent?: boolean;
  className?: string;
  disabled?: boolean;
}

export function SubjectSelect({ value, onChange, label, all, error, silent, className, disabled }: PickProps) {
  const { t } = useTranslation();
  const title = useTitle();
  const { data } = useQuery(subjectsQuery);
  return (
    <Field label={label} error={error} silent={silent ?? false} {...(className && { className })}>
      <Select value={value} disabled={disabled || !data} required={!all} onChange={(event) => onChange(event.target.value)}>
        <option value="" disabled={!all}>{all ?? (data ? t("common.do.choose") : t("common.loading"))}</option>
        {data?.items.map((item) => <option key={item.id} value={item.id}>{title(item.title)}</option>)}
      </Select>
    </Field>
  );
}

/** Concepts of one subject, grouped by chapter. */
export function ConceptSelect({ subject, value, onChange, label, all, error, silent, className, disabled }: PickProps & { subject: string }) {
  const { t } = useTranslation();
  const title = useTitle();
  const { data, isLoading } = useQuery(subjectQuery(subject));
  return (
    <Field label={label} error={error} silent={silent ?? false} {...(className && { className })}>
      <Select value={value} disabled={disabled || !subject || !data} required={!all} onChange={(event) => onChange(event.target.value)}>
        <option value="" disabled={!all}>{all ?? (isLoading ? t("common.loading") : t("common.do.choose"))}</option>
        {data?.chapters.map((chapter) => (
          <optgroup key={chapter.id} label={title(chapter.title)}>
            {chapter.concepts.map((concept) => <option key={concept.id} value={concept.id}>{title(concept.title)}</option>)}
          </optgroup>
        ))}
      </Select>
    </Field>
  );
}
