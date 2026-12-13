/** Shared design system (F0-8). Import `@portfolio/ui/styles.css` once in each app. */
export const UI_VERSION = "0.1.0";

export { AppShell, PageHeader } from "./components/AppShell";
export type { AppShellProps, Environment, NavItem, PageHeaderProps } from "./components/AppShell";
export { Button } from "./components/Button";
export type { ButtonProps, ButtonVariant } from "./components/Button";
export { ConfidenceMeter, bandFor } from "./components/ConfidenceMeter";
export type { Band, ConfidenceMeterProps } from "./components/ConfidenceMeter";
export { ConfirmDialog } from "./components/ConfirmDialog";
export type { ConfirmDialogProps } from "./components/ConfirmDialog";
export { FormDialog, FormDialogClose } from "./components/FormDialog";
export type { FormDialogProps } from "./components/FormDialog";
export { DataTable } from "./components/DataTable";
export type { Column, DataTableProps } from "./components/DataTable";
export { EvidencePanel } from "./components/EvidencePanel";
export type { EvidenceCheck, EvidencePanelProps, EvidenceSource } from "./components/EvidencePanel";
export { MetricCard } from "./components/MetricCard";
export type { MetricCardProps } from "./components/MetricCard";
export { EmptyState, ErrorState, Skeleton } from "./components/States";
export type { EmptyStateProps, ErrorStateProps, SkeletonProps } from "./components/States";
export { StatusBadge } from "./components/StatusBadge";
export type { Status, StatusBadgeProps } from "./components/StatusBadge";
export { contrast, darkTokens, lightTokens, luminance } from "./tokens";
export { cn } from "./lib/cn";
