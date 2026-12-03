/* GatorWeed picture icons and illustrations (M2 section 2.3: "each trait icon maps to one fact value").
 *
 * Every icon is a hand-drawn inline SVG (no external files, no licensing questions).
 * ICONS[traitId][value] -> SVG string. "unknown" uses the shared UNKNOWN icon.
 * TIPS[ruleId] -> larger illustration shown when a photo rule (R1-R3) asks for a retake.
 */
(function () {
  "use strict";

  const G = "#2f7d32";     // leaf green
  const D = "#1b4d1e";     // dark green (outlines)
  const S = "#8d6e63";     // soil
  const W = "#4a90d9";     // water

  // 64x64 icon wrapper. Stroke styling is shared so every icon looks like part of one set.
  const svg = (body, label) =>
    `<svg viewBox="0 0 64 64" role="img" aria-label="${label || ""}" class="icon-svg" ` +
    `fill="none" stroke="${D}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;

  const ground = `<path d="M4 50 H60" stroke="${S}" stroke-width="3"/>`;

  const UNKNOWN = svg(
    `<circle cx="32" cy="32" r="24" stroke="#90a4ae" stroke-dasharray="4 4"/>` +
    `<path d="M25 25a7 7 0 1 1 10 6c-2 1-3 2-3 5" stroke="#607d8b" stroke-width="3"/>` +
    `<circle cx="32" cy="44" r="1.8" fill="#607d8b" stroke="none"/>`, "Unknown");

  const ICONS = {
    leaf_type: {
      narrow_grass_blade: svg(
        `<path d="M32 58 C31 40 28 22 22 6" stroke="${G}" stroke-width="4"/>` +
        `<path d="M32 58 C33 42 37 26 44 10" stroke="${G}" stroke-width="4"/>` +
        `<path d="M32 58 C30 46 22 34 12 26" stroke="${G}" stroke-width="4"/>` +
        `<path d="M32 58 C35 48 44 40 54 36" stroke="${G}" stroke-width="4"/>`, "Narrow grass blade"),
      round: svg(
        `<circle cx="32" cy="30" r="20" fill="#a5d6a7"/>` +
        `<path d="M32 30 L32 12 M32 30 L49 22 M32 30 L47 42 M32 30 L18 44 M32 30 L14 24" stroke="${G}" stroke-width="1.5"/>` +
        `<path d="M32 50 V60" stroke="${G}" stroke-width="3"/>`, "Round, coin-like leaf"),
      small_leaflets_two_rows: svg(
        `<path d="M8 32 H58" stroke="${G}" stroke-width="2.5"/>` +
        [14, 24, 34, 44].map(x =>
          `<ellipse cx="${x + 3}" cy="23" rx="4" ry="7" fill="#a5d6a7" transform="rotate(-20 ${x + 3} 23)"/>` +
          `<ellipse cx="${x + 3}" cy="41" rx="4" ry="7" fill="#a5d6a7" transform="rotate(20 ${x + 3} 41)"/>`).join(""),
        "Small leaflets in two rows"),
      other: svg(
        `<path d="M32 6 C50 16 54 36 32 58 C10 36 14 16 32 6Z" fill="#e8f5e9" stroke-dasharray="5 4"/>` +
        `<path d="M32 14 V54" stroke="${G}" stroke-width="1.5"/>`, "Other leaf type"),
    },

    seedhead: {
      finger_like_spikes: svg(
        `<path d="M32 60 V30" stroke="${G}" stroke-width="3"/>` +
        `<path d="M32 30 L14 8 M32 30 L24 4 M32 30 L36 4 M32 30 L48 8 M32 30 L54 20" stroke="#795548" stroke-width="3"/>` +
        `<g fill="#795548" stroke="none">${[[19, 15], [27, 11], [35, 11], [43, 15], [47, 23]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="1.4"/>`).join("")}</g>`,
        "Finger-like spikes"),
      other: svg(
        `<path d="M32 60 V28" stroke="${G}" stroke-width="3"/>` +
        `<ellipse cx="32" cy="18" rx="9" ry="13" fill="#d7ccc8"/>` +
        `<path d="M26 12 L38 12 M25 18 H39 M26 24 H38" stroke="#795548" stroke-width="1.5"/>`, "Other seedhead"),
      none_visible: svg(
        `<path d="M24 60 C24 44 22 30 18 18 M32 60 V16 M40 60 C40 44 42 30 46 18" stroke="${G}" stroke-width="3"/>` +
        `<circle cx="32" cy="10" r="7" stroke="#b0bec5" stroke-dasharray="3 3"/>` +
        `<path d="M27 5 L37 15" stroke="#b0bec5"/>`, "No seedhead visible"),
    },

    growth_habit: {
      low_spreading_clump: svg(
        ground +
        `<path d="M32 50 C24 44 14 42 6 44 M32 50 C26 40 20 34 12 32 M32 50 C32 40 32 34 32 30 M32 50 C38 40 44 34 52 32 M32 50 C40 44 50 42 58 44" stroke="${G}" stroke-width="3"/>`,
        "Low spreading clump"),
      creeping: svg(
        ground +
        `<path d="M6 46 C20 44 44 44 58 46" stroke="${G}" stroke-width="3"/>` +
        [14, 32, 50].map(x =>
          `<circle cx="${x}" cy="36" r="5" fill="#a5d6a7"/><path d="M${x} 41 V45" stroke="${G}"/>` +
          `<path d="M${x} 47 l-3 7 M${x} 47 l0 8 M${x} 47 l3 7" stroke="${S}" stroke-width="1.5"/>`).join(""),
        "Creeping, rooting at nodes"),
      upright: svg(
        ground +
        `<path d="M32 50 V8 M32 34 L20 22 M32 26 L44 14 M32 40 L44 30" stroke="${G}" stroke-width="3"/>` +
        `<g fill="#a5d6a7"><ellipse cx="18" cy="20" rx="4" ry="2.5"/><ellipse cx="46" cy="12" rx="4" ry="2.5"/><ellipse cx="46" cy="28" rx="4" ry="2.5"/><ellipse cx="32" cy="7" rx="2.5" ry="4"/></g>`,
        "Upright, branching"),
    },

    leaf_edge: {
      scalloped: svg(
        `<path d="M32 8 ${Array.from({ length: 10 }, (_, i) => {
          const a = ((i + 1) / 10) * 2 * Math.PI - Math.PI / 2;
          return `A6 6 0 0 1 ${(32 + 22 * Math.cos(a)).toFixed(1)} ${(30 + 22 * Math.sin(a)).toFixed(1)}`;
        }).join(" ")}" fill="#a5d6a7"/>`, "Scalloped edge"),
      toothed: svg(
        `<path d="M32 6 L37 12 L41 10 L44 17 L49 17 L50 25 L55 28 L52 35 L54 42 L46 45 L42 52 L36 50 L32 58 L28 50 L22 52 L18 45 L10 42 L12 35 L9 28 L14 25 L15 17 L20 17 L23 10 L27 12 Z" fill="#a5d6a7"/>` +
        `<path d="M32 12 V54" stroke="${G}" stroke-width="1.5"/>`, "Toothed edge"),
      smooth: svg(
        `<path d="M32 6 C52 16 54 40 32 58 C10 40 12 16 32 6Z" fill="#a5d6a7"/>` +
        `<path d="M32 12 V54" stroke="${G}" stroke-width="1.5"/>`, "Smooth edge"),
    },

    stem_shape: {
      square: svg(
        `<path d="M22 60 V30 M42 60 V30" stroke="${G}" stroke-width="2.5"/>` +
        `<rect x="18" y="8" width="28" height="22" rx="2" fill="#a5d6a7"/>` +
        `<path d="M24 14 h16 v10 h-16 z" stroke="${G}" stroke-width="1.5"/>`, "Square stem"),
      round: svg(
        `<path d="M22 60 V30 M42 60 V30" stroke="${G}" stroke-width="2.5"/>` +
        `<ellipse cx="32" cy="19" rx="14" ry="11" fill="#a5d6a7"/>` +
        `<ellipse cx="32" cy="19" rx="7" ry="5" stroke="${G}" stroke-width="1.5"/>`, "Round stem"),
    },

    leaf_arrangement: {
      opposite: svg(
        `<path d="M32 60 V4" stroke="${G}" stroke-width="3"/>` +
        [14, 34].map(y =>
          `<ellipse cx="20" cy="${y}" rx="10" ry="4.5" fill="#a5d6a7" transform="rotate(-15 20 ${y})"/>` +
          `<ellipse cx="44" cy="${y}" rx="10" ry="4.5" fill="#a5d6a7" transform="rotate(15 44 ${y})"/>`).join(""),
        "Opposite leaves (pairs)"),
      alternate: svg(
        `<path d="M32 60 V4" stroke="${G}" stroke-width="3"/>` +
        `<ellipse cx="20" cy="12" rx="10" ry="4.5" fill="#a5d6a7" transform="rotate(-15 20 12)"/>` +
        `<ellipse cx="44" cy="26" rx="10" ry="4.5" fill="#a5d6a7" transform="rotate(15 44 26)"/>` +
        `<ellipse cx="20" cy="40" rx="10" ry="4.5" fill="#a5d6a7" transform="rotate(-15 20 40)"/>`,
        "Alternate leaves"),
    },

    leaf_stalk_attachment: {
      center: svg(
        `<ellipse cx="32" cy="22" rx="24" ry="9" fill="#a5d6a7"/>` +
        `<path d="M32 22 V60" stroke="${G}" stroke-width="3"/>` +
        `<circle cx="32" cy="22" r="2.5" fill="${G}" stroke="none"/>`, "Stalk at the center (umbrella)"),
      edge: svg(
        `<path d="M32 8 C50 10 54 30 40 40 C34 44 30 44 26 40 C12 30 14 10 32 8Z" fill="#a5d6a7"/>` +
        `<path d="M33 41 C34 48 36 54 38 60" stroke="${G}" stroke-width="3"/>`, "Stalk at the edge"),
    },

    site_moisture: {
      wet_or_irrigated: svg(
        ground +
        `<g fill="#bbdefb" stroke="${W}">` +
        `<path d="M18 10 C22 18 24 22 24 26 a6 6 0 0 1 -12 0 c0 -4 2 -8 6 -16Z"/>` +
        `<path d="M44 16 C48 24 50 28 50 32 a6 6 0 0 1 -12 0 c0 -4 2 -8 6 -16Z"/></g>` +
        `<path d="M10 44 q6 -4 12 0 t12 0 t12 0 t12 0" stroke="${W}"/>`, "Wet or heavily irrigated"),
      normal_or_dry: svg(
        ground +
        `<circle cx="32" cy="24" r="9" fill="#ffe082" stroke="#f9a825"/>` +
        `<path d="M32 6 V10 M32 38 V42 M14 24 H18 M46 24 H50 M19 11 l3 3 M45 11 l-3 3 M19 37 l3 -3 M45 37 l-3 -3" stroke="#f9a825"/>`,
        "Normal or dry"),
    },

    underground_parts: {
      white_segmented_tubers: svg(
        `<path d="M4 18 H60" stroke="${S}" stroke-width="3"/>` +
        `<path d="M32 4 V18" stroke="${G}" stroke-width="3"/>` +
        `<g fill="#fffde7" stroke="#a1887f">${[0, 1, 2, 3, 4].map(i => `<ellipse cx="32" cy="${25 + i * 7.5}" rx="${7 - i * 0.6}" ry="4"/>`).join("")}</g>`,
        "White segmented tubers"),
      none: svg(
        `<path d="M4 18 H60" stroke="${S}" stroke-width="3"/>` +
        `<path d="M32 4 V18" stroke="${G}" stroke-width="3"/>` +
        `<path d="M32 18 V46 M32 26 L22 38 M32 26 L42 40 M32 34 L26 50 M32 34 L40 52" stroke="#a1887f" stroke-width="1.5"/>`,
        "Fibrous roots only"),
    },

    seed_capsules_under_branch: {
      yes: svg(
        `<path d="M6 24 H58" stroke="${G}" stroke-width="2.5"/>` +
        [12, 24, 36, 48].map(x =>
          `<ellipse cx="${x + 2}" cy="17" rx="3.5" ry="6" fill="#a5d6a7"/>` +
          `<path d="M${x + 2} 24 V31" stroke="${G}" stroke-width="1"/><circle cx="${x + 2}" cy="34" r="3" fill="#c5e1a5"/>`).join(""),
        "Seed capsules under the branch"),
      no: svg(
        `<path d="M6 24 H58" stroke="${G}" stroke-width="2.5"/>` +
        [12, 24, 36, 48].map(x => `<ellipse cx="${x + 2}" cy="17" rx="3.5" ry="6" fill="#a5d6a7"/>`).join("") +
        `<path d="M22 38 l20 14 M42 38 l-20 14" stroke="#e57373" stroke-width="2.5"/>`, "No seed capsules"),
    },

    season: {
      summer: svg(
        `<circle cx="32" cy="32" r="11" fill="#ffe082" stroke="#f9a825"/>` +
        `<path d="M32 8 V14 M32 50 V56 M8 32 H14 M50 32 H56 M15 15 l4 4 M49 15 l-4 4 M15 49 l4 -4 M49 49 l-4 -4" stroke="#f9a825" stroke-width="2.5"/>`,
        "Summer (June to August)"),
      other: svg(
        `<rect x="10" y="12" width="44" height="42" rx="4" fill="#fff"/>` +
        `<path d="M10 22 H54 M20 6 V16 M44 6 V16" />` +
        `<g fill="#90a4ae" stroke="none">${[0, 1, 2, 3].map(c => [0, 1, 2].map(r => `<rect x="${15 + c * 9}" y="${27 + r * 8}" width="5" height="5" rx="1"/>`).join("")).join("")}</g>`,
        "Another season"),
    },

    wide_photo_shows_whole_patch: {
      yes: svg(
        `<rect x="6" y="10" width="52" height="40" rx="3" stroke="#455a64"/>` +
        `<ellipse cx="32" cy="34" rx="15" ry="8" fill="#a5d6a7" stroke="${G}"/>` +
        `<path d="M24 56 l6 4 l10 -10" stroke="#2e7d32" stroke-width="3"/>`, "Yes, the whole patch is in the photo"),
      no: svg(
        `<rect x="6" y="10" width="40" height="40" rx="3" stroke="#455a64"/>` +
        `<ellipse cx="44" cy="34" rx="16" ry="9" fill="#a5d6a7" stroke="${G}"/>` +
        `<path d="M50 50 l8 8 M58 50 l-8 8" stroke="#c62828" stroke-width="3"/>`, "No, part of the patch is cut off"),
    },
  };

  // Large illustrations for the photo-retake rules (R1-R3). Each has a CSS animation hook (.tip-anim).
  const TIPS = {
    R1:
      `<svg viewBox="0 0 220 120" class="tip-svg" role="img" aria-label="Hold the phone 15 to 30 cm from one leaf and tap to focus">
        <path d="M10 104 H210" stroke="${S}" stroke-width="3"/>
        <path d="M150 104 V70" stroke="${G}" stroke-width="3"/>
        <circle cx="150" cy="60" r="16" fill="#a5d6a7" stroke="${D}" stroke-width="2"/>
        <rect x="28" y="30" width="34" height="62" rx="6" fill="#eceff1" stroke="#37474f" stroke-width="2.5"/>
        <rect x="33" y="38" width="24" height="42" rx="2" fill="#c8e6c9"/>
        <g class="tip-anim tip-focus" stroke="#fb8c00" stroke-width="2.5" fill="none">
          <path d="M131 44 v-6 h6 M163 38 h6 v6 M169 76 v6 h-6 M137 82 h-6 v-6"/>
        </g>
        <path d="M70 24 H140" stroke="#546e7a" stroke-width="1.5" stroke-dasharray="4 3" marker-end="url(#arr)" marker-start="url(#arr)"/>
        <defs><marker id="arr" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10z" fill="#546e7a"/></marker></defs>
        <text x="105" y="18" text-anchor="middle" font-size="12" fill="#37474f" font-family="system-ui, sans-serif">15–30 cm</text>
        <circle class="tip-anim tip-tap" cx="45" cy="59" r="5" fill="#fb8c00" opacity=".8"/>
      </svg>`,
    R2:
      `<svg viewBox="0 0 220 120" class="tip-svg" role="img" aria-label="Stand up and take the wide photo so the whole patch fits">
        <path d="M10 104 H210" stroke="${S}" stroke-width="3"/>
        <circle cx="40" cy="22" r="8" fill="#ffccbc" stroke="#37474f" stroke-width="2"/>
        <path d="M40 30 V70 M40 70 L30 104 M40 70 L50 104 M40 42 L62 50" stroke="#37474f" stroke-width="3" stroke-linecap="round"/>
        <rect x="60" y="44" width="10" height="16" rx="2" fill="#eceff1" stroke="#37474f" stroke-width="2"/>
        <path d="M70 50 L120 96 M70 54 L200 96" stroke="#fb8c00" stroke-width="1.5" stroke-dasharray="4 3" class="tip-anim tip-dash"/>
        <ellipse cx="158" cy="100" rx="38" ry="6" fill="#a5d6a7" stroke="${D}" stroke-width="2"/>
        <text x="158" y="84" text-anchor="middle" font-size="11" fill="#37474f" font-family="system-ui, sans-serif">whole patch in frame</text>
      </svg>`,
    R3:
      `<svg viewBox="0 0 220 120" class="tip-svg" role="img" aria-label="Retake in even light, in open shade instead of midday sun">
        <g class="tip-anim tip-sun"><circle cx="40" cy="30" r="14" fill="#ffe082" stroke="#f9a825" stroke-width="2"/>
        <path d="M40 8 V12 M40 48 V52 M18 30 H22 M58 30 H62" stroke="#f9a825" stroke-width="2.5"/></g>
        <path d="M30 70 l20 20 M50 70 l-20 20" stroke="#c62828" stroke-width="3"/>
        <path d="M10 104 H210" stroke="${S}" stroke-width="3"/>
        <path d="M150 104 V60" stroke="#6d4c41" stroke-width="6"/>
        <circle cx="150" cy="44" r="30" fill="#81c784" stroke="${D}" stroke-width="2"/>
        <path d="M110 104 Q150 92 190 104 Z" fill="#cfd8dc"/>
        <path d="M140 84 l6 6 l12 -12" stroke="#2e7d32" stroke-width="3" fill="none"/>
        <text x="150" y="118" text-anchor="middle" font-size="11" fill="#37474f" font-family="system-ui, sans-serif">open shade</text>
      </svg>`,
  };

  // Shown wherever a reference photo file is missing (api_contract.md section 3.6).
  const PLACEHOLDER =
    `<svg viewBox="0 0 160 120" class="placeholder-svg" role="img" aria-label="Reference photo not added yet">
      <rect x="2" y="2" width="156" height="116" rx="10" fill="#f1f8e9" stroke="#aed581" stroke-dasharray="6 5" stroke-width="2"/>
      <path d="M80 30 C96 38 98 58 80 78 C62 58 64 38 80 30Z" fill="#c5e1a5" stroke="#7cb342" stroke-width="2"/>
      <path d="M80 36 V86" stroke="#7cb342" stroke-width="2"/>
      <text x="80" y="104" text-anchor="middle" font-size="11" fill="#689f38" font-family="system-ui, sans-serif">Reference photo coming soon</text>
    </svg>`;

  const icon = (traitId, value) =>
    value === "unknown" ? UNKNOWN : (ICONS[traitId] && ICONS[traitId][value]) || UNKNOWN;

  window.GatorIcons = { icon, TIPS, PLACEHOLDER, UNKNOWN };
})();
