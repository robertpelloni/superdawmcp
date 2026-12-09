package dashboard

import "strings"

// themeCSS is the single source of truth for SuperDAW's design-token + theme/skin/
// white-label + parity-visibility appearance system. It is injected into EVERY surface
// (Master Console ui.go, mobile remote remote.go, future native/WebView clients) via the
// `/*__THEME__*/` marker + themeInject, so a token/theme change re-skins all surfaces
// identically (cross-surface & white-label integrity). Layout-specific CSS stays per-page.
//
// WHY one const (not per-page copies): duplicated theme CSS silently DRIFTS when one surface
// is edited and another isn't — the exact 'NOT visually identical across surfaces' defect the
// parity-first vision forbids. Keep this block layout-agnostic (no page-specific selectors).
const themeCSS = `		:root {
			--bg-main: #0c0d0f;
			--bg-card: #15181c;
			--bg-card-sub: #1e2228;
			--border: #2a303c;
			--primary: #00ff88;
			--secondary: #00bcd4;
			--accent: #ff4772;
			--text-main: #f0f4f8;
			--text-muted: #8b9bb4;
			--font-mono: 'JetBrains Mono', 'Fira Code', Menlo, Consolas, monospace;

			/* ===== Whitelabel / Brand design tokens =====
			   Swap these (or override via [data-brand="..."] selectors) to re-skin the
			   console for a white-labeled or co-branded deployment without touching
			   layout. --brand-accent drives the highlight color; --brand-name / 
			   --brand-logo feed the header. This is the theming seam that lets us
			   match any competitor's palette or ship a branded console. */
			--brand-name: 'SuperDAW';
			--brand-accent: var(--primary);
			--brand-logo: '⚡';
			--brand-radius: 12px;
		}

		/* ===== Theme / skin profiles =====
		   Each profile overrides the design tokens above so the whole console
		   re-skins without touching layout. This is how we (a) match any competitor's
		   palette/look and (b) ship co-branded white-label consoles. Default
		   (no data-theme, or data-theme="superdaw") = the neon studio look. Swap
		   tokens freely to mirror a competitor or a tenant's brand. */
		body[data-theme="studio-light"] {
			--bg-main: #e7e4dd; --bg-card: #f6f4f0; --bg-card-sub: #edeae3;
			--border: #cbc6bb; --primary: #0b5fff; --secondary: #59616c;
			--accent: #d2453a; --text-main: #20211f; --text-muted: #59616c;
			--brand-accent: var(--primary); --brand-radius: 8px;
		}
		body[data-theme="flat-modern"] {
			--bg-main: #0d0e11; --bg-card: #191b21; --bg-card-sub: #22242c;
			--border: #2c2f39; --primary: #6366f1; --secondary: #8b90a3;
			--accent: #22d3ee; --text-main: #eef0f5; --text-muted: #9a9fb0;
			--brand-accent: var(--primary); --brand-radius: 16px;
		}
		body[data-theme="whitelabel-demo"] {
			--bg-main: #0f1317; --bg-card: #192026; --bg-card-sub: #212a31;
			--border: #2d3841; --primary: #f5a623; --secondary: #7b8895;
			--accent: #ff6b6b; --text-main: #eef2f6; --text-muted: #8a97a3;
			--brand-accent: var(--primary); --brand-radius: 20px;
			--font-mono: 'SF Mono', 'Roboto Mono', Menlo, monospace;
		}

		* { box-sizing: border-box; margin: 0; padding: 0; }
		body {
			font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
			background: var(--bg-main);
			color: var(--text-main);
			padding: 20px;
			min-height: 100vh;
			line-height: 1.5;
		}

		/* ===== Parity / Super view-mode system =====
		   Default view = "parity": show only feature parity with competitor DAW
		   remotes. Our superior + unique features are tagged data-tier="super" and
		   HIDDEN until the operator flips the Super switch. This keeps the default
		   UI honest ("we do everything they do") while one toggle reveals "...and
		   much more". See the header toggle + setViewMode(). */
		body[data-view="parity"] [data-tier="super"] {
			display: none !important;
		}
		/* Subtle affordance so parity mode doesn't look broken when advanced
		   features are hidden — one badge announces the hidden depth. */
		.super-hint {
			display: none;
			align-items: center;
			gap: 6px;
			padding: 4px 10px;
			border: 1px dashed var(--border);
			border-radius: var(--brand-radius);
			color: var(--text-muted);
			font-size: 11px;
		}
		body[data-view="parity"] .super-hint {
			display: inline-flex;
		}
		.viewmode-toggle {
			display: inline-flex;
			align-items: center;
			gap: 6px;
			cursor: pointer;
			user-select: none;
		}`

// themeInject swaps the page's /*__THEME__*/ marker for the shared themeCSS. Pages are raw-string
// literals (can't concat a const mid-literal), so this is the minimal, safe injection point.
func themeInject(html string) string {
	return strings.Replace(html, "/*__THEME__*/", themeCSS, 1)
}
