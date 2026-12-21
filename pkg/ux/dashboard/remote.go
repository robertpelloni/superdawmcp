package dashboard

import (
	"fmt"
	"net/http"
)

// RegisterMobileRemote sets up a touch-friendly remote control interface on /remote
func RegisterMobileRemote(mux *http.ServeMux) {
	mux.HandleFunc("/remote", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, themeInject(`
			<!DOCTYPE html>
			<html lang="en">
				<head>
					<meta charset="utf-8">
					<title>SuperDAW Mobile Remote</title>
					<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
					<style>
						/*__THEME__*/
						* { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
						body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg-main); color: var(--text-main); margin: 0; padding: 16px; }
						.header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; gap: 8px; flex-wrap: wrap; }
						.title { font-size: 20px; font-weight: 800; color: var(--primary); letter-spacing: -0.5px; }
						.status-badge { font-size: 11px; background: var(--bg-card-sub); color: var(--primary); border: 1px solid var(--primary); padding: 3px 8px; border-radius: 999px; }
						.card { background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--brand-radius); padding: 16px; margin-bottom: 16px; }
						.card-title { font-size: 13px; font-weight: 700; text-transform: uppercase; color: var(--text-muted); letter-spacing: 1px; margin-bottom: 12px; }
						.transport-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
						.btn { width: 100%; padding: 16px; border: none; border-radius: 8px; font-size: 16px; font-weight: 700; cursor: pointer; text-align: center; }
						.play { background: #10b981; color: #000; }
						.stop { background: #ef4444; color: #fff; }
						.macro-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; }
						.btn-macro { background: var(--bg-card-sub); color: var(--text-main); border: 1px solid var(--border); padding: 12px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; }
						.select-box { width: 100%; padding: 12px; background: var(--bg-main); border: 1px solid var(--border); color: var(--text-main); border-radius: 6px; font-size: 14px; margin-bottom: 12px; outline: none; }
						.param-row { background: var(--bg-card-sub); border: 1px solid var(--border); border-radius: 8px; padding: 12px; margin-bottom: 10px; }
						.param-header { display: flex; justify-content: space-between; font-size: 13px; font-weight: 600; margin-bottom: 8px; }
						.fader { width: 100%; height: 36px; -webkit-appearance: none; background: var(--bg-main); border-radius: 18px; outline: none; }
						.fader::-webkit-slider-thumb { -webkit-appearance: none; width: 36px; height: 36px; background: var(--primary); border-radius: 50%; cursor: pointer; }
						.badge { font-size: 10px; padding: 2px 6px; border-radius: 4px; background: var(--bg-card-sub); color: var(--text-muted); }
					</style>
				</head>
				<body data-view="one-ui" data-theme="superdaw">
					<div class="header">
						<div class="title">⚡ SuperDAW Remote</div>
						<div class="status-badge" id="conn-status">Online</div>
						<select id="theme-select" class="select-box" style="width: auto; padding: 6px 8px; font-size: 11px; margin: 0;" onchange="setTheme(this.value)" data-tooltip="Switch theme / competitor skin / white-label brand">
							<option value="superdaw">⚡ SuperDAW</option>
							<option value="studio-light">🎹 Studio Light</option>
							<option value="flat-modern">⬡ Flat Modern</option>
							<option value="whitelabel-demo">🏷️ White-Label</option>
						</select>
					</div>

					<!-- Transport Section -->
					<div class="card">
						<div class="card-title">Transport Control</div>
						<div class="transport-grid">
							<button class="btn play" onclick="callTool('superdaw_transport_control', {playing: true})">▶ PLAY</button>
							<button class="btn stop" onclick="callTool('superdaw_transport_control', {playing: false})">■ STOP</button>
						</div>
					</div>

					<!-- Mobile Plugin Inspector Section -->
					<div class="card">
						<div class="card-title">VST3 Touch Inspector</div>
						<select id="mobile-plugin-list" class="select-box" onchange="loadMobilePlugin(this.value)">
							<option value="">Select plugin...</option>
						</select>

						<div class="card-title" style="margin-top: 8px;" id="section-macros" data-section="macros">Sound Design Macros</div>
						<div class="macro-grid">
							<button class="btn-macro" onclick="triggerMobileMacro('brighten')">✨ Brighten</button>
							<button class="btn-macro" onclick="triggerMobileMacro('warmth')">🔥 Warmth</button>
							<button class="btn-macro" onclick="triggerMobileMacro('space')">🌌 Space Out</button>
							<button class="btn-macro" onclick="triggerMobileMacro('punch')">🥊 Punch</button>
						</div>

						<div id="mobile-param-list">
							<p style="color: #64748b; font-size: 13px; text-align: center;">Select a plugin to control parameters.</p>
						</div>
					</div>

					<script>
						let cachedPlugins = {};
						let activePluginName = "";

						async function callTool(name, args) {
							try {
								await fetch('/api/call', {
									method: 'POST',
									headers: {'Content-Type': 'application/json'},
									body: JSON.stringify({name, arguments: args})
								});
							} catch(e) {
								console.error("Tool dispatch failed:", e);
							}
						}

						async function initPlugins() {
							try {
								const res = await fetch('/api/plugins');
								cachedPlugins = await res.json();
								const sel = document.getElementById('mobile-plugin-list');
								sel.innerHTML = '<option value="">Select plugin...</option>';
								for (const name in cachedPlugins) {
									sel.innerHTML += '<option value="' + name + '">' + name + '</option>';
								}
								// Auto-select first plugin if available
								const keys = Object.keys(cachedPlugins);
								if (keys.length > 0) {
									sel.value = keys[0];
									loadMobilePlugin(keys[0]);
								}
							} catch(e) {
								console.error("Plugin fetch failed:", e);
							}
						}

						function loadMobilePlugin(name) {
							activePluginName = name;
							if (!name || !cachedPlugins[name]) {
								document.getElementById('mobile-param-list').innerHTML = '<p style="color: #64748b; font-size: 13px; text-align: center;">Select a plugin to control parameters.</p>';
								return;
							}
							const p = cachedPlugins[name];
							let html = '';
							(p.parameters || []).forEach(param => {
								const val = param.default_value !== undefined ? param.default_value : 0.5;
								const unit = param.unit ? ' ' + param.unit : '';
								const modSrc = param.modulation ? param.modulation.source || "None" : "None";
								html += ' \
									<div class="param-row" style="' + (param.is_locked ? 'opacity: 0.65;' : '') + '"> \
										<div class="param-header"> \
											<span>' + param.name + (param.is_locked ? ' 🔒' : '') + '</span> \
											<span class="badge" id="val-' + param.index + '">' + val.toFixed(2) + unit + '</span> \
										</div> \
										<input type="range" class="fader" ' + (param.is_locked ? 'disabled title="Locked: unlock to modify" ' : '') + 'min="' + (param.min_value !== undefined ? param.min_value : 0) + '" max="' + (param.max_value !== undefined ? param.max_value : 1) + '" step="' + (param.step || 0.01) + '" value="' + val + '" oninput="syncMobileParam(\'' + name + '\', \'' + param.name + '\', this.value, ' + param.index + ', \'' + (param.unit || '') + '\')"> \
										<div style="display: flex; justify-content: space-between; align-items: center; margin-top: 6px; font-size: 11px;"> \
											<span style="color: #94a3b8;">Mod: ' + modSrc + '</span> \
											<div style="display: flex; gap: 4px;"> \
												<button class="macro-btn" style="padding: 2px 6px; font-size: 10px;" onclick="stepMobileParam(\'' + name + '\', \'' + param.name + '\', ' + param.index + ', -0.05, \'' + (param.unit || '') + '\')">-0.05</button> \
												<button class="macro-btn" style="padding: 2px 6px; font-size: 10px;" onclick="stepMobileParam(\'' + name + '\', \'' + param.name + '\', ' + param.index + ', 0.05, \'' + (param.unit || '') + '\')">+0.05</button> \
												<button class="macro-btn" style="padding: 2px 6px; font-size: 10px;" onclick="resetMobileParam(\'' + name + '\', \'' + param.name + '\', ' + param.index + ', ' + val + ', \'' + (param.unit || '') + '\')">↺ Reset</button> \
											</div> \
										</div> \
									</div> \
								';
							});
							document.getElementById('mobile-param-list').innerHTML = html;
						}

						function resetMobileParam(pluginName, paramName, index, defVal, unit) {
							const lockPlugin = cachedPlugins[pluginName];
							const lockParam = lockPlugin && (lockPlugin.parameters || []).find(x => x.index === index);
							if (lockParam && lockParam.is_locked) return;
							const slider = document.querySelector('input.fader[oninput*="\'' + paramName + '\'"]');
							if (slider) slider.value = defVal;
							syncMobileParam(pluginName, paramName, defVal, index, unit);
						}

						function stepMobileParam(pluginName, paramName, index, delta, unit) {
							const lockPlugin = cachedPlugins[pluginName];
							const lockParam = lockPlugin && (lockPlugin.parameters || []).find(x => x.index === index);
							if (lockParam && lockParam.is_locked) return;
							const slider = document.querySelector('input.fader[oninput*="\'' + paramName + '\'"]');
							if (!slider) return;
							let newVal = parseFloat(slider.value) + delta;
							const min = parseFloat(slider.min || 0);
							const max = parseFloat(slider.max || 1);
							if (newVal < min) newVal = min;
							if (newVal > max) newVal = max;
							slider.value = newVal;
							syncMobileParam(pluginName, paramName, newVal, index, unit);
						}

						function syncMobileParam(pluginName, paramName, value, index, unit) {
							const lockPlugin = cachedPlugins[pluginName];
							const lockParam = lockPlugin && (lockPlugin.parameters || []).find(x => x.index === index);
							if (lockParam && lockParam.is_locked) return;
							const num = parseFloat(value);
							const badge = document.getElementById('val-' + index);
							if (badge) badge.innerText = num.toFixed(2) + (unit ? ' ' + unit : '');
							callTool('superdaw_set_plugin_parameter', {
								daw: 'ableton',
								track_id: '0',
								plugin_name: pluginName,
								parameter_name: paramName,
								value: num
							});
						}

						function triggerMobileMacro(macroType) {
							if (!activePluginName || !cachedPlugins[activePluginName]) return;
							const p = cachedPlugins[activePluginName];
							(p.parameters || []).forEach(param => {
								if (param.is_locked) return;
							let newVal = null;
								const pName = param.name.toLowerCase();
								if (macroType === 'brighten' && (pName.includes('cutoff') || pName.includes('high cut'))) {
									newVal = Math.min((param.max_value || 1.0), 0.85);
								} else if (macroType === 'warmth' && (pName.includes('drive') || pName.includes('damping'))) {
									newVal = 0.65;
								} else if (macroType === 'space' && (pName.includes('reverb') || pName.includes('wet') || pName.includes('delay'))) {
									newVal = 0.70;
								} else if (macroType === 'punch' && (pName.includes('attack'))) {
									newVal = 0.01;
								}
								if (newVal !== null) {
									syncMobileParam(activePluginName, param.name, newVal, param.index, param.unit || '');
								}
							});
							loadMobilePlugin(activePluginName);
						}

						function setViewMode(mode) {
							document.body.setAttribute('data-view', 'one-ui');
							try { localStorage.setItem('superdaw-view-mode', 'one-ui'); } catch (e) {}
						}
						function setTheme(theme) {
							document.body.setAttribute('data-theme', theme);
							try { localStorage.setItem('superdaw-theme', theme); } catch (e) {}
							var sel = document.getElementById('theme-select'); if (sel) sel.value = theme;
						}
						// One-UI: single always-visible surface; restore theme only.
						(function(){ try { setViewMode('one-ui'); setTheme(localStorage.getItem('superdaw-theme') || 'superdaw'); } catch (e) {} })();
						window.onload = initPlugins;
					</script>
				</body>
			</html>
		`))
	})
}
