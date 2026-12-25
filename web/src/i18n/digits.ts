/** Western digits by default; Arabic-Indic when the learner asks for them. Codes and addresses never pass through here. */
const ARABIC = "٠١٢٣٤٥٦٧٨٩";

export const digits = {
  arabic: false,
  apply(value: string): string {
    return this.arabic ? value.replace(/[0-9]/g, (digit) => ARABIC[Number(digit)] ?? digit) : value;
  },
};
