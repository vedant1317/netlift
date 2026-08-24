/**
 * The hero illustration: one order's journey, and the fork that decides it.
 *
 * Original line art rather than stock or a UI screenshot — it has to carry the concept (a parcel
 * either completes or comes back) at a glance, scale losslessly, and cost nothing to load. Two
 * colours, no gradients, no shadows.
 *
 * The routes draw themselves via stroke-dashoffset. If frames never arrive the offset stays at its
 * final value and the whole illustration is simply present — the animation rule in
 * docs/02-architecture/lld/web.md.
 */

const BLUE = "#5b8def";
const ORANGE = "#d95926";
const LINE = "rgba(255,255,255,.34)";
const FAINT = "rgba(255,255,255,.16)";
const LABEL = "rgba(255,255,255,.45)";

export default function HeroIllustration({ className = "" }) {
  return (
    <svg
      viewBox="0 0 440 300"
      className={className}
      role="img"
      aria-label="A parcel leaves a warehouse and reaches a decision point. One route completes the delivery; the other returns the parcel to origin."
    >
      <defs>
        <style>{`
          @keyframes drawRoute { to { stroke-dashoffset: 0; } }
          .r { stroke-dasharray: 520; stroke-dashoffset: 520;
               animation: drawRoute 1.6s cubic-bezier(.16,1,.3,1) forwards; }
          .r2 { animation-delay: .45s; }
          .r3 { animation-delay: .8s; }
          /* Transform only. An opacity keyframe applies its from-state the instant the animation
             starts, so anything based at opacity 0 stays invisible wherever frames are throttled --
             the rule this project already learned the hard way, and then broke here. */
          @keyframes settle { from { transform: translateY(4px) } to { transform: translateY(0) } }
          .late { animation: settle .5s ease-out 1.4s both; }
          @media (prefers-reduced-motion: reduce) {
            .r { animation: none; stroke-dashoffset: 0 }
            .late { animation: none }
          }
        `}</style>
      </defs>

      {/* ── origin. Label sits ABOVE: the return route occupies the space below it. ── */}
      <text x="60" y="146" fill={LABEL} fontSize="11" textAnchor="middle">
        origin
      </text>
      <g fill="none" stroke={LINE} strokeWidth="1.5" strokeLinejoin="round">
        <path d="M30 218 L30 178 L60 160 L90 178 L90 218 Z" />
        <path d="M30 178 L60 196 L90 178" />
        <path d="M60 196 L60 218" />
      </g>

      {/* ── outbound route ─────────────────────────────────── */}
      <path className="r" d="M94 196 C134 196 170 176 198 152"
        fill="none" stroke={LINE} strokeWidth="2" strokeLinecap="round" />

      {/* ── the parcel ─────────────────────────────────────── */}
      <g transform="translate(218 142)">
        <path d="M0 -26 L26 -11 L0 4 L-26 -11 Z" fill="rgba(255,255,255,.15)" stroke={LINE} strokeWidth="1.5" strokeLinejoin="round" />
        <path d="M-26 -11 L0 4 L0 34 L-26 19 Z" fill="rgba(255,255,255,.07)" stroke={LINE} strokeWidth="1.5" strokeLinejoin="round" />
        <path d="M26 -11 L0 4 L0 34 L26 19 Z" fill="rgba(255,255,255,.03)" stroke={LINE} strokeWidth="1.5" strokeLinejoin="round" />
        <path d="M-13 -18.5 L13 -3.5" stroke={FAINT} strokeWidth="1.2" />
      </g>

      {/* ── the threshold it is judged against ─────────────── */}
      <g className="late">
        <line x1="218" y1="76" x2="218" y2="110" stroke={FAINT} strokeWidth="1.5" strokeDasharray="3 4" />
        <circle cx="218" cy="70" r="3.5" fill="none" stroke={LINE} strokeWidth="1.5" />
        <text x="218" y="56" fill={LABEL} fontSize="11" textAnchor="middle">
          decide
        </text>
      </g>

      {/* ── completes ──────────────────────────────────────── */}
      <path className="r r2" d="M246 130 C288 112 328 96 368 86"
        fill="none" stroke={BLUE} strokeWidth="2.5" strokeLinecap="round" />
      <g className="late" transform="translate(380 80)">
        <path d="M0 -13 C7.2 -13 13 -7.2 13 0 C13 8.4 0 20 0 20 C0 20 -13 8.4 -13 0 C-13 -7.2 -7.2 -13 0 -13 Z"
          fill="none" stroke={BLUE} strokeWidth="2" strokeLinejoin="round" />
        <circle cx="0" cy="-1" r="3.6" fill={BLUE} />
      </g>
      <text className="late" x="380" y="118" fill={BLUE} fontSize="11.5" textAnchor="middle">
        delivered
      </text>

      {/* ── returns to origin. Lands on the warehouse's right face, arrow pointing at it. ── */}
      <path className="r r3" d="M228 178 C250 238 200 274 138 270 C118 269 104 260 98 246"
        fill="none" stroke={ORANGE} strokeWidth="2.5" strokeLinecap="round" />
      <path className="late" d="M104 230 L96 244 L110 246"
        fill="none" stroke={ORANGE} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <text className="late" x="186" y="292" fill={ORANGE} fontSize="11.5" textAnchor="middle">
        returned to origin
      </text>
    </svg>
  );
}
