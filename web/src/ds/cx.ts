type Part = string | false | null | undefined;

export const cx = (...parts: Part[]): string => parts.filter(Boolean).join(" ");
