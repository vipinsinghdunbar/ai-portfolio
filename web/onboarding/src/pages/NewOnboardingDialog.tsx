import { Button, FormDialog, FormDialogClose } from "@portfolio/ui";
import { useId, useState, type FormEvent } from "react";
import { onboardingApi, type DocType, type Onboarding } from "../api";
import { COUNTRY_CODES, countryName } from "../countries";
import { asApiError } from "../shell";

export const ERP_SUGGESTIONS = ["e-conomic", "Dynamics 365 Business Central", "Navision", "SAP Business One", "Uniconta", "Billy", "Dinero"];

export interface NewOnboardingDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated: (item: Onboarding) => void;
}

const field = "rounded-control border border-border bg-surface px-2 py-1";

/** S2: create an onboarding. ERP is kept in the notes until the API has a field for it. */
export function NewOnboardingDialog({ open, onOpenChange, onCreated }: NewOnboardingDialogProps) {
  const id = useId();
  const [name, setName] = useState("");
  const [country, setCountry] = useState("DK");
  const [docs, setDocs] = useState<DocType[]>(["invoice", "credit_note"]);
  const [erp, setErp] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const code = country.trim().toUpperCase();
  const countryOk = COUNTRY_CODES.includes(code);
  const valid = name.trim().length > 0 && name.trim().length <= 120 && countryOk && docs.length > 0;

  const toggle = (d: DocType) => setDocs((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d]));

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!valid || busy) return;
    setBusy(true);
    setError(null);
    const text = [erp.trim() && `ERP: ${erp.trim()}`, notes.trim()].filter(Boolean).join("\n");
    try {
      const item = await onboardingApi.create({
        partner_name: name.trim(),
        country: code,
        doc_types: docs,
        ...(text ? { notes: text } : {}),
      });
      onOpenChange(false);
      onCreated(item);
    } catch (e) {
      setError(asApiError(e).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <FormDialog open={open} onOpenChange={onOpenChange} title="New onboarding" description="One onboarding per partner. You upload their sample exports next.">
      <form onSubmit={submit} className="flex flex-col gap-3" noValidate>
        <label className="flex flex-col gap-1">
          <span className="font-medium">Partner name (required)</span>
          <input className={field} value={name} maxLength={120} required onChange={(e) => setName(e.target.value)} />
          <span className="text-xs text-ink-muted">{name.trim().length} of 120 characters</span>
        </label>
        <label className="flex flex-col gap-1">
          <span className="font-medium">Country (required)</span>
          <input
            className={field}
            list={`${id}-countries`}
            value={country}
            required
            aria-invalid={!countryOk}
            aria-describedby={`${id}-country-hint`}
            onChange={(e) => setCountry(e.target.value)}
          />
          <datalist id={`${id}-countries`}>
            {COUNTRY_CODES.map((c) => (
              <option key={c} value={c}>
                {countryName(c)}
              </option>
            ))}
          </datalist>
          <span id={`${id}-country-hint`} className={countryOk ? "text-xs text-ink-muted" : "text-xs text-danger"}>
            {countryOk ? countryName(code) : "Enter a two-letter ISO country code, for example DK."}
          </span>
        </label>
        <fieldset className="flex flex-col gap-1">
          <legend className="font-medium">Document types</legend>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={docs.includes("invoice")} onChange={() => toggle("invoice")} /> Invoice
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={docs.includes("credit_note")} onChange={() => toggle("credit_note")} /> Credit note
          </label>
          {docs.length === 0 && <span className="text-xs text-danger">Choose at least one document type.</span>}
        </fieldset>
        <label className="flex flex-col gap-1">
          <span className="font-medium">ERP (optional)</span>
          <input className={field} list={`${id}-erp`} value={erp} maxLength={100} onChange={(e) => setErp(e.target.value)} />
          <datalist id={`${id}-erp`}>
            {ERP_SUGGESTIONS.map((s) => (
              <option key={s} value={s} />
            ))}
          </datalist>
        </label>
        <label className="flex flex-col gap-1">
          <span className="font-medium">Notes (optional)</span>
          <textarea className={field} rows={3} value={notes} maxLength={3800} onChange={(e) => setNotes(e.target.value)} />
        </label>
        {error && (
          <p role="alert" className="text-danger">
            Not created: {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <FormDialogClose asChild>
            <Button>Cancel</Button>
          </FormDialogClose>
          <Button type="submit" variant="primary" disabled={!valid || busy}>
            {busy ? "Creating…" : "Create and add samples"}
          </Button>
        </div>
      </form>
    </FormDialog>
  );
}
