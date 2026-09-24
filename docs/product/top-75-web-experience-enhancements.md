# Top 75 Enhancements for Sites, Dashboards, Portals, Hubs & Pages

> Opinionated, enterprise-ready backlog for modern web experiences. Ruby on Rails (Rails 7.1+ with Hotwire/Turbo/Stimulus, ViewComponent, and PostgreSQL) is the reference implementation stack. Ranking is by weighted **(Impact × Reach) ÷ Effort**, adjusted for strategic leverage and risk.

## How to read this document

- **Effort**: S (≤3 dev-days), M (1–2 weeks), L (3–6 weeks), XL (quarter+).
- **Impact**: Low / Medium / High / Critical (business + user outcome).
- **Priority**: P0 (now), P1 (this quarter), P2 (next quarter), P3 (opportunistic).
- **Quick-win** = ship value in days; **Enterprise-scaled** = the durable, governed version.
- Rails notes assume Hotwire-first (Turbo Frames/Streams + Stimulus), ViewComponent for UI, Sidekiq for async, and Pundit for authz unless stated.

---

## Tier 1 — Foundational Leverage (Items 1–15)

### 1. Global command palette (⌘K / Ctrl-K)
- **Problem solved**: Users can't find features/records buried in nav trees; navigation is slow.
- **Business value**: Cuts time-to-action by 40–60% for power users; reduces support "where is X" tickets.
- **UX pattern**: Modal fuzzy-search launcher with grouped results (pages, records, actions, docs), keyboard-first, recent + suggested.
- **Implementation approach**: Client-side fuzzy index for static routes; server-side search endpoint for records; command registry pattern.
- **Rails notes**: Stimulus `command_palette_controller`; Turbo Frame lazy-loads a `SearchController#index` (`params[:q]`, debounced). Register commands in a `CommandRegistry` initializer. Use `pg_search` or Elasticsearch for record search. Cache route/action list in `Rails.cache`.
- **Dependencies**: Search backend (pg_search/OpenSearch), auth-scoped results (Pundit).
- **Effort**: M · **Impact**: High · **Priority**: P0
- **Risks**: Leaking unauthorized records in results; slow queries.
- **Guardrails**: Scope every result through policy; rate-limit search; 150ms debounce; server timeout 300ms.
- **Accessibility**: Focus trap, `role="dialog"`, `aria-activedescendant`, ESC to close, full keyboard nav, screen-reader announcements of result counts.
- **Performance**: Debounce, cancel in-flight requests (AbortController), cap results at 20, index warm in cache.
- **Analytics**: Track opens, query, selection, zero-result queries (feeds search-quality backlog).
- **Acceptance criteria**: Opens <100ms; returns results <300ms P95; only authorized records shown; keyboard-only operable.
- **Quick-win**: Static routes + actions only, client-side fuzzy match.
- **Enterprise-scaled**: Federated search across records/docs/people, permission-aware, personalized ranking, telemetry-driven.

### 2. Skeleton loading + optimistic UI
- **Problem solved**: Blank screens and spinners feel slow; perceived latency hurts trust.
- **Business value**: Higher perceived performance → lower bounce, higher task completion.
- **UX pattern**: Content-shaped skeletons; optimistic state on mutations with rollback on failure.
- **Implementation approach**: Placeholder components matching final layout; Turbo Frames with loading states.
- **Rails notes**: `turbo_frame_tag ..., loading: :lazy` renders skeleton partial until content streams. Stimulus `optimistic_controller` applies pending class, reconciles via Turbo Stream response. ViewComponent `SkeletonComponent` variants.
- **Dependencies**: ViewComponent, Turbo.
- **Effort**: S · **Impact**: Medium · **Priority**: P0
- **Risks**: Layout shift between skeleton and content; stale optimistic state.
- **Guardrails**: Match skeleton dimensions to real content; always reconcile with server truth; timeout fallback.
- **Accessibility**: `aria-busy="true"`, `aria-live="polite"` for completion; avoid animating for `prefers-reduced-motion`.
- **Performance**: CSS-only shimmer; no JS animation loops.
- **Analytics**: Measure time-to-interactive perception via long-task and LCP.
- **Acceptance criteria**: Zero CLS from skeleton swap; optimistic actions roll back visibly on error.
- **Quick-win**: Skeletons on 3 slowest pages.
- **Enterprise-scaled**: Design-system skeleton primitives + optimistic mutation framework across all forms.

### 3. Real-time updates (live dashboards & notifications)
- **Problem solved**: Stale data forces manual refresh; users miss time-sensitive events.
- **Business value**: Faster decisions, fewer errors from stale data, stickier product.
- **UX pattern**: Live-updating tiles/tables with subtle change highlights; toast + badge notifications.
- **Implementation approach**: WebSocket/SSE push; server broadcasts on model change.
- **Rails notes**: **Turbo Streams over Action Cable**. `broadcast_replace_to` from model callbacks or a `Broadcastable` concern. Scope streams per-user/tenant with signed stream names. Use Redis adapter for Action Cable at scale; consider AnyCable for high fan-out.
- **Dependencies**: Redis, Action Cable/AnyCable.
- **Effort**: M · **Impact**: High · **Priority**: P0
- **Risks**: Broadcast storms; cross-tenant leakage; connection scaling.
- **Guardrails**: Per-tenant signed streams, authorize on subscribe, throttle/coalesce broadcasts, backpressure.
- **Accessibility**: `aria-live` regions for critical updates; don't move focus unexpectedly.
- **Performance**: Coalesce rapid updates (debounce broadcasts), AnyCable for >10k connections.
- **Analytics**: Connection counts, message rates, reconnect frequency.
- **Acceptance criteria**: Update visible <1s P95; no cross-tenant leakage; graceful reconnect.
- **Quick-win**: Live-update one high-value table via Turbo Stream.
- **Enterprise-scaled**: AnyCable + Redis cluster, per-tenant channels, coalescing, presence.

### 4. Advanced data table (sort, filter, column config, virtualization)
- **Problem solved**: Static tables can't handle real analytical workflows or large datasets.
- **Business value**: Users self-serve analysis; less export-to-Excel; fewer custom report requests.
- **UX pattern**: Sticky headers, multi-sort, faceted filters, saved views, column show/hide/reorder, row virtualization, inline density toggle.
- **Implementation approach**: Server-driven pagination/sort/filter with URL-persisted state; virtualized rendering for large sets.
- **Rails notes**: Query object (`RecordsFilterQuery`) parses `params`; Ransack for filter grammar (guarded allowlist), Kaminari/Pagy for pagination. Turbo Frame swaps table body on filter change; state in query string for shareable URLs. Persist saved views in a `saved_views` table (JSONB config).
- **Dependencies**: Pagy/Kaminari, Ransack (allowlisted), Stimulus.
- **Effort**: L · **Impact**: High · **Priority**: P0
- **Risks**: Ransack over-exposure (arbitrary column/join queries), N+1, slow filters.
- **Guardrails**: `ransackable_attributes` allowlist, index filtered columns, `includes` to kill N+1, cap page size, statement timeout.
- **Accessibility**: `<table>` semantics, `aria-sort`, keyboard sortable headers, filter controls labeled.
- **Performance**: DB indexes on sort/filter columns, cursor pagination for deep pages, virtualize >200 rows client-side.
- **Analytics**: Most-used filters, saved-view adoption, export usage.
- **Acceptance criteria**: <300ms P95 for filter/sort on 1M-row table; state shareable via URL; keyboard operable.
- **Quick-win**: Server-side sort + pagination + 3 key filters.
- **Enterprise-scaled**: Saved views, per-column filters, virtualization, CSV/async export, RBAC-scoped columns.

### 5. Universal search with typeahead
- **Problem solved**: Finding records across entities requires knowing exactly where to look.
- **Business value**: Faster retrieval; reduces navigation friction; supports discovery.
- **UX pattern**: Global search bar with grouped typeahead, entity icons, recent searches, "see all results" page.
- **Implementation approach**: Debounced typeahead endpoint returning grouped, ranked, permission-scoped results.
- **Rails notes**: `SearchController#suggest` returns Turbo Frame partial; back it with `pg_search_scope` (tsvector + trigram) or OpenSearch. Highlight matches server-side. Full results page reuses the advanced table.
- **Dependencies**: pg_search or OpenSearch, GIN indexes.
- **Effort**: M · **Impact**: High · **Priority**: P0
- **Risks**: Slow queries, ranking irrelevance, permission leaks.
- **Guardrails**: Policy-scope results, GIN/trigram indexes, query timeout, min 2-char threshold.
- **Accessibility**: `role="combobox"`, `aria-expanded`, `aria-controls`, arrow-key navigation.
- **Performance**: tsvector column + GIN index; cache popular queries.
- **Analytics**: Query volume, CTR by position, zero-result rate.
- **Acceptance criteria**: Suggestions <200ms P95; relevant top-3; no unauthorized results.
- **Quick-win**: Single-entity typeahead with trigram.
- **Enterprise-scaled**: Multi-entity federated, ranked, personalized, synonyms, analytics loop.

### 6. Role-based dashboards & personalization
- **Problem solved**: One-size dashboard buries what each role actually needs.
- **Business value**: Higher engagement, faster decisions, reduced cognitive load per persona.
- **UX pattern**: Role-default layouts + user-customizable widget grid (add/remove/reorder/resize), persisted per user.
- **Implementation approach**: Widget registry + per-user layout config; server renders authorized widgets.
- **Rails notes**: `dashboard_layouts` table (user_id, JSONB layout). Each widget = ViewComponent + lazy Turbo Frame (independent load, isolated failure). Stimulus drag-grid persists via PATCH. Pundit gates each widget.
- **Dependencies**: ViewComponent, Turbo Frames, a grid lib (or CSS grid + Sortable).
- **Effort**: L · **Impact**: High · **Priority**: P1
- **Risks**: Widget failure cascades, permission drift, layout bloat.
- **Guardrails**: Isolate each widget frame (one failure ≠ page failure), policy-check per widget, cap widget count.
- **Accessibility**: Keyboard reordering, announce layout changes, respect reduced motion.
- **Performance**: Lazy-load each widget independently; cache widget data per user with short TTL.
- **Analytics**: Widget add/remove, most-used widgets per role.
- **Acceptance criteria**: Layout persists across sessions; unauthorized widgets never render; one failing widget doesn't break page.
- **Quick-win**: Per-role default layouts, no user customization yet.
- **Enterprise-scaled**: Full drag-grid customization, widget marketplace, admin-curated role templates.

### 7. Empty states with guided onboarding
- **Problem solved**: New/empty screens leave users stranded with no next step.
- **Business value**: Faster activation, higher feature adoption, lower first-week churn.
- **UX pattern**: Illustrated empty state + primary CTA + secondary "learn more" + sample/demo data option.
- **Implementation approach**: Conditional empty-state components with contextual CTAs.
- **Rails notes**: `EmptyStateComponent` with slots for title/body/actions; render when collection `.none?`. "Load sample data" triggers a Sidekiq seeding job scoped to the tenant.
- **Dependencies**: ViewComponent.
- **Effort**: S · **Impact**: Medium · **Priority**: P1
- **Risks**: Sample data polluting real data; generic messaging.
- **Guardrails**: Clearly flag/segregate sample data; easy one-click removal; tenant-scoped.
- **Accessibility**: Meaningful headings, alt text on illustrations, focusable CTA.
- **Performance**: Static illustrations (inline SVG), no extra requests.
- **Analytics**: Empty-state CTA CTR, sample-data adoption, time-to-first-record.
- **Acceptance criteria**: Every list/dashboard has a purposeful empty state with a working primary action.
- **Quick-win**: Text + CTA on top 5 empty screens.
- **Enterprise-scaled**: Contextual, role-aware onboarding checklists with progress tracking.

### 8. Progressive onboarding & product tours
- **Problem solved**: Feature-rich products overwhelm new users; value is hidden.
- **Business value**: Faster time-to-value, higher activation and retention.
- **UX pattern**: Contextual tooltips, dismissible checklists, "what's new" spotlights, milestone celebrations.
- **Implementation approach**: Step engine tracking per-user progress; non-blocking, dismissible, resumable.
- **Rails notes**: `onboarding_progress` table (user_id, step, completed_at). Stimulus `tour_controller` drives step UI; server persists progress. Gate steps by feature flag.
- **Dependencies**: Feature flags, Stimulus, (optional) Shepherd.js.
- **Effort**: M · **Impact**: High · **Priority**: P1
- **Risks**: Tour fatigue, blocking workflows, brittle DOM anchors.
- **Guardrails**: Always dismissible/skippable, never block core actions, resilient selectors (data attributes), frequency caps.
- **Accessibility**: Focus management per step, keyboard advance/dismiss, screen-reader step announcements.
- **Performance**: Load tour assets lazily post-interaction.
- **Analytics**: Step completion funnel, skip rates, drop-off points.
- **Acceptance criteria**: Progress persists; skippable at any step; keyboard operable; no workflow blocking.
- **Quick-win**: One dismissible checklist for the primary workflow.
- **Enterprise-scaled**: Segment-targeted tours, A/B tested, CMS-editable steps, milestone rewards.

### 9. Notification center & preferences
- **Problem solved**: Important events are missed or, conversely, users are spammed.
- **Business value**: Better engagement, reduced alert fatigue, compliance-grade audit of what was sent.
- **UX pattern**: Bell icon + panel with grouped, read/unread notifications; granular per-channel preferences (in-app/email/SMS/push).
- **Implementation approach**: Notification model + delivery channels + user preference matrix; digesting.
- **Rails notes**: Use **Noticed** gem. `notifications` table, delivery methods per channel, Turbo Stream to push in-app in real time. Preferences in `notification_preferences` (JSONB). Digest via scheduled Sidekiq job.
- **Dependencies**: Noticed, Sidekiq, Action Cable, email/SMS providers.
- **Effort**: L · **Impact**: High · **Priority**: P1
- **Risks**: Over-notification, delivery failures, preference bypass.
- **Guardrails**: Respect preferences strictly, digest high-frequency events, dedupe, quiet hours, delivery retries with DLQ.
- **Accessibility**: `aria-live` for new notifications, unread count announced, keyboard-navigable panel.
- **Performance**: Paginate history, index unread queries, async delivery.
- **Analytics**: Delivery/open/click rates per channel, opt-out rates.
- **Acceptance criteria**: Preferences honored across all channels; real-time in-app delivery; audit trail retained.
- **Quick-win**: In-app bell + read/unread only.
- **Enterprise-scaled**: Multi-channel, digests, quiet hours, per-category prefs, delivery analytics + audit.

### 10. Bulk actions & multi-select
- **Problem solved**: Repetitive per-row actions waste enormous time at scale.
- **Business value**: Massive productivity gain for operators managing many records.
- **UX pattern**: Row checkboxes, "select all matching filter", sticky action bar, progress feedback for long jobs.
- **Implementation approach**: Selection state → batch endpoint → async job with progress + partial-failure reporting.
- **Rails notes**: Selected IDs (or filter criteria for "all matching") POST to a `BulkActionsController`; enqueue Sidekiq job; report progress via Turbo Stream. Wrap per-record in transactions; collect and surface failures.
- **Dependencies**: Sidekiq, Turbo Streams, Pundit.
- **Effort**: M · **Impact**: High · **Priority**: P1
- **Risks**: Accidental mass mutation, partial failures, timeouts, authz bypass on batch.
- **Guardrails**: Confirmation with count, policy-check every record, idempotent jobs, per-record error capture, undo window where feasible.
- **Accessibility**: Announce selection count, keyboard select-all, focus retained after action.
- **Performance**: Batch in chunks, async for >50 records, avoid loading all into memory.
- **Analytics**: Bulk action usage, batch sizes, failure rates.
- **Acceptance criteria**: Authorized-only, chunked, progress-reported, partial failures surfaced clearly.
- **Quick-win**: Multi-select + one bulk action (e.g., delete/archive) synchronously for small sets.
- **Enterprise-scaled**: "Select all matching", async jobs, progress, undo, granular failure reports.

### 11. Comprehensive dark mode & theming
- **Problem solved**: Eye strain, brand mismatch, no white-label support.
- **Business value**: User satisfaction; white-label/enterprise branding unlocks deals.
- **UX pattern**: System/light/dark toggle with persistence; token-based theming; per-tenant brand themes.
- **Implementation approach**: CSS custom properties (design tokens); theme switch flips token set; SSR-safe to avoid flash.
- **Rails notes**: Emit `data-theme` on `<html>` from a cookie set server-side (prevents FOUC). Tokens as CSS variables; tenant theme loaded from `tenants.theme` (JSONB) into a `<style>` block or precompiled variant. Stimulus toggles + persists via cookie/PATCH.
- **Dependencies**: Design tokens, CSS variables.
- **Effort**: M · **Impact**: Medium · **Priority**: P1
- **Risks**: Contrast failures in dark theme, flash of wrong theme, brittle hardcoded colors.
- **Guardrails**: WCAG AA contrast in all themes, no hardcoded hex outside tokens, SSR theme cookie.
- **Accessibility**: AA contrast both modes, respect `prefers-color-scheme`, focus visibility in both.
- **Performance**: No extra CSS payload (variables), no theme-flash.
- **Analytics**: Theme adoption split.
- **Acceptance criteria**: No FOUC; AA contrast verified both themes; tenant themes isolated.
- **Quick-win**: Light/dark via CSS variables + cookie.
- **Enterprise-scaled**: Per-tenant white-label themes, brand token editor, contrast validation in CI.

### 12. Inline editing & autosave
- **Problem solved**: Full-page edit forms are heavy for small changes; unsaved work is lost.
- **Business value**: Faster edits, less friction, fewer lost-work complaints.
- **UX pattern**: Click-to-edit fields, autosave with "saved" indicator, conflict detection, undo.
- **Implementation approach**: Field-level PATCH with optimistic UI; debounced autosave; optimistic locking.
- **Rails notes**: Turbo Frame per editable field; `EditableFieldComponent`. PATCH to a scoped action returning a Turbo Stream. Use `lock_version` (optimistic locking) to detect conflicts; on `StaleObjectError`, surface a merge prompt.
- **Dependencies**: Turbo, optimistic locking column.
- **Effort**: M · **Impact**: Medium · **Priority**: P1
- **Risks**: Lost updates, race conditions, silent save failures.
- **Guardrails**: Optimistic locking (`lock_version`), explicit save-state indicator, retry on transient failure, validate server-side.
- **Accessibility**: Edit affordance announced, save status via `aria-live`, keyboard enter/escape.
- **Performance**: Debounce autosave (750ms), only send changed field.
- **Analytics**: Autosave frequency, conflict rate.
- **Acceptance criteria**: Concurrent edits detected; save status always visible; no silent failures.
- **Quick-win**: Inline edit on 2–3 high-traffic fields, explicit save.
- **Enterprise-scaled**: Autosave everywhere, conflict resolution UI, field-level audit history.

### 13. Contextual help & embedded documentation
- **Problem solved**: Users leave the product to find help, or file tickets for answers.
- **Business value**: Lower support cost, higher self-service resolution, faster task completion.
- **UX pattern**: Inline help icons, slide-out help panel, contextual articles by page, searchable help widget.
- **Implementation approach**: Help content keyed to page/context; embedded search; deep links to docs.
- **Rails notes**: `help_articles` (context_key, body, locale). Slide-out Turbo Frame loads by current controller/action key. Optionally integrate a KB provider. Render Markdown via `commonmarker` (sanitized).
- **Dependencies**: KB/CMS or `help_articles` table, Markdown renderer.
- **Effort**: S · **Impact**: Medium · **Priority**: P2
- **Risks**: Stale content, XSS via unsanitized markdown, irrelevant matches.
- **Guardrails**: Sanitize rendered HTML, content-owner review workflow, versioned articles.
- **Accessibility**: Panel focus trap, keyboard open/close, readable typography.
- **Performance**: Lazy-load help panel; cache rendered articles.
- **Analytics**: Help opens per page, article helpfulness votes, search queries.
- **Acceptance criteria**: Context-relevant article available on key pages; sanitized rendering; searchable.
- **Quick-win**: Static contextual help links per page.
- **Enterprise-scaled**: Searchable in-app KB, helpfulness feedback loop, localized, CMS-managed.

### 14. Audit trail & activity feed
- **Problem solved**: No visibility into who changed what/when; compliance and debugging gaps.
- **Business value**: Compliance (SOC2/GDPR), trust, faster incident forensics, accountability.
- **UX pattern**: Per-record timeline + global activity feed; filterable by actor/action/date; diff view.
- **Implementation approach**: Immutable change log capturing actor, action, before/after, metadata.
- **Rails notes**: **PaperTrail** for model versioning + a separate `audit_events` table for non-model actions (logins, exports, permission changes). Render timeline via ViewComponent; diff via `Diffy`. Write via `after_commit`, never mutate audit rows.
- **Dependencies**: PaperTrail, append-only storage.
- **Effort**: M · **Impact**: High · **Priority**: P1
- **Risks**: PII in logs, tamperability, storage growth, performance overhead.
- **Guardrails**: Append-only/immutable, redact/mask PII, retention policy, index by actor/record/time, async write.
- **Accessibility**: Semantic timeline, keyboard filters, readable diffs.
- **Performance**: Async logging, partitioned/time-series storage, paginated feed.
- **Analytics**: Audit query usage (who reviews audits).
- **Acceptance criteria**: Every sensitive mutation logged with actor + before/after; immutable; queryable.
- **Quick-win**: PaperTrail on 3 critical models + simple timeline.
- **Enterprise-scaled**: Unified audit across models + system events, tamper-evident, exportable, retention automation.

### 15. Keyboard shortcuts & power-user mode
- **Problem solved**: Mouse-only interaction slows expert users on repetitive tasks.
- **Business value**: Retention of power users, higher throughput for operations teams.
- **UX pattern**: Global + contextual shortcuts, discoverable "?" cheat-sheet overlay, consistent conventions.
- **Implementation approach**: Central shortcut registry with context scoping; non-conflicting with browser/AT.
- **Rails notes**: Stimulus `keyboard_controller` binds a registry; scope by controller/page. Cheat-sheet modal reads the registry. Persist user overrides in `user_preferences`.
- **Dependencies**: Stimulus, (optional) hotkeys lib.
- **Effort**: S · **Impact**: Medium · **Priority**: P2
- **Risks**: Conflicts with browser/screen-reader keys, accidental triggers.
- **Guardrails**: Avoid reserved combos, ignore when typing in inputs, allow disable/remap.
- **Accessibility**: Never override AT shortcuts, cheat-sheet screen-reader accessible, focus-aware.
- **Performance**: Single delegated listener, no per-element binding.
- **Analytics**: Shortcut usage frequency.
- **Acceptance criteria**: Discoverable via "?", no AT/browser conflicts, remappable.
- **Quick-win**: 5 global shortcuts + cheat-sheet.
- **Enterprise-scaled**: Contextual shortcuts, remapping, per-role defaults, usage-driven refinement.

---

## Tier 2 — Experience Depth (Items 16–40)

### 16. Saved views & shareable filters
- **Problem solved**: Users rebuild the same filtered views repeatedly; can't share analytical context.
- **Business value**: Time savings, team alignment, standardized reporting.
- **UX pattern**: "Save current view" → named views in a dropdown; share via URL; team vs private.
- **Rails notes**: `saved_views` (user_id, name, scope JSONB, visibility). Serialize filter/sort/column state to JSONB; restore into the table query object. URL encodes state for share.
- **Dependencies**: Item 4 (advanced table).
- **Effort**: M · **Impact**: High · **Priority**: P1
- **Risks**: Sharing views that expose unauthorized data, stale saved criteria.
- **Guardrails**: Re-run authz on view load, validate criteria against allowlist.
- **Accessibility**: Labeled view selector, keyboard operable.
- **Performance**: Same as table; index JSONB where queried.
- **Analytics**: View creation, share rate, most-shared views.
- **Acceptance criteria**: Views restore exact state; shared URLs re-authorize per viewer.
- **Quick-win**: Private named views.
- **Enterprise-scaled**: Team views, org-default views, view governance.

### 17. Export & report generation (CSV/XLSX/PDF)
- **Problem solved**: Users need offline/formatted data; manual copy-paste is error-prone.
- **Business value**: Self-service reporting, exec-ready outputs, fewer ad-hoc data requests.
- **UX pattern**: Export button → format choice → async job → download link + email when ready.
- **Rails notes**: Async Sidekiq export job streams to S3/ActiveStorage; notify via Turbo Stream + email. XLSX via `caxlsx`, PDF via `Prawn`/`WickedPDF`, CSV streamed. Respect column authz.
- **Dependencies**: Sidekiq, ActiveStorage/S3, caxlsx/Prawn.
- **Effort**: M · **Impact**: High · **Priority**: P1
- **Risks**: Memory blowups on large exports, exporting unauthorized columns, PII leakage.
- **Guardrails**: Stream/batch rows, authz-scope columns, signed expiring download URLs, size caps, audit exports.
- **Accessibility**: Status announced, accessible download link.
- **Performance**: `find_each` batching, background generation, never load full set in memory.
- **Analytics**: Export volume by format/entity.
- **Acceptance criteria**: 1M-row export without OOM; authorized columns only; audited.
- **Quick-win**: Synchronous CSV of current filtered view (small sets).
- **Enterprise-scaled**: Async multi-format, scheduled recurring reports, branded PDF templates.

### 18. Scheduled/recurring reports & digests
- **Problem solved**: Stakeholders need periodic data without logging in.
- **Business value**: Executive visibility, reduced manual reporting labor.
- **UX pattern**: Schedule builder (cadence, recipients, format, filters) + management list.
- **Rails notes**: `report_schedules` table; a recurring Sidekiq-cron job renders + emails. Reuse export pipeline. Timezone-aware cadence.
- **Dependencies**: sidekiq-cron, export pipeline (17).
- **Effort**: M · **Impact**: Medium · **Priority**: P2
- **Risks**: Emailing stale/unauthorized data, timezone bugs, delivery failures.
- **Guardrails**: Re-authorize on generation, retry + DLQ, per-recipient scoping.
- **Accessibility**: Accessible schedule form.
- **Performance**: Stagger sends, reuse cached datasets.
- **Analytics**: Schedule count, open rates.
- **Acceptance criteria**: Reliable on-cadence delivery in recipient TZ; authorized content.
- **Quick-win**: Weekly digest email of one KPI set.
- **Enterprise-scaled**: Self-service schedule builder, per-recipient personalization, delivery analytics.

### 19. Interactive charts & drill-down analytics
- **Problem solved**: Static charts can't answer follow-up questions.
- **Business value**: Deeper self-service insight, fewer analyst requests.
- **UX pattern**: Hover tooltips, click-to-drill, cross-filtering, time-range brush, export chart.
- **Rails notes**: Server aggregates via SQL (grouped queries, materialized views for heavy ones); render with Chartkick+Groupdate or ship data to an apexcharts/ECharts Stimulus controller. Drill-down = Turbo Frame to filtered detail.
- **Dependencies**: Chart lib, Groupdate, (optional) materialized views.
- **Effort**: L · **Impact**: High · **Priority**: P1
- **Risks**: Heavy aggregation queries, chart overload, accessibility gaps.
- **Guardrails**: Pre-aggregate/materialize, cap series/points, timeouts, provide data-table fallback.
- **Accessibility**: Data-table equivalent, ARIA chart descriptions, keyboard focusable points, colorblind-safe palette.
- **Performance**: Materialized views + scheduled refresh, cache aggregates, downsample.
- **Analytics**: Chart interactions, drill-down paths.
- **Acceptance criteria**: Charts render <500ms P95; accessible table fallback; drill-down works.
- **Quick-win**: Chartkick line/bar on cached aggregates.
- **Enterprise-scaled**: Interactive drill-down, cross-filtering, materialized-view backend, custom chart builder.

### 20. Custom dashboard builder (drag-and-drop widgets)
- **Problem solved**: Fixed dashboards can't fit every team's KPIs.
- **Business value**: Self-service analytics, reduced custom-dev requests, stickiness.
- **UX pattern**: Widget palette, drag onto grid, configure data source/filters, save/share dashboards.
- **Rails notes**: `dashboards` + `dashboard_widgets` (type, config JSONB, position). Each widget = lazy Turbo Frame ViewComponent. Grid via Stimulus + Sortable/Gridstack. Data sources are allowlisted, policy-scoped query objects.
- **Dependencies**: Item 6, chart infra, grid lib.
- **Effort**: XL · **Impact**: High · **Priority**: P2
- **Risks**: Arbitrary query exposure, performance from many widgets, complexity.
- **Guardrails**: Allowlisted data sources only, per-widget authz, widget count/query caps, isolated frames.
- **Accessibility**: Keyboard grid editing, announced changes.
- **Performance**: Independent lazy loads, per-widget caching, concurrency limits.
- **Analytics**: Dashboard/widget creation, sharing, usage.
- **Acceptance criteria**: Users build/save/share dashboards; only authorized data; resilient to widget failure.
- **Quick-win**: Fixed set of configurable widgets (no free-form).
- **Enterprise-scaled**: Full builder, sharing/permissions, templated dashboards, governance.

### 21. Global filters & cross-page context
- **Problem solved**: Re-selecting the same date range/segment on every page is tedious.
- **Business value**: Coherent analysis, less repeated work, fewer mistakes.
- **UX pattern**: Sticky global filter bar (date range, tenant, segment) persisting across pages.
- **Rails notes**: Store global context in session/signed cookie; a `GlobalContext` object read by controllers; Turbo navigations preserve it. Reflect in URL for shareability.
- **Dependencies**: Session/cookie context.
- **Effort**: M · **Impact**: Medium · **Priority**: P2
- **Risks**: Hidden filters causing confusion, stale context, scope leaks.
- **Guardrails**: Always show active context, validate against authz, easy reset.
- **Accessibility**: Announced active filters, keyboard operable.
- **Performance**: Cache context-scoped aggregates.
- **Analytics**: Global filter usage.
- **Acceptance criteria**: Context persists across pages, always visible, resettable.
- **Quick-win**: Global date-range picker.
- **Enterprise-scaled**: Multi-dimension global context with URL sync and presets.

### 22. Responsive & mobile-first layouts
- **Problem solved**: Desktop-only layouts break on tablets/phones.
- **Business value**: Field/mobile access, broader usage, better SEO.
- **UX pattern**: Fluid grids, collapsible nav, touch targets ≥44px, priority-based content reflow.
- **Rails notes**: Mobile-first CSS (container queries where supported), responsive ViewComponents, `data-turbo` nav that collapses to drawer. Avoid device sniffing; use CSS breakpoints.
- **Dependencies**: Design system, CSS framework.
- **Effort**: L · **Impact**: High · **Priority**: P1
- **Risks**: Content hidden on mobile, touch conflicts, performance on low-end devices.
- **Guardrails**: No essential content hidden, test on real devices, tap-target minimums.
- **Accessibility**: Touch targets, zoom support, orientation support.
- **Performance**: Responsive images (`srcset`), defer offscreen, lighter mobile payloads.
- **Analytics**: Device breakdown, mobile task completion.
- **Acceptance criteria**: Usable 320px–4k; no horizontal scroll; tap targets ≥44px.
- **Quick-win**: Make top 5 pages responsive.
- **Enterprise-scaled**: Fully responsive design system, mobile-optimized flows, PWA (item 39).

### 23. Design system & component library
- **Problem solved**: Inconsistent UI, duplicated markup, slow feature delivery.
- **Business value**: Faster development, brand consistency, lower maintenance, easier a11y compliance.
- **UX pattern**: Documented reusable components with variants, states, and usage guidance.
- **Rails notes**: **ViewComponent** library + **Lookbook** for previews/docs. Tokens as CSS variables. Enforce via RuboCop custom cops + Lookbook in CI. Version the library internally.
- **Dependencies**: ViewComponent, Lookbook.
- **Effort**: L · **Impact**: High · **Priority**: P1
- **Risks**: Component sprawl, adoption resistance, over-abstraction.
- **Guardrails**: Governance/review for new components, deprecation policy, a11y baked into each component.
- **Accessibility**: Every component ships AA-compliant with keyboard support.
- **Performance**: Tree-shakeable CSS, minimal JS per component.
- **Analytics**: Component usage across codebase (static analysis).
- **Acceptance criteria**: Core components documented in Lookbook; new UI uses library; a11y-tested.
- **Quick-win**: Extract 10 most-repeated patterns into components.
- **Enterprise-scaled**: Full design system, tokens, Lookbook docs, CI enforcement, versioning.

### 24. Multi-step forms & wizards with progress
- **Problem solved**: Long forms overwhelm; abandonment is high; no save-and-resume.
- **Business value**: Higher completion rates for onboarding/applications, better data quality.
- **UX pattern**: Stepper with progress, per-step validation, save-and-resume, review step.
- **Rails notes**: Wizard via `wicked` gem or per-step Turbo Frame navigation persisting a draft record (`status: :draft`). Server-side validation per step. Draft autosave (item 12). Resume from last step.
- **Dependencies**: wicked/Turbo, draft persistence.
- **Effort**: M · **Impact**: High · **Priority**: P1
- **Risks**: Lost progress, validation gaps between steps, back-button breakage.
- **Guardrails**: Persist draft each step, validate server-side per step, support browser back.
- **Accessibility**: `aria-current` on step, error focus management, keyboard nav.
- **Performance**: Load steps on demand, autosave debounced.
- **Analytics**: Per-step drop-off funnel.
- **Acceptance criteria**: Save-and-resume works; per-step validation; back-button safe.
- **Quick-win**: 3-step wizard for the top conversion flow.
- **Enterprise-scaled**: Dynamic branching steps, conditional logic, cross-device resume.

### 25. Form validation & inline error UX
- **Problem solved**: Users submit and get bounced with unclear errors.
- **Business value**: Higher form completion, cleaner data, fewer support tickets.
- **UX pattern**: Real-time field validation, inline messages, error summary, prevent-submit until valid.
- **Rails notes**: Server-side validation is source of truth; Turbo Frame per field for async validation; mirror with lightweight client validation for instant feedback. `FormErrorComponent` renders inline + summary. Return 422 with Turbo Stream error partials.
- **Dependencies**: Turbo, ViewComponent.
- **Effort**: M · **Impact**: Medium · **Priority**: P1
- **Risks**: Client/server validation drift, over-aggressive validation, a11y gaps.
- **Guardrails**: Server-side is authoritative, validate on blur (not keystroke) for expensive checks.
- **Accessibility**: `aria-invalid`, `aria-describedby` errors, error summary with anchor links, focus first error.
- **Performance**: Debounce async validation, cache uniqueness checks.
- **Analytics**: Field-level error rates.
- **Acceptance criteria**: Errors inline + summarized; first error focused; server-authoritative.
- **Quick-win**: Inline errors + error summary on top forms.
- **Enterprise-scaled**: Real-time async validation, conditional rules, i18n error messages.

### 26. SSO & enterprise identity (SAML/OIDC)
- **Problem solved**: Enterprises require centralized identity; separate passwords are a security/UX liability.
- **Business value**: Enterprise sales unlock, reduced credential risk, faster provisioning.
- **UX pattern**: "Sign in with SSO" via org domain; IdP-initiated + SP-initiated flows; auto-provisioning.
- **Rails notes**: `omniauth-saml` / `openid_connect`; per-tenant IdP config in `identity_providers`. JIT user provisioning mapped to roles. Enforce SSO per tenant policy. SCIM (item 60) for lifecycle.
- **Dependencies**: OmniAuth, tenant IdP config, TLS.
- **Effort**: L · **Impact**: Critical · **Priority**: P1
- **Risks**: Auth bypass, misconfigured assertions, replay, tenant IdP confusion.
- **Guardrails**: Validate signatures/audience/timestamps, enforce HTTPS, rotate certs, per-tenant isolation, block password login when SSO enforced.
- **Accessibility**: Accessible SSO entry, clear error states.
- **Performance**: Cache IdP metadata.
- **Analytics**: SSO adoption, auth failures.
- **Acceptance criteria**: SP+IdP flows work; assertions validated; JIT provisioning maps roles; per-tenant isolated.
- **Quick-win**: OIDC with one IdP for one tenant.
- **Enterprise-scaled**: Multi-tenant SAML+OIDC, SCIM, enforced SSO, cert rotation automation.

### 27. Granular RBAC & permission management UI
- **Problem solved**: Coarse roles over/under-grant access; no self-service admin.
- **Business value**: Least-privilege compliance, delegated admin, audit readiness.
- **UX pattern**: Roles + permissions matrix, custom roles, per-resource grants, permission preview ("view as").
- **Rails notes**: Pundit policies + a permissions model (`roles`, `permissions`, `role_permissions`). Admin UI edits role matrix. "View as role" impersonates permission set (read-only preview). Cache resolved permissions per user.
- **Dependencies**: Pundit, roles schema.
- **Effort**: L · **Impact**: High · **Priority**: P1
- **Risks**: Privilege escalation, permission drift, complexity, cache staleness.
- **Guardrails**: Deny-by-default, prevent self-escalation, audit all permission changes (item 14), invalidate cache on change.
- **Accessibility**: Keyboard-operable matrix, clear labels.
- **Performance**: Cache permission resolution, invalidate on grant change.
- **Analytics**: Role usage, permission-denied events.
- **Acceptance criteria**: Deny-by-default; changes audited; no self-escalation; "view as" accurate.
- **Quick-win**: Fixed roles with Pundit, no custom-role UI.
- **Enterprise-scaled**: Custom roles, resource-level grants, delegated admin, permission analytics.

### 28. Multi-tenancy & workspace switching
- **Problem solved**: Users belonging to multiple orgs can't cleanly switch context.
- **Business value**: Agency/partner use cases, cleaner data isolation, upsell to multi-workspace.
- **UX pattern**: Workspace switcher, per-tenant branding/context, isolated data.
- **Rails notes**: Row-level tenancy via `acts_as_tenant` or a `current_tenant` scope enforced in a base controller + default scopes. Signed tenant in session. Consider schema-per-tenant (Apartment) only if isolation demands it. Every query tenant-scoped.
- **Dependencies**: Tenancy library, scoping discipline.
- **Effort**: L · **Impact**: High · **Priority**: P1
- **Risks**: Cross-tenant data leakage (critical), missed scopes, cache bleed.
- **Guardrails**: Enforce tenant scope at query layer (not just controllers), test cross-tenant isolation, namespace caches by tenant, block unscoped queries in CI.
- **Accessibility**: Accessible switcher, announce context change.
- **Performance**: Tenant-scoped indexes, cache partitioning.
- **Analytics**: Workspace switches, per-tenant usage.
- **Acceptance criteria**: Zero cross-tenant leakage (tested); switch preserves auth; caches isolated.
- **Quick-win**: Single-tenant-per-session scoping.
- **Enterprise-scaled**: Full multi-workspace, per-tenant branding, isolation tests in CI, tenant admin.

### 29. Comments, mentions & collaboration
- **Problem solved**: Discussion happens off-platform (email/Slack), losing context.
- **Business value**: Context retention, faster collaboration, engagement, reduced tool-switching.
- **UX pattern**: Threaded comments on records, @mentions with notifications, reactions, resolve threads.
- **Rails notes**: Polymorphic `comments` (commentable). @mention parsing links users → Noticed notifications. Real-time via Turbo Streams. Rich text via Action Text (sanitized). Resolve state on threads.
- **Dependencies**: Action Text, Noticed, Turbo Streams.
- **Effort**: L · **Impact**: Medium · **Priority**: P2
- **Risks**: XSS via rich text, notification spam, permission leaks in mentions.
- **Guardrails**: Sanitize Action Text, only mention/notify authorized users, rate-limit, audit.
- **Accessibility**: Semantic threads, keyboard compose, announced new comments.
- **Performance**: Paginate threads, eager-load authors, async notifications.
- **Analytics**: Comment volume, mention usage, resolution rate.
- **Acceptance criteria**: Threaded comments, authorized mentions notify, real-time, sanitized.
- **Quick-win**: Flat comments on one entity.
- **Enterprise-scaled**: Threads, mentions, reactions, resolve, real-time presence.

### 30. Real-time presence & collaborative editing
- **Problem solved**: Users unknowingly edit the same record, causing conflicts.
- **Business value**: Fewer conflicts, transparency, modern collaboration feel.
- **UX pattern**: Avatars of active viewers, "editing now" indicators, cursors (advanced), lock warnings.
- **Rails notes**: Action Cable presence channel per record; broadcast join/leave. For co-editing, integrate a CRDT (Yjs) via a Stimulus controller + WS relay; otherwise optimistic locking + presence warnings.
- **Dependencies**: Action Cable, (advanced) Yjs/CRDT.
- **Effort**: XL · **Impact**: Medium · **Priority**: P3
- **Risks**: Scaling presence, conflict complexity, connection churn.
- **Guardrails**: Authorize presence per record, coalesce updates, fall back to locking.
- **Accessibility**: Announce presence changes non-intrusively.
- **Performance**: AnyCable for scale, throttle cursor updates.
- **Analytics**: Concurrent-edit frequency.
- **Acceptance criteria**: Accurate presence; conflict-safe; authorized-only.
- **Quick-win**: Presence avatars + "someone is editing" warning.
- **Enterprise-scaled**: Full CRDT co-editing with cursors.

### 31. Advanced date/time & timezone handling
- **Problem solved**: Timezone confusion causes missed deadlines and data misreads.
- **Business value**: Trust in temporal data, fewer scheduling errors, global usability.
- **UX pattern**: Display in user's TZ with explicit label, relative times ("2h ago"), TZ-aware pickers.
- **Rails notes**: Store UTC; `Time.zone` set per-user from `users.timezone`; `l()` for localized formats; relative time via `time_ago_in_words` or a `local-time` Stimulus controller. Always render TZ label.
- **Dependencies**: local-time (optional), user TZ preference.
- **Effort**: S · **Impact**: Medium · **Priority**: P2
- **Risks**: DST bugs, mixed TZ display, off-by-one dates.
- **Guardrails**: UTC storage always, explicit TZ labels, test DST boundaries.
- **Accessibility**: Absolute time in `title`/`aria-label` alongside relative.
- **Performance**: Client-side relative-time updates (no server round-trips).
- **Analytics**: N/A.
- **Acceptance criteria**: All times in user TZ with label; DST-correct; relative + absolute available.
- **Quick-win**: Set `Time.zone` per user + labels.
- **Enterprise-scaled**: TZ-aware scheduling, per-tenant default TZ, DST-tested.

### 32. Internationalization & localization (i18n/l10n)
- **Problem solved**: Single-language product limits global reach.
- **Business value**: Market expansion, compliance in regulated locales, inclusivity.
- **UX pattern**: Language switcher, localized content/dates/numbers/currency, RTL support.
- **Rails notes**: Rails i18n with locale files; `I18n.locale` from user pref/`Accept-Language`; extract all strings (no hardcoded copy). Number/currency via `number_to_currency`. RTL via `dir` + logical CSS properties. Use `i18n-tasks` to find missing keys in CI.
- **Dependencies**: i18n, i18n-tasks, translation workflow.
- **Effort**: L · **Impact**: Medium · **Priority**: P2
- **Risks**: Missing translations, layout breakage (long strings/RTL), hardcoded strings.
- **Guardrails**: CI check for missing keys + hardcoded strings, pseudo-localization testing, RTL tests.
- **Accessibility**: `lang` attribute, RTL AT support, translated ARIA labels.
- **Performance**: Cache translations, lazy-load locale bundles.
- **Analytics**: Locale usage.
- **Acceptance criteria**: No hardcoded strings; locale switch works; RTL renders correctly; numbers/dates localized.
- **Quick-win**: Extract strings + add one locale.
- **Enterprise-scaled**: Full l10n pipeline, RTL, translation management integration, per-tenant locales.

### 33. Feature flags & progressive rollout
- **Problem solved**: Risky big-bang releases; can't target features to segments.
- **Business value**: Safer releases, experimentation, gradual rollout, instant kill-switch.
- **UX pattern**: Invisible to users; admin panel to toggle flags by %/segment/tenant.
- **Rails notes**: **Flipper** with a UI. Gate features by actor/group/percentage. Wrap new UI/endpoints in `Flipper.enabled?(:feature, current_user)`. Store in DB/Redis. Kill-switch for incidents.
- **Dependencies**: Flipper, Redis/DB.
- **Effort**: S · **Impact**: High · **Priority**: P0
- **Risks**: Flag debt, inconsistent flag checks, stale flags.
- **Guardrails**: Flag naming/ownership convention, cleanup policy, default-off for risky features, audit toggles.
- **Accessibility**: N/A (infrastructure).
- **Performance**: Cache flag state, avoid per-request DB hits.
- **Analytics**: Flag exposure by cohort.
- **Acceptance criteria**: Features toggleable by %/segment/tenant; instant kill-switch; audited.
- **Quick-win**: Flipper + boolean flags.
- **Enterprise-scaled**: Percentage/segment/tenant targeting, flag lifecycle governance, experiment integration.

### 34. A/B testing & experimentation
- **Problem solved**: Decisions made on opinion, not evidence.
- **Business value**: Data-driven optimization, measurable conversion lift, reduced risk.
- **UX pattern**: Invisible variant assignment; results dashboard for PMs.
- **Rails notes**: `split` gem or a lightweight assignment on top of Flipper; sticky assignment per user; log exposures + conversions to analytics warehouse. Guard against sample-ratio mismatch.
- **Dependencies**: Feature flags (33), analytics pipeline (49).
- **Effort**: M · **Impact**: Medium · **Priority**: P2
- **Risks**: Peeking/false positives, contaminated experiments, sticky-assignment bugs.
- **Guardrails**: Predefined sample size + significance, sticky assignment, one experiment per surface, SRM checks.
- **Accessibility**: Variants must all meet a11y bar.
- **Performance**: Cache assignment, async exposure logging.
- **Analytics**: Exposure/conversion per variant, significance.
- **Acceptance criteria**: Sticky assignment; significance-tested; no SRM; results dashboard.
- **Quick-win**: Single 50/50 test on one CTA.
- **Enterprise-scaled**: Experiment platform, multivariate, guardrail metrics, auto-stop.

### 35. Rich media handling & optimized images
- **Problem solved**: Large unoptimized media slows pages; inconsistent upload UX.
- **Business value**: Faster pages (SEO/conversion), lower bandwidth cost, better UX.
- **UX pattern**: Drag-drop upload, progress, previews, responsive/lazy images, video handling.
- **Rails notes**: Active Storage + `image_processing` (libvips) for variants; serve responsive `srcset`; direct-to-S3 uploads for large files; lazy-load with `loading="lazy"`. Validate content-type + scan.
- **Dependencies**: Active Storage, libvips, S3/CDN.
- **Effort**: M · **Impact**: Medium · **Priority**: P2
- **Risks**: Malicious uploads, huge files, slow variant generation, unscanned content.
- **Guardrails**: Content-type + magic-byte validation, size limits, virus scan, generate variants async, signed URLs.
- **Accessibility**: Required alt text, accessible upload control.
- **Performance**: libvips variants, CDN, lazy-load, modern formats (WebP/AVIF).
- **Analytics**: Upload volume, media load performance.
- **Acceptance criteria**: Uploads validated + scanned; responsive images served; variants async.
- **Quick-win**: Active Storage + lazy images + size validation.
- **Enterprise-scaled**: Direct S3 upload, AVIF/WebP pipeline, CDN, DAM integration.

### 36. Global error handling & friendly error pages
- **Problem solved**: Raw stack traces / generic 500s erode trust and leak info.
- **Business value**: Trust, security (no info leak), faster recovery, support deflection.
- **UX pattern**: Branded 404/500/403 pages with recovery actions + reference ID; graceful degradation.
- **Rails notes**: Custom `rescue_from` + dynamic error pages (not static public/); include a correlation ID (from request) shown to user + logged. Report to Sentry/Honeybadger. Turbo-aware error frames.
- **Dependencies**: Error tracker (Sentry), correlation IDs.
- **Effort**: S · **Impact**: Medium · **Priority**: P1
- **Risks**: Info leakage in errors, swallowed exceptions, unhandled edge cases.
- **Guardrails**: Never expose internals to users, always log with correlation ID, never silently swallow.
- **Accessibility**: Semantic error pages, focus on message, keyboard recovery actions.
- **Performance**: Lightweight error pages.
- **Analytics**: Error rates by type/page, correlation-ID lookup.
- **Acceptance criteria**: Friendly branded pages; correlation ID surfaced; errors reported; no info leak.
- **Quick-win**: Branded 404/500 + Sentry.
- **Enterprise-scaled**: Correlation-ID tracing, graceful degradation, self-service error reference lookup.

### 37. Undo, soft-delete & recovery
- **Problem solved**: Accidental deletions cause data loss and support escalations.
- **Business value**: User confidence, reduced data-loss incidents, lower support burden.
- **UX pattern**: "Undo" toast after destructive actions, trash/archive with restore, retention window.
- **Rails notes**: Soft-delete via `discard` gem (`discarded_at`) or a `status` enum; default scope excludes discarded. Undo toast triggers a restore endpoint (Turbo Stream). Purge job after retention window. Never hard-delete without confirmation + retention.
- **Dependencies**: discard gem, Sidekiq purge job.
- **Effort**: M · **Impact**: High · **Priority**: P1
- **Risks**: "Deleted" data lingering (privacy), scope leaks showing discarded rows, storage growth.
- **Guardrails**: Default scope excludes discarded everywhere, hard-purge after retention for GDPR, audit deletions.
- **Accessibility**: Undo announced via `aria-live`, keyboard-accessible undo.
- **Performance**: Index `discarded_at`, background purge.
- **Analytics**: Delete/restore rates.
- **Acceptance criteria**: Undo works; discarded excluded from all queries; purged post-retention; audited.
- **Quick-win**: Soft-delete + undo toast on critical entities.
- **Enterprise-scaled**: Universal soft-delete, trash UI, retention automation, GDPR purge.

### 38. Global loading/progress & connection status
- **Problem solved**: Users unsure whether the app is working or frozen; offline confusion.
- **Business value**: Perceived reliability, reduced duplicate submissions, trust.
- **UX pattern**: Top progress bar on navigation, offline banner, request retry indicators.
- **Rails notes**: Turbo emits navigation events → Stimulus drives a top progress bar (like NProgress). Detect offline via `navigator.onLine` + failed requests; show banner + queue safe retries. Disable submit buttons during in-flight.
- **Dependencies**: Turbo events, Stimulus.
- **Effort**: S · **Impact**: Medium · **Priority**: P2
- **Risks**: False offline signals, stuck progress bars, double-submit.
- **Guardrails**: Timeout progress bar, idempotent submissions, disable buttons on submit.
- **Accessibility**: `aria-live` connection status, don't rely on color alone.
- **Performance**: CSS-driven progress, minimal JS.
- **Analytics**: Offline occurrences, retry rates.
- **Acceptance criteria**: Progress on all navigations; offline banner; no double-submit.
- **Quick-win**: Turbo progress bar + submit-disable.
- **Enterprise-scaled**: Offline queueing, retry with backoff, connection-quality awareness.

### 39. Progressive Web App (installable, offline-capable)
- **Problem solved**: No install, no offline, no push on mobile web.
- **Business value**: App-like engagement without app stores, offline field use, push re-engagement.
- **UX pattern**: Install prompt, offline shell, background sync, web push.
- **Rails notes**: Manifest + service worker (via `serviceworker-rails` or hand-rolled, careful with Turbo). Cache app shell + read-only data; queue writes for background sync. Web Push via `web-push` gem tied to Noticed.
- **Dependencies**: Service worker, web-push, HTTPS.
- **Effort**: L · **Impact**: Medium · **Priority**: P3
- **Risks**: Stale caches, SW update bugs, offline data conflicts.
- **Guardrails**: Versioned cache + skipWaiting strategy, conflict resolution on sync, don't cache sensitive data.
- **Accessibility**: Install prompt accessible, offline states announced.
- **Performance**: Precache shell, runtime-cache assets.
- **Analytics**: Install rate, offline usage, push CTR.
- **Acceptance criteria**: Installable; offline shell works; push delivers; caches version-safe.
- **Quick-win**: Manifest + installability + basic offline shell.
- **Enterprise-scaled**: Background sync, offline writes, push campaigns, cache governance.

### 40. Smart defaults & personalized recommendations
- **Problem solved**: Users face blank inputs and too many choices.
- **Business value**: Faster task completion, higher engagement, perceived intelligence.
- **UX pattern**: Pre-filled sensible defaults, "recommended for you", recently used, predictive next-step.
- **Rails notes**: Derive defaults from user history/context (recent selections, role). Simple heuristics first (most-recent, most-frequent); log signals to a `user_signals` table for later ML. Render as pre-selected + easily overridable.
- **Dependencies**: Usage signal capture.
- **Effort**: M · **Impact**: Medium · **Priority**: P2
- **Risks**: Wrong defaults causing errors, filter bubbles, privacy concerns.
- **Guardrails**: Always overridable, explain recommendations, respect privacy prefs.
- **Accessibility**: Defaults announced, not trapping keyboard users.
- **Performance**: Precompute recommendations async, cache per user.
- **Analytics**: Default acceptance/override rate, recommendation CTR.
- **Acceptance criteria**: Sensible overridable defaults; recommendations relevant; privacy-respecting.
- **Quick-win**: "Recently used" + most-frequent defaults.
- **Enterprise-scaled**: ML-driven recommendations, contextual next-best-action, explainability.

---

## Tier 3 — Growth, Trust & Platform (Items 41–75)

> Condensed format for breadth. Each item retains all required dimensions.

### 41. Two-factor authentication (TOTP + WebAuthn)
- **Problem**: Password-only auth is breachable. **Value**: Account security, compliance, enterprise trust. **UX**: Enrollment flow, backup codes, remember-device, passkeys. **Approach**: TOTP + WebAuthn/passkeys, enforced per policy.
- **Rails**: `rotp` for TOTP, `webauthn-ruby` for passkeys; `mfa_credentials` table; enforce in a before_action; encrypted secrets (Active Record Encryption). **Deps**: rotp, webauthn. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: Lockout, secret leakage. **Guardrails**: Encrypted secrets, backup codes, recovery flow, rate-limit attempts, audit. **A11y**: Accessible enrollment, screen-reader codes. **Perf**: Negligible. **Analytics**: MFA adoption, lockout rate. **Acceptance**: TOTP+passkey enroll/verify; recovery works; enforced per tenant.
- **Quick-win**: TOTP + backup codes. **Enterprise**: WebAuthn passkeys, enforced MFA, adaptive risk-based challenges.

### 42. Session management & device visibility
- **Problem**: Users can't see/revoke active sessions. **Value**: Security, trust, compromise recovery. **UX**: Active sessions list (device, location, last active) + revoke. **Approach**: Track sessions server-side, revoke individually/all.
- **Rails**: DB-backed sessions (`activerecord-session_store` or custom `sessions` table); log IP/UA/geo; revoke = destroy session. **Deps**: DB sessions. **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Session fixation, stale geo. **Guardrails**: Rotate on privilege change, revoke-all on password reset, secure cookies. **A11y**: Accessible list + revoke. **Perf**: Index session lookups. **Analytics**: Concurrent sessions. **Acceptance**: List + revoke works; revoke-all on reset.
- **Quick-win**: List + revoke-all. **Enterprise**: Per-device revoke, geo/anomaly alerts, forced re-auth.

### 43. Rate limiting & abuse protection
- **Problem**: Brute-force, scraping, DoS. **Value**: Availability, cost control, security. **UX**: Invisible; friendly throttle message when hit. **Approach**: Per-IP/user/endpoint limits with backoff.
- **Rails**: **Rack::Attack** — throttle logins, API, search; block bad actors; exponential backoff. **Deps**: Rack::Attack, Redis. **Effort**: S · **Impact**: High · **Priority**: P0.
- **Risks**: Blocking legit users, shared-IP false positives. **Guardrails**: Per-user + per-IP tiers, allowlists, monitoring, graceful 429 with Retry-After. **A11y**: Accessible 429 page. **Perf**: Redis-backed counters. **Analytics**: Throttle events. **Acceptance**: Abuse throttled; legit unaffected; 429 with Retry-After.
- **Quick-win**: Throttle login + search. **Enterprise**: Adaptive limits, per-tenant quotas, bot detection.

### 44. API & webhook platform for integrations
- **Problem**: No programmatic access blocks integrations. **Value**: Ecosystem, retention, enterprise integration revenue. **UX**: API keys UI, webhook config, docs, logs. **Approach**: Versioned REST/GraphQL + signed webhooks with retries.
- **Rails**: Namespaced `/api/v1`, token auth (`api_keys` hashed), rate-limited; webhooks via Sidekiq with HMAC signature + retry/backoff + delivery log. OpenAPI docs. **Deps**: Sidekiq, OpenAPI. **Effort**: XL · **Impact**: High · **Priority**: P2.
- **Risks**: Key leakage, webhook replay, unbounded retries. **Guardrails**: Hashed keys, scoped tokens, HMAC + timestamp on webhooks, capped retries + DLQ, per-key rate limits, audit. **A11y**: Accessible key/webhook UI. **Perf**: Async delivery. **Analytics**: API usage, webhook success rate. **Acceptance**: Versioned API; signed webhooks with retries; scoped keys; documented.
- **Quick-win**: Read-only API + one webhook event. **Enterprise**: Full CRUD API, GraphQL, webhook subscriptions UI, delivery dashboard, SDKs.

### 45. Status page & incident communication
- **Problem**: Outages create support floods; no transparency. **Value**: Trust, reduced support load, SLA credibility. **UX**: Public status page, component health, incident history, subscribe. **Approach**: Health checks feed status; incident posts + subscriber notifications.
- **Rails**: Health-check endpoints per dependency; a `status_incidents` model; public page (cached at edge); email/webhook subscriptions. **Deps**: Health checks, CDN cache. **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Stale/false status, exposing internals. **Guardrails**: Automated + manual controls, no sensitive detail, decouple status infra from main app. **A11y**: Accessible status semantics. **Perf**: Edge-cached, independent hosting. **Analytics**: Subscribers, incident views. **Acceptance**: Real-time component status; incident history; subscriptions.
- **Quick-win**: Static status + manual incidents. **Enterprise**: Automated health-driven status, subscriptions, SLA reporting.

### 46. In-app changelog & "What's new"
- **Problem**: Users miss new features; low adoption. **Value**: Feature adoption, engagement, reduced "can you add X" (already exists). **UX**: Changelog panel, unread badge, targeted highlights. **Approach**: Versioned entries, per-user read state, optional targeting.
- **Rails**: `changelog_entries` (title, body, published_at, audience); unread via `user_id`/`last_seen_changelog_at`. Markdown (sanitized). Turbo panel. **Deps**: Markdown renderer. **Effort**: S · **Impact**: Medium · **Priority**: P2.
- **Risks**: Notification fatigue, stale entries. **Guardrails**: Sanitize, targeting, dismissible. **A11y**: Accessible panel, badge announced. **Perf**: Cache rendered entries. **Analytics**: Changelog opens, feature CTR. **Acceptance**: Unread badge; targeted entries; sanitized.
- **Quick-win**: Simple list + unread badge. **Enterprise**: Segment-targeted, linked feature tours, adoption analytics.

### 47. Favorites, bookmarks & pinning
- **Problem**: Frequent records/pages are hard to re-find. **Value**: Efficiency, personalization, stickiness. **UX**: Star/pin records, pinned section in nav, reorder. **Approach**: Polymorphic favorites per user.
- **Rails**: Polymorphic `favorites` (user, favoritable); star toggle via Turbo Stream; pinned nav section. **Deps**: Turbo. **Effort**: S · **Impact**: Medium · **Priority**: P2.
- **Risks**: Favoriting unauthorized records later revoked. **Guardrails**: Re-authorize on render, prune orphans. **A11y**: Star toggle labeled, state announced. **Perf**: Index favorites, cache list. **Analytics**: Favorite usage. **Acceptance**: Star/unstar; pinned nav; authorized-only.
- **Quick-win**: Star records + favorites list. **Enterprise**: Cross-entity favorites, reorder, shared team pins.

### 48. Global activity/notification digest emails
- **Problem**: Disengaged users don't return. **Value**: Re-engagement, retention. **UX**: Periodic personalized digest of activity/insights. **Approach**: Scheduled per-user digest respecting prefs.
- **Rails**: Sidekiq-cron digest job aggregates per-user Noticed events + KPIs; respects `notification_preferences`; unsubscribe link. **Deps**: Noticed, sidekiq-cron. **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Spam perception, unauthorized data in email. **Guardrails**: Respect prefs + quiet hours, re-authorize content, one-click unsubscribe (CAN-SPAM). **A11y**: Accessible HTML email. **Perf**: Batch, cache aggregates. **Analytics**: Open/click/unsub. **Acceptance**: Personalized, prefs-honored, unsubscribable.
- **Quick-win**: Weekly activity summary. **Enterprise**: Smart-frequency, ML-curated content, engagement optimization.

### 49. Product analytics & event instrumentation
- **Problem**: No visibility into how features are used. **Value**: Data-driven roadmap, retention insight, funnel optimization. **UX**: Invisible; internal dashboards. **Approach**: Consistent event schema → warehouse.
- **Rails**: Central `Analytics.track(event, user, props)` wrapper (Ahoy for first-party or vendor SDK); async to warehouse via Sidekiq; consistent naming taxonomy. **Deps**: Ahoy/Segment, warehouse. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: PII in events, event sprawl, sampling bias. **Guardrails**: PII scrubbing, event schema governance, consent-gated (item 50), async. **A11y**: N/A. **Perf**: Async, batched. **Analytics**: Meta (event volume/health). **Acceptance**: Key funnels instrumented; PII-safe; consistent schema.
- **Quick-win**: Ahoy on core funnels. **Enterprise**: Full event taxonomy, warehouse, self-serve BI, governance.

### 50. Cookie consent & privacy controls (GDPR/CCPA)
- **Problem**: Non-compliant tracking = legal/fines. **Value**: Legal compliance, trust, market access. **UX**: Consent banner, granular toggles, preference center, data export/delete. **Approach**: Consent-gated scripts; DSAR workflows.
- **Rails**: Consent stored per user/visitor; analytics/marketing scripts gated on consent; DSAR (export/delete) via Sidekiq jobs; data-processing register. **Deps**: Consent store. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: Firing trackers pre-consent, incomplete deletion. **Guardrails**: Default-deny non-essential, honor DNT/GPC, complete cascade delete, audit DSARs. **A11y**: Accessible banner (not a dark pattern). **Perf**: Defer gated scripts. **Analytics**: Consent rates. **Acceptance**: No tracking pre-consent; DSAR export/delete works; audited.
- **Quick-win**: Consent banner + gate analytics. **Enterprise**: Preference center, automated DSAR, consent audit, regional policies.

### 51. Accessibility compliance program (WCAG 2.2 AA)
- **Problem**: Inaccessible UI excludes users + legal risk (ADA/EAA). **Value**: Inclusivity, legal compliance, larger market, better SEO. **UX**: Fully keyboard/AT-operable, AA contrast, focus management. **Approach**: A11y baked into design system + automated + manual testing.
- **Rails**: `axe-core` in system tests (Capybara), a11y linting in CI, ViewComponent a11y baseline; skip-links, landmarks, focus management. **Deps**: axe, Capybara. **Effort**: L · **Impact**: High · **Priority**: P1.
- **Risks**: Regression, partial coverage. **Guardrails**: CI a11y gates, manual AT audits, VPAT maintained. **A11y**: The whole item. **Perf**: N/A. **Analytics**: A11y issue counts. **Acceptance**: Zero critical axe violations on key flows; keyboard-complete; AA contrast.
- **Quick-win**: Fix top violations + skip links. **Enterprise**: WCAG 2.2 AA program, CI gates, VPAT, ongoing audits.

### 52. Performance budget & Core Web Vitals program
- **Problem**: Slow pages hurt conversion, SEO, satisfaction. **Value**: Conversion lift, SEO ranking, cost efficiency. **UX**: Fast LCP/INP/CLS. **Approach**: Budgets enforced in CI + RUM monitoring.
- **Rails**: Turbo Drive for fast nav; fragment caching (`cache` helper) + Russian-doll caching; `bootsnap`; asset fingerprinting + CDN; RUM (`web-vitals` → analytics). Lighthouse CI budgets. **Deps**: CDN, RUM, Lighthouse CI. **Effort**: L · **Impact**: High · **Priority**: P1.
- **Risks**: Cache invalidation bugs, regression. **Guardrails**: Perf budgets in CI, cache-key discipline, RUM alerts. **A11y**: N/A. **Perf**: The whole item. **Analytics**: CWV field data. **Acceptance**: LCP <2.5s, INP <200ms, CLS <0.1 (P75 field); CI budget enforced.
- **Quick-win**: Fragment caching + CDN + image opt. **Enterprise**: Budgets in CI, RUM, per-route SLOs, regression alerts.

### 53. Fragment & HTTP caching strategy
- **Problem**: Repeated expensive renders/queries. **Value**: Speed, lower infra cost, scalability. **UX**: Faster loads. **Approach**: Multi-layer caching (fragment, HTTP, CDN).
- **Rails**: Russian-doll fragment caching keyed on `updated_at`; `stale?`/`fresh_when` for HTTP conditional GET; CDN for public assets; `Cache-Control` headers. Tenant-namespaced keys. **Deps**: Redis/Memcached, CDN. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: Stale data, cache poisoning, cross-tenant bleed. **Guardrails**: Key on record version + tenant, auto-expire, no PII in shared caches. **A11y**: N/A. **Perf**: The whole item. **Analytics**: Cache hit rate. **Acceptance**: >80% hit rate on hot fragments; no stale/cross-tenant. 
- **Quick-win**: Fragment cache top templates. **Enterprise**: Multi-layer, CDN edge caching, automated invalidation.

### 54. Background job visibility & reliability
- **Problem**: Async failures are invisible; jobs silently fail. **Value**: Reliability, faster incident response, trust. **UX**: Admin job dashboard; user-facing job progress. **Approach**: Monitored queues, retries, DLQ, alerting.
- **Rails**: Sidekiq + Web UI (secured); retries with backoff; dead set monitoring + alerts; idempotent jobs; `sidekiq-cron` for scheduled. **Deps**: Sidekiq, Redis. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: Silent failures, poison jobs, queue backup. **Guardrails**: Idempotency, capped retries + DLQ + alerting, queue latency SLOs, never swallow errors. **A11y**: Accessible progress UI. **Perf**: Queue prioritization. **Analytics**: Job success/latency. **Acceptance**: Failures alerted; DLQ monitored; idempotent; progress visible.
- **Quick-win**: Secured Sidekiq UI + DLQ alerts. **Enterprise**: Per-queue SLOs, auto-retry policies, user-facing progress everywhere.

### 55. Observability: tracing, logging, error tracking
- **Problem**: Hard to debug prod issues; no correlation. **Value**: Faster MTTR, reliability, proactive detection. **UX**: Invisible; correlation IDs surfaced in errors. **Approach**: Structured logs + distributed tracing + error tracking.
- **Rails**: OpenTelemetry instrumentation; structured JSON logs (`lograge` + custom fields incl. `request_id`, `tenant_id`); Sentry/Honeybadger; APM (Datadog/Scout). Correlation ID through jobs. **Deps**: OTel, APM, error tracker. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: PII in logs, log volume cost. **Guardrails**: PII scrubbing, sampling, retention policy, structured schema. **A11y**: N/A. **Perf**: Async logging, tail sampling. **Analytics**: Error/latency dashboards. **Acceptance**: Correlated traces across web+jobs; errors tracked; PII-safe logs.
- **Quick-win**: Lograge + Sentry + request IDs. **Enterprise**: Full OTel tracing, APM, SLO dashboards, alerting.

### 56. Onboarding checklists & activation milestones
- **Problem**: Users don't reach "aha" moment. **Value**: Activation, retention, expansion. **UX**: Progress checklist, milestone rewards, contextual nudges. **Approach**: Track activation events, guide to completion.
- **Rails**: `activation_milestones` per user; checklist ViewComponent driven by real event completion; nudges via Noticed. **Deps**: Analytics events (49), Noticed. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: Nagging, irrelevant steps. **Guardrails**: Dismissible, role-relevant, completion-based (not time-based). **A11y**: Accessible checklist, progress announced. **Perf**: Cache progress. **Analytics**: Activation funnel. **Acceptance**: Real-event-driven; dismissible; role-relevant.
- **Quick-win**: Static 5-step checklist. **Enterprise**: Segment-specific paths, rewards, activation analytics.

### 57. Referral & invitation flows
- **Problem**: Growth relies solely on paid acquisition. **Value**: Viral growth, lower CAC, network effects. **UX**: Invite teammates, referral links, reward tracking. **Approach**: Trackable invites with attribution + rewards.
- **Rails**: `invitations` (token, inviter, email, status); accept flow provisions user into tenant; referral attribution; reward ledger. **Deps**: Email, tenancy (28). **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Invite spam, fraud, self-referral. **Guardrails**: Rate-limit invites, fraud checks, one reward per unique conversion, expiring tokens. **A11y**: Accessible invite flow. **Perf**: Async sends. **Analytics**: Invite→signup→activation funnel. **Acceptance**: Trackable invites; attributed; fraud-guarded.
- **Quick-win**: Teammate email invites. **Enterprise**: Referral program, rewards, fraud detection, attribution analytics.

### 58. Billing, plans & usage metering UI
- **Problem**: No self-service billing = sales friction + churn. **Value**: Revenue, self-service upsell, transparency. **UX**: Plan comparison, upgrade/downgrade, usage meters, invoices. **Approach**: Provider integration + usage tracking + entitlements.
- **Rails**: Stripe via `pay` gem; `subscriptions`/`plan_entitlements`; usage metering to Stripe; webhook-driven state; entitlement checks gate features. **Deps**: Stripe/pay, webhooks (44). **Effort**: L · **Impact**: High · **Priority**: P1.
- **Risks**: Billing bugs (critical), entitlement bypass, webhook races. **Guardrails**: Idempotent webhooks, reconcile with provider as truth, entitlement server-side, audit billing events, never trust client. **A11y**: Accessible billing UI. **Perf**: Cache entitlements. **Analytics**: MRR, churn, upgrade rate. **Acceptance**: Self-service plan changes; accurate metering; entitlements enforced.
- **Quick-win**: Stripe Checkout + plan display. **Enterprise**: Usage-based billing, proration, dunning, invoicing, entitlement engine.

### 59. Admin console & impersonation (secure)
- **Problem**: Support can't diagnose user issues; risky manual DB edits. **Value**: Faster support, safer ops, reduced escalations. **UX**: Admin panel, user lookup, secure "log in as" with banner. **Approach**: Gated impersonation with full audit.
- **Rails**: Admin namespace (Pundit-gated to staff); impersonation via `pretender`/custom with a persistent banner + audit log; read-only by default, elevated actions double-confirmed. **Deps**: Pundit, audit (14). **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Privilege abuse, invisible impersonation, data exposure. **Guardrails**: Full audit of impersonation, visible banner, time-boxed, consent/policy, no password access. **A11y**: Accessible admin + announced banner. **Perf**: N/A. **Analytics**: Impersonation frequency. **Acceptance**: Audited, banner-visible, gated, time-boxed impersonation.
- **Quick-win**: Admin user lookup (read-only). **Enterprise**: Secure impersonation, granular admin RBAC, full audit, break-glass workflow.

### 60. User provisioning & SCIM lifecycle
- **Problem**: Manual user management doesn't scale for enterprises. **Value**: Enterprise readiness, security (deprovisioning), reduced admin. **UX**: Auto provision/deprovision from IdP. **Approach**: SCIM 2.0 endpoints mapped to roles.
- **Rails**: SCIM 2.0 controller (`Users`/`Groups`); map IdP groups → roles; deactivate on deprovision; token-authenticated. **Deps**: SSO (26), RBAC (27). **Effort**: L · **Impact**: Medium · **Priority**: P2.
- **Risks**: Orphaned access, sync drift, cross-tenant. **Guardrails**: Immediate deprovision on removal, per-tenant SCIM token, reconcile job, audit. **A11y**: N/A. **Perf**: Async bulk sync. **Analytics**: Provisioning events. **Acceptance**: SCIM create/update/deactivate; role mapping; per-tenant isolated.
- **Quick-win**: SCIM user create/deactivate. **Enterprise**: Full SCIM users+groups, role mapping, reconciliation, audit.

### 61. Content moderation & safety (UGC)
- **Problem**: User-generated content can be abusive/illegal. **Value**: Brand safety, legal compliance, user protection. **UX**: Report button, moderation queue, auto-filtering. **Approach**: Automated filters + human review queue.
- **Rails**: Reports model; profanity/PII/toxicity filters (async); moderation queue for staff; hide-pending-review. **Deps**: Moderation API (optional), Sidekiq. **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Over/under-moderation, legal exposure, moderator burnout. **Guardrails**: Appeal process, audit decisions, escalation for illegal content, human-in-loop. **A11y**: Accessible report/queue. **Perf**: Async scanning. **Analytics**: Report volume, action rates. **Acceptance**: Report→queue→action; auto-filter; appealable; audited.
- **Quick-win**: Report button + manual queue. **Enterprise**: Auto-moderation, ML toxicity, appeals, transparency reports.

### 62. Data import & mapping wizard
- **Problem**: Onboarding data via API is too technical; CSV imports break. **Value**: Faster onboarding, migration from competitors, self-service. **UX**: Upload → column-map → preview → validate → import with error report. **Approach**: Guided mapping + validation + async import.
- **Rails**: Upload to Active Storage; parse header → mapping UI; validate rows; async Sidekiq import with per-row error report + partial success. **Deps**: Sidekiq, CSV parsing. **Effort**: L · **Impact**: High · **Priority**: P1.
- **Risks**: Bad data, huge files, injection (CSV formula), duplicates. **Guardrails**: Validate + sanitize (strip `=+-@` leading), size limits, dedupe, dry-run preview, rollback on threshold failure. **A11y**: Accessible wizard. **Perf**: Stream/batch, async. **Analytics**: Import success rate. **Acceptance**: Mapping + preview + validation + error report; partial success handled.
- **Quick-win**: CSV import with fixed columns. **Enterprise**: Mapping wizard, validation rules, dedupe, scheduled imports, connectors.

### 63. Global toast/snackbar & feedback system
- **Problem**: Inconsistent, missed success/error feedback. **Value**: Clarity, trust, reduced confusion. **UX**: Consistent toasts (success/error/info/warning), stacking, auto-dismiss, action buttons. **Approach**: Central toast system driven by server + client events.
- **Rails**: Flash → Turbo Stream toast partials; Stimulus `toast_controller` for stacking/dismiss/undo actions. `ToastComponent` variants. **Deps**: Turbo, Stimulus. **Effort**: S · **Impact**: Medium · **Priority**: P1.
- **Risks**: Toast overload, dismissed-too-fast, a11y gaps. **Guardrails**: Queue/limit concurrent, persist errors until dismissed, don't rely on color alone. **A11y**: `role="status"`/`role="alert"`, `aria-live`, keyboard-dismissible. **Perf**: Lightweight. **Analytics**: N/A. **Acceptance**: Consistent toasts; a11y-announced; errors persistent.
- **Quick-win**: Flash-to-toast bridge. **Enterprise**: Full feedback system with undo, action toasts, queuing.

### 64. Guided search & filter suggestions
- **Problem**: Users don't know how to query effectively. **Value**: Better self-service, discovery, reduced zero-results. **UX**: Query suggestions, "did you mean", recent/popular searches, filter chips. **Approach**: Suggestion engine from history + synonyms.
- **Rails**: Suggestions from popular queries + trigram similarity; synonym dictionary; filter chips reflect active state. Extends items 5/16. **Deps**: Search infra (5). **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Irrelevant suggestions, privacy (leaking others' queries). **Guardrails**: Aggregate/anonymize popular queries, personalize only from own history. **A11y**: Accessible suggestions. **Perf**: Cache suggestions. **Analytics**: Suggestion CTR, zero-result reduction. **Acceptance**: Relevant suggestions; "did you mean"; privacy-safe.
- **Quick-win**: Recent searches + popular. **Enterprise**: Synonyms, spell-correct, personalized, NL query.

### 65. Contextual side panels & detail drawers
- **Problem**: Navigating away loses list context; full-page detail is heavy. **Value**: Efficiency, context retention, faster review. **UX**: Slide-in drawer showing record detail without leaving list; prev/next navigation. **Approach**: Turbo Frame drawer loading detail on demand.
- **Rails**: `turbo_frame_tag "detail_drawer"` loads record partial; Stimulus drawer controller; prev/next within current filtered set (IDs in frame). **Deps**: Turbo Frames. **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Drawer/list state sync, deep-linking. **Guardrails**: Authorize on load, URL reflects open record (deep-link), close restores list. **A11y**: Focus trap, ESC close, `aria-modal`. **Perf**: Lazy-load detail. **Analytics**: Drawer usage. **Acceptance**: Detail without leaving list; prev/next; deep-linkable; a11y.
- **Quick-win**: Basic detail drawer. **Enterprise**: Prev/next, inline-edit in drawer, multi-record compare.

### 66. Guided empty-to-value templates & starters
- **Problem**: Blank canvas paralysis for creation flows. **Value**: Faster time-to-value, adoption, best-practice defaults. **UX**: Template gallery, one-click start, customizable. **Approach**: Curated templates seeding real records.
- **Rails**: `templates` (config JSONB); "use template" clones into tenant via Sidekiq; category/preview UI. **Deps**: Tenancy (28). **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Stale templates, template sprawl. **Guardrails**: Curated/reviewed, versioned, tenant-scoped instantiation. **A11y**: Accessible gallery. **Perf**: Async instantiation. **Analytics**: Template usage. **Acceptance**: Gallery + one-click start; customizable; curated.
- **Quick-win**: 3–5 starter templates. **Enterprise**: Template marketplace, community templates, versioning.

### 67. Advanced filtering: saved segments & rules
- **Problem**: Complex recurring queries can't be saved as reusable audiences. **Value**: Marketing/ops power, automation triggers, consistency. **UX**: Rule builder (AND/OR groups), saved segments, live counts. **Approach**: Structured predicate builder → safe query.
- **Rails**: Segment rules as JSONB predicate tree → translated to a **safe, allowlisted** query builder (never raw SQL); live count via cached query; used by campaigns/automations. **Deps**: Query builder, item 4. **Effort**: L · **Impact**: Medium · **Priority**: P2.
- **Risks**: Arbitrary query injection, slow counts. **Guardrails**: Allowlist fields/operators, parameterized only, timeout, cache counts. **A11y**: Keyboard rule builder. **Perf**: Index predicates, cache counts, async large counts. **Analytics**: Segment usage. **Acceptance**: Rule builder; live counts; injection-safe; reusable.
- **Quick-win**: Saved multi-condition filters. **Enterprise**: Nested rule builder, dynamic segments, automation triggers.

### 68. Cross-entity linking & relationship graph
- **Problem**: Related records are siloed; users can't see connections. **Value**: Context, faster navigation, insight. **UX**: Related-records panels, relationship visualization, quick-jump. **Approach**: Explicit associations surfaced contextually.
- **Rails**: Eager-loaded associations in detail views; "related" ViewComponent; optional graph viz (Stimulus + vis lib) for complex relations. **Deps**: Well-modeled associations. **Effort**: M · **Impact**: Medium · **Priority**: P3.
- **Risks**: N+1, unauthorized related records, graph perf. **Guardrails**: `includes` eager load, authorize related, cap graph nodes. **A11y**: Accessible related lists (graph needs table alt). **Perf**: Eager load, paginate related. **Analytics**: Related-link CTR. **Acceptance**: Related panels; authorized; no N+1; quick-jump.
- **Quick-win**: Related-records panel. **Enterprise**: Interactive relationship graph, path finding.

### 69. Multi-format print & document generation
- **Problem**: Users need print-ready/branded documents (invoices, contracts). **Value**: Professional output, reduced manual doc creation, compliance. **UX**: Print-optimized views, branded PDF export, templates. **Approach**: Print CSS + server PDF generation.
- **Rails**: Print stylesheet (`media="print"`); branded PDFs via Prawn/WickedPDF/Grover(Puppeteer); template system with tenant branding; async for bulk. **Deps**: PDF engine, ActiveStorage. **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Rendering fidelity, large-doc memory, PII exposure. **Guardrails**: Async large docs, authorize, signed URLs, sanitize inputs. **A11y**: Tagged/accessible PDFs where required. **Perf**: Async, cache templates. **Analytics**: Doc generation volume. **Acceptance**: Print view + branded PDF; async bulk; authorized.
- **Quick-win**: Print CSS + single PDF export. **Enterprise**: Template engine, branded docs, batch, e-sign integration.

### 70. Smart notifications: batching, quiet hours, priority
- **Problem**: Notification overload drives opt-outs. **Value**: Retention of notification channel, respect, engagement. **UX**: Priority levels, batching, quiet hours, smart timing. **Approach**: Delivery engine with batching + scheduling rules.
- **Rails**: Extend Noticed with priority + batching (collect low-priority into digests); quiet-hours per user TZ; critical bypass. **Deps**: Notification center (9). **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Delaying critical alerts, TZ bugs. **Guardrails**: Critical always immediate, TZ-correct quiet hours, batching caps. **A11y**: Accessible controls. **Perf**: Batch delivery. **Analytics**: Opt-out reduction. **Acceptance**: Batching + quiet hours + priority; critical bypasses.
- **Quick-win**: Quiet hours + priority levels. **Enterprise**: ML send-time optimization, cross-channel orchestration.

### 71. Guided error recovery & self-healing UX
- **Problem**: Errors dead-end users. **Value**: Task completion, reduced support, resilience. **UX**: Actionable error messages, retry, alternative paths, auto-recovery. **Approach**: Contextual recovery actions + graceful degradation.
- **Rails**: Errors return recovery actions (retry Turbo Stream, contact support with prefilled context/correlation ID); circuit-breaker fallbacks for degraded dependencies. **Deps**: Error handling (36). **Effort**: M · **Impact**: Medium · **Priority**: P2.
- **Risks**: Retry storms, masking real failures. **Guardrails**: Backoff on retries, log all (don't mask), circuit breakers. **A11y**: Accessible recovery actions. **Perf**: Bounded retries. **Analytics**: Recovery success rate. **Acceptance**: Actionable errors; safe retry; graceful degradation.
- **Quick-win**: Retry button + support context. **Enterprise**: Circuit breakers, auto-recovery, alternative-path routing.

### 72. Personalized home/landing hub
- **Problem**: Generic landing wastes prime real estate. **Value**: Engagement, faster task resumption, relevance. **UX**: "Pick up where you left off", personalized shortcuts, relevant insights. **Approach**: Aggregate per-user context into a curated hub.
- **Rails**: Home controller composes lazy Turbo-Frame widgets (recent items, tasks, KPIs, recommendations) per user/role; each independently cached. **Deps**: Items 6, 40, 47. **Effort**: M · **Impact**: High · **Priority**: P1.
- **Risks**: Slow composite load, irrelevance. **Guardrails**: Lazy-load + isolate widgets, authorize each, per-user cache. **A11y**: Landmark structure, headings. **Perf**: Independent frame loads, cached. **Analytics**: Hub engagement. **Acceptance**: Personalized, role-aware, resilient, fast.
- **Quick-win**: Recent items + shortcuts. **Enterprise**: Fully personalized hub, ML recommendations, adaptive layout.

### 73. Guided workflows & task automation
- **Problem**: Multi-step processes are manual and error-prone. **Value**: Efficiency, consistency, error reduction. **UX**: Workflow templates, automated steps, approval chains, status tracking. **Approach**: State-machine workflows with triggers/actions.
- **Rails**: `AASM` state machines per workflow; steps trigger Sidekiq actions; approval chains; audit each transition. **Deps**: AASM, Sidekiq, audit (14). **Effort**: L · **Impact**: High · **Priority**: P2.
- **Risks**: Stuck workflows, unauthorized transitions, complexity. **Guardrails**: Authorize transitions, timeout/escalation, audit, idempotent actions. **A11y**: Accessible workflow UI. **Perf**: Async actions. **Analytics**: Workflow completion/cycle time. **Acceptance**: State-machine workflows; approvals; audited; recoverable.
- **Quick-win**: One linear workflow with statuses. **Enterprise**: Visual workflow builder, branching, SLA escalation, automation.

### 74. Guided data quality & validation dashboard
- **Problem**: Dirty data undermines trust in reports. **Value**: Data trust, better decisions, compliance. **UX**: Data-health dashboard, issue lists, one-click fixes, quality scores. **Approach**: Rules engine flags issues + guided remediation.
- **Rails**: Validation rules run async (Sidekiq) scoring records; `data_quality_issues` table; dashboard lists issues with fix actions (Turbo Stream). **Deps**: Sidekiq, rules definition. **Effort**: L · **Impact**: Medium · **Priority**: P3.
- **Risks**: False positives, fix-action side effects. **Guardrails**: Review before bulk-fix, audit fixes, tunable rules. **A11y**: Accessible dashboard. **Perf**: Async scoring, incremental. **Analytics**: Quality score trend. **Acceptance**: Issues surfaced + scored; guided fixes; audited.
- **Quick-win**: Flag missing-required-field records. **Enterprise**: Rules engine, quality scores, auto-remediation, trend tracking.

### 75. Voice, chat & AI assistant surface
- **Problem**: Users want conversational help/actions, not just navigation. **Value**: Differentiation, faster task completion, accessibility, deflection. **UX**: In-app assistant (ask questions, take actions, summarize) with guardrails. **Approach**: LLM assistant grounded in user's authorized data + tool-calling.
- **Rails**: Assistant endpoint calls LLM with RAG over authorized records; tool-calls mapped to policy-checked actions; stream response via Turbo/SSE; full audit of AI actions. **Deps**: LLM provider, vector store, RBAC. **Effort**: XL · **Impact**: High · **Priority**: P3.
- **Risks**: Hallucination, prompt injection, unauthorized actions, PII leakage. **Guardrails**: **Authorize every tool-call server-side**, sanitize/guard against prompt injection, ground responses (cite sources), human-confirm destructive actions, audit all AI actions, PII controls, rate-limit. **A11y**: Accessible chat, screen-reader streaming. **Perf**: Stream tokens, cache embeddings. **Analytics**: Assistant usage, deflection, satisfaction. **Acceptance**: Grounded answers; authorized actions only; injection-resistant; audited.
- **Quick-win**: Read-only Q&A over docs (RAG). **Enterprise**: Action-taking assistant with tool-calling, full guardrails, multi-turn, voice.

---

## 90-Day Roadmap

> Sequenced for compounding leverage: platform/safety primitives first (they de-risk everything after), then high-traffic UX wins, then depth. Assumes a squad of ~4–6 engineers + 1 designer + 1 PM. P0/P1 items front-loaded.

### Phase 1 — Foundations & Safety (Days 1–30)
**Theme: make it safe, fast, and observable before adding surface area.**
- **Item 33** Feature flags (Flipper) — *ships day 3, unblocks safe rollout of everything else.*
- **Item 43** Rate limiting (Rack::Attack) — abuse protection baseline.
- **Item 55** Observability (lograge + Sentry + request IDs) — see failures before users do.
- **Item 36** Global error handling + friendly pages.
- **Item 23** Design system kickoff (ViewComponent + Lookbook) — extract top 10 patterns.
- **Item 2** Skeleton loading + optimistic UI on 3 slowest pages.
- **Item 63** Toast/feedback system.
- **Item 54** Background job visibility (secured Sidekiq UI + DLQ alerts).
- **Milestone**: Safe-release infra live; error rate visible; design-system foundation; perceived-perf win on hot pages.

### Phase 2 — Core UX & Productivity (Days 31–60)
**Theme: the daily-driver experience for power users.**
- **Item 1** Command palette (⌘K).
- **Item 4** Advanced data table (sort/filter/pagination/saved views foundation).
- **Item 5** Universal search + typeahead.
- **Item 16** Saved views & shareable filters.
- **Item 10** Bulk actions & multi-select.
- **Item 3** Real-time updates (Turbo Streams on top tables).
- **Item 9** Notification center (in-app + prefs).
- **Item 37** Undo & soft-delete on critical entities.
- **Item 49** Product analytics instrumentation on core funnels.
- **Milestone**: Power-user throughput materially up; live data; measurable funnels; reversible destructive actions.

### Phase 3 — Trust, Growth & Enterprise (Days 61–90)
**Theme: enterprise-readiness and engagement loops.**
- **Item 26** SSO (OIDC first tenant) — enterprise unlock.
- **Item 27** RBAC + permission management.
- **Item 14** Audit trail (PaperTrail on critical models).
- **Item 41** 2FA (TOTP + backup codes).
- **Item 50** Cookie consent + privacy/DSAR.
- **Item 51** Accessibility program (fix top violations + CI axe gate).
- **Item 52/53** Performance + caching program (fragment caching, CDN, CWV RUM).
- **Item 6** Role-based dashboards (defaults first).
- **Item 72** Personalized home hub (recent + shortcuts).
- **Item 17** Export/report generation (async).
- **Milestone**: Enterprise checklist (SSO, RBAC, audit, 2FA, consent, a11y) satisfied; CWV in target; personalized landing.

### Beyond 90 days (backlog priority order)
Items 7, 8, 24, 25, 12, 20, 19, 44, 58, 62, 73, then the remainder by the ranked score. Re-rank quarterly against analytics from Item 49.

---

## Guardrails (Cross-Cutting, Non-Negotiable)

These apply to **every** item above. Treat as the definition-of-done gate.

### Security
- **Authorize server-side, always.** Every record, column, widget, tool-call, and bulk operation passes a Pundit policy — never trust client-supplied scope. Deny-by-default.
- **No arbitrary query surface.** Ransack/segment/filter inputs are allowlisted (`ransackable_attributes`/`ransackable_associations`); predicates are parameterized; raw SQL from user input is forbidden.
- **Secrets** in a vault/encrypted store (Active Record Encryption / Rails credentials) — never in code, params, logs, or client.
- **CSRF** on all mutations; **strong parameters** everywhere; **CSP** headers; **HTTPS-only** cookies (`secure`, `httponly`, `samesite`).
- **Rate-limit** auth, search, export, API, and AI surfaces.
- **Upload safety**: content-type + magic-byte validation, size caps, malware scan, CSV formula-injection stripping.

### Multi-tenancy & Data Isolation
- Tenant scope enforced at the **query layer** (default scope / `acts_as_tenant`), not just controllers. CI test asserts cross-tenant isolation. Caches namespaced by tenant.

### Privacy & Compliance
- PII scrubbed from logs/analytics/errors. Consent-gated tracking (default-deny non-essential). DSAR export/delete cascades completely. Retention policies enforced; soft-deleted data hard-purged on schedule.

### Reliability
- Async jobs are **idempotent**, retry with backoff, dead-letter + alert on exhaustion. **Never swallow errors** — log with correlation ID and surface/report. Circuit breakers on external dependencies.

### Accessibility (WCAG 2.2 AA)
- Keyboard-operable, screen-reader-announced (`aria-live` for dynamic content), AA contrast in all themes, focus management on modals/drawers/wizards, no color-only signaling, `prefers-reduced-motion` respected. CI axe gate on key flows.

### Performance
- Index every sort/filter/lookup column; kill N+1 with `includes`; fragment-cache hot templates (tenant-namespaced keys); statement timeouts; async for anything >200ms or unbounded. CWV budgets (LCP <2.5s, INP <200ms, CLS <0.1) enforced in CI.

### Observability & Auditability
- Correlation/request ID flows through web → jobs → external calls. Structured JSON logs. Sensitive mutations audited (immutable, actor + before/after). Feature exposure and key events instrumented.

### Change Safety
- Every risky feature behind a flag (Item 33) with a kill-switch. Progressive rollout by %/segment/tenant. Reversible (soft-delete/undo) where destructive.

### AI-Specific (Item 75 and any ML surface)
- Every AI tool-call authorized server-side; destructive actions require human confirmation; responses grounded + cited; prompt-injection defenses; all AI actions audited; PII controls; output rate-limited.

---

## Rails Implementation Blueprint — Top 25 Items

> Reference architecture: **Rails 7.1+, Hotwire (Turbo + Stimulus), ViewComponent, PostgreSQL, Redis, Sidekiq, Pundit**. Hotwire-first (minimal custom JS). This blueprint is opinionated and production-shaped.

### Shared architectural spine (build once, reused by all 25)

```
app/
  components/            # ViewComponent — all UI primitives (SkeletonComponent, ToastComponent, EmptyStateComponent, DataTableComponent, ...)
  controllers/
    concerns/
      tenant_scoped.rb   # sets Current.tenant; enforces isolation
      correlatable.rb    # sets Current.request_id, threads to jobs/logs
  policies/              # Pundit — one per resource; deny-by-default ApplicationPolicy
  queries/               # Query objects (RecordsFilterQuery, SegmentQuery) — allowlisted, parameterized
  models/concerns/
    broadcastable.rb     # Turbo Stream broadcasts, tenant-signed streams
    auditable.rb         # PaperTrail + audit_events
    discardable.rb       # soft-delete default scope
  jobs/                  # Sidekiq — idempotent, retry+DLQ, correlation-aware
config/initializers/
  flipper.rb  rack_attack.rb  lograge.rb  content_security_policy.rb  sentry.rb
```

- **`Current` attributes** (`ActiveSupport::CurrentAttributes`): `tenant`, `user`, `request_id`. Set in `ApplicationController#set_current`; propagated into Sidekiq via a middleware so jobs inherit tenant + correlation ID.
- **`ApplicationPolicy`**: `def initialize; raise Pundit::NotAuthorizedError unless user; end` — deny-by-default; every action policy explicit.
- **`ApplicationController`**: `after_action :verify_authorized` (Pundit) + `verify_policy_scoped` on index actions — fails the build if a controller forgets authorization.

### Item-by-item blueprint

**1. Command palette** — `SearchController#index` (Turbo Frame, debounced Stimulus `command_palette_controller`). `CommandRegistry` initializer registers static commands; record results via `PolicyScopedSearch`. Cache route list in `Rails.cache`. Focus-trap + `aria-activedescendant`.

**2. Skeleton/optimistic** — `SkeletonComponent` variants; `turbo_frame_tag loading: :lazy` renders skeleton partial. Stimulus `optimistic_controller` adds `data-pending` class, reconciles on Turbo Stream response; timeout fallback reverts.

**3. Real-time updates** — `Broadcastable` concern: `after_commit { broadcast_replace_to [Current.tenant, :records], target: dom_id(self) }`. Signed stream names via `Turbo::StreamsChannel` verified token. Redis Action Cable adapter; AnyCable when connections >10k. Coalesce rapid broadcasts in a debounced job.

**4. Advanced data table** — `RecordsFilterQuery.new(scope, params)` parses sort/filter/page; Ransack with `ransackable_attributes` allowlist; Pagy for pagination. `DataTableComponent` + Turbo Frame `#records_table` swaps body. State in query string. Indexes on all sortable/filterable columns; `includes` for associations.

**5. Universal search** — `pg_search_scope :search, using: { tsearch: { prefix: true }, trigram: {} }` + GIN indexes. `SearchController#suggest` returns grouped Turbo Frame; `PolicyScopedSearch` filters per user. `role="combobox"` typeahead.

**6. Role-based dashboards** — `dashboard_layouts(user_id, layout jsonb)`. `WidgetComponent` subclasses; each rendered in an isolated lazy `turbo_frame_tag` (independent failure). Stimulus `grid_controller` (Sortable) PATCHes layout. Pundit per widget. Per-user short-TTL cache.

**9. Notification center** — **Noticed** notifiers; `deliver` methods per channel (`DatabaseDeliveryMethod`, `ActionCableDeliveryMethod`, email, SMS). `notification_preferences(user_id, prefs jsonb)` gate delivery. Turbo Stream pushes bell badge. Digest via `sidekiq-cron`.

**10. Bulk actions** — `BulkActionsController#create` receives IDs or filter criteria (for "all matching"); `BulkActionJob` chunks via `find_in_batches`, authorizes each record, wraps per-record in transaction, collects failures, reports progress via Turbo Stream. Confirmation modal with count.

**14. Audit trail** — **PaperTrail** (`has_paper_trail`) on critical models + `audit_events(actor, action, subject, metadata jsonb, created_at)` for system events, written `after_commit` (async). `Auditable` concern. Immutable table (revoke UPDATE/DELETE grants). `TimelineComponent` + `Diffy` for diffs. PII masked before write.

**16. Saved views** — `saved_views(user_id, name, scope jsonb, visibility)`. Serialize `RecordsFilterQuery` state to JSONB; restore on load; re-run authz. Team visibility gated by policy.

**17. Export** — `ExportJob` streams via `find_each` to a `caxlsx`/CSV/Prawn builder → ActiveStorage/S3; signed expiring URL; Turbo Stream + email on completion. Column authz via policy. Size cap + audit.

**23. Design system** — ViewComponent + **Lookbook** previews; tokens as CSS custom properties; RuboCop cop bans raw hex outside tokens; a11y baseline per component; Lookbook rendered in CI.

**26. SSO** — `omniauth-saml` + `openid_connect`; `identity_providers(tenant_id, protocol, config jsonb, enforce bool)`. JIT provisioning maps IdP groups → roles. `SessionsController` validates signature/audience/timestamp. Block password login when `enforce`. Cache IdP metadata.

**27. RBAC** — `roles`, `permissions`, `role_permissions`, `user_roles`. `PermissionResolver.new(user).can?(:action, resource)` cached per request; invalidated on grant change. Pundit policies delegate to resolver. Admin matrix UI (Turbo). All changes audited; self-escalation blocked.

**33. Feature flags** — **Flipper** (`flipper-active_record` + `flipper-ui` mounted, staff-gated). `Flipper.enabled?(:feature, current_user)` in views/controllers. Naming convention + ownership registry; cleanup policy. Toggle audited.

**36. Error handling** — `rescue_from` in `ApplicationController`; dynamic `ErrorsController` (404/403/422/500) rendering branded pages with `Current.request_id` shown to user + logged; Sentry report; Turbo-aware error frames. No internal detail leaked.

**37. Undo/soft-delete** — **discard** gem (`discarded_at`), `default_scope { kept }` via `Discardable` concern (documented, with `.with_discarded` escape hatch for admin). Undo toast → restore endpoint (Turbo Stream). `PurgeDiscardedJob` hard-deletes post-retention (GDPR). Index `discarded_at`.

**41. 2FA** — `rotp` (TOTP) + `webauthn-ruby` (passkeys); `mfa_credentials(user_id, type, secret_encrypted, ...)` with Active Record Encryption; `backup_codes` hashed. `before_action :require_mfa` when enforced. Rate-limit + audit attempts.

**43. Rate limiting** — **Rack::Attack** initializer: `throttle("logins/ip")`, `throttle("search/user")`, `throttle("api/key")`, exponential backoff, allowlists, 429 with `Retry-After`. Redis store. Monitored.

**49. Product analytics** — `Analytics.track(event, actor:, props:)` wrapper (Ahoy or Segment); `TrackEventJob` async to warehouse; event taxonomy in a registry; PII scrubbed; consent-gated (Item 50).

**50. Privacy/consent** — `consents(subject, category, granted_at)`; scripts gated on consent; honor GPC/DNT. `DsarExportJob` / `DsarDeleteJob` cascade. Preference center. DSARs audited.

**51. Accessibility** — `axe-core-capybara` in system specs on key flows (CI gate); skip-links + landmarks in layout; ViewComponent a11y baseline; focus management helpers (Stimulus `focus_trap_controller`). VPAT maintained.

**52. Performance/CWV** — Turbo Drive; Russian-doll fragment caching (`cache [Current.tenant, record]`); `bootsnap`; CDN + fingerprinted assets; `web-vitals` JS → `Analytics.track`; Lighthouse CI budgets fail the build on regression.

**53. Caching** — Fragment caching keyed on `[tenant, record, view_version]`; `fresh_when`/`stale?` for conditional GET; `Cache-Control` for public assets via CDN; Redis/Memcached store; auto-expire on `touch`. No PII in shared caches.

**54. Job visibility** — Sidekiq + secured Web UI (Pundit-gated route); `sidekiq_options retry: 5`; dead set monitor + alert job; `Idempotent` concern (job-key dedup in Redis); queue-latency SLO alerts.

**63. Toast/feedback** — `ToastComponent` (variants); flash bridged to Turbo Stream toast partials; Stimulus `toast_controller` stacks/dismisses/hosts undo actions; `role="alert"`/`role="status"` + `aria-live`.

**72. Personalized hub** — `HomeController#show` composes lazy `turbo_frame_tag`s: recent items, tasks, KPIs (Item 19 cached aggregates), recommendations (Item 40). Each frame authorized + per-user cached + isolated. Landmark/heading structure for a11y.

### Cross-cutting test strategy
- **Request specs** assert Pundit authorization on every action (including negative cross-tenant/cross-role cases).
- **System specs** (Capybara + `axe-core`) cover keyboard flows and a11y on the top 10 journeys.
- **Isolation spec**: seeded two-tenant fixture; assert no query returns another tenant's rows.
- **Job specs** assert idempotency (run twice → one effect) and DLQ on repeated failure.
- **Performance specs**: `bullet` gem in test to fail on N+1; assert key indexes exist.

### Rollout discipline
Ship each item behind a Flipper flag → enable for internal users → 5% → 25% → 100%, watching Sentry error rate + CWV RUM + the item's success metric at each step. Keep the kill-switch until the metric is stable for 7 days.

