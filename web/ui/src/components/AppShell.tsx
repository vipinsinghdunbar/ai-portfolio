import type { ReactNode } from "react";
import { cn } from "../lib/cn";

export type Environment = "demo" | "staging" | "prod";

export interface NavItem {
  label: string;
  href: string;
  current?: boolean;
}

export interface AppShellProps {
  product: string;
  environment: Environment;
  nav: NavItem[];
  user?: ReactNode;
  children: ReactNode;
}

const ENV_CLS: Record<Environment, string> = {
  demo: "bg-warning text-surface",
  staging: "bg-primary text-primary-ink",
  prod: "bg-danger text-surface",
};

/** Top bar (product, environment badge, user menu), left navigation, content up to 1440 px. */
export function AppShell({ product, environment, nav, user, children }: AppShellProps) {
  return (
    <div className="min-h-screen bg-surface text-ink">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-surface focus:p-2">
        Skip to content
      </a>
      <header className="flex h-12 items-center justify-between bg-navy px-4 text-white">
        <div className="flex items-center gap-3">
          <span className="font-semibold">{product}</span>
          <span className={cn("rounded-control px-1.5 py-0.5 text-xs font-bold", ENV_CLS[environment])}>
            {environment.toUpperCase()}
          </span>
        </div>
        {user}
      </header>
      <div className="flex">
        <nav aria-label="Main" className="w-52 shrink-0 border-r border-border p-2">
          <ul className="flex flex-col gap-0.5">
            {nav.map((n) => (
              <li key={n.href}>
                <a
                  href={n.href}
                  aria-current={n.current ? "page" : undefined}
                  className={cn(
                    "block rounded-control px-2 py-1.5",
                    n.current ? "bg-surface-alt font-semibold text-primary" : "text-ink hover:bg-surface-alt",
                  )}
                >
                  {n.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <main id="main" className="mx-auto w-full max-w-[1440px] p-4">
          {children}
        </main>
      </div>
    </div>
  );
}

export interface PageHeaderProps {
  title: string;
  description?: string;
  action?: ReactNode;
}

export function PageHeader({ title, description, action }: PageHeaderProps) {
  return (
    <div className="mb-4 flex items-start justify-between gap-4">
      <div>
        <h1 className="text-lg font-semibold text-ink">{title}</h1>
        {description && <p className="text-ink-muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}
