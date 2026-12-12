# Shared design system

All three products share one visual language so the portfolio reads as one body of work. Implemented in `web/ui` (React, Tailwind, shadcn/ui primitives).

## Principles
1. **Evidence beside every AI output.** Any AI suggestion shows its source, confidence and the rule that checked it.
2. **Humans decide visibly.** Approve, edit and reject are primary actions with clear consequences.
3. **Calm density.** Work tools for professionals: tables over cards, compact spacing, no decoration.
4. **Status is never colour alone.** Always icon + text label.

## Tokens
| Token | Value | Use |
|-------|-------|-----|
| `--color-ink` | #1D2430 | Body text |
| `--color-ink-muted` | #5B6573 | Secondary text |
| `--color-primary` | #2563C9 | Primary actions, links, focus ring |
| `--color-navy` | #16304F | Headers, navigation |
| `--color-surface` | #FFFFFF | Content |
| `--color-surface-alt` | #F5F7FA | Table zebra, panels |
| `--color-border` | #D5DBE3 | Dividers |
| `--color-success` | #1E7F4F | Pass, approved |
| `--color-warning` | #9A5B00 | Needs review, low confidence (was #B26A00, below 4.5:1; D-0013) |
| `--color-danger` | #B42318 | Fail, blocked, rejected |
| Font | Inter (fallback system-ui), 14 px base, 1.45 line height | |
| Spacing | 4 px scale | |
| Radius | 6 px controls, 8 px panels | |

Dark mode: supported through CSS variables (`.dark` class); contrast ratios checked in both modes by `web/ui/src/tokens.test.ts` and the browser axe check (`pnpm --filter @portfolio/ui a11y:browser`). Text on a filled status colour uses `--color-surface`.

Implementation: `web/ui` (`@portfolio/ui`). Apps add `@import "tailwindcss"; @import "@portfolio/ui/styles.css";` and an `@source` line for the package. Components available so far: AppShell, PageHeader, Button, StatusBadge, ConfidenceMeter, MetricCard, DataTable (sorting, pagination), EvidencePanel, ConfirmDialog, EmptyState, ErrorState, Skeleton. The gallery (`pnpm --filter @portfolio/ui gallery`) shows every story in both themes.

## Layout
- App shell: top bar (product name, environment badge `DEMO`/`STAGING`/`PROD`, user menu), left navigation (collapsible), content area max width 1440 px.
- Page header: title, one-line description, primary action on the right.
- Breadcrumbs on detail pages.

## Components (shared)
DataTable (sorting, filtering, column visibility, pagination, row selection), StatusBadge, ConfidenceMeter (value + band label), EvidencePanel (sources, versions, links), DiffViewer (before/after), Stepper (workflow steps), ConfirmDialog (consequence text required), EmptyState, ErrorState (message, request ID, retry), Skeleton loaders, Toasts (success/info/error), FileDropzone, JSONViewer, MetricCard (value, baseline, delta, measured/simulated label), Chart wrappers (Recharts).

## States (every screen must define)
| State | Rule |
|-------|------|
| Loading | Skeletons that match the final layout; no spinners longer than 1 s without text |
| Empty | Explain what will appear and the first action to take |
| Error | Plain-language message, what the user can do, request ID for support; never a stack trace |
| Success | Toast plus the updated view; destructive actions offer undo where feasible |
| Partial | When some data failed, show what loaded and mark what did not |

## Accessibility (WCAG 2.2 AA)
- All interactive elements reachable and operable by keyboard; visible focus ring.
- Labels on all inputs; errors announced with `aria-live`.
- Contrast ≥ 4.5:1 for text, 3:1 for large text and UI components.
- Tables with proper headers; charts with a text summary and a data table alternative.
- Automated checks with axe in Playwright tests; manual keyboard pass per release.

## Responsive
Breakpoints 360, 768, 1280 px. Work screens are designed for desktop first; on mobile, review and approval flows must work, authoring may show a "best on desktop" notice.
