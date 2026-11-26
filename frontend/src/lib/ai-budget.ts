// Monthly AI budget form rules (Issue #117), mirroring the server's AIBudgetUpdate validation.

export interface BudgetFormState {
  amount: string
  warning: string
  critical: string
  enabled: boolean
}

export const DEFAULT_BUDGET_FORM: BudgetFormState = { amount: '', warning: '80', critical: '100', enabled: true }

/** Mirrors the server rules in AIBudgetUpdate so most mistakes are caught before saving. */
export function validateBudgetForm(form: BudgetFormState): string | null {
  const amount = Number(form.amount)
  if (form.amount.trim() === '' || !Number.isFinite(amount) || amount <= 0) {
    return 'Enter a monthly budget greater than $0.'
  }
  if (amount > 1_000_000) return 'The monthly budget can be at most $1,000,000.'
  if (!/^\d+(\.\d{1,2})?$/.test(form.amount.trim())) return 'Use at most two decimal places.'
  const warning = Number(form.warning)
  const critical = Number(form.critical)
  if (!Number.isInteger(warning) || warning < 1 || warning > 100) return 'Warning threshold must be 1–100%.'
  if (!Number.isInteger(critical) || critical < 1 || critical > 200) return 'Critical threshold must be 1–200%.'
  if (critical <= warning) return 'The critical threshold must be higher than the warning threshold.'
  return null
}
