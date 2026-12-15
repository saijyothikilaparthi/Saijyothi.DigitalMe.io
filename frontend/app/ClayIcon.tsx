import { type ReactNode, useId } from "react";

import type { Illustration } from "../lib/illustrations.ts";

// Small cartoon pictures in the clay style: flat pastel shapes given a light rim at the
// top-left and a soft shade at the bottom-right by one SVG filter. Decorative only.

const INK = "#2f2a52";

function shapes(name: Illustration, clay: string): ReactNode {
  const c = { filter: `url(#${clay})` };
  switch (name) {
    case "laptop":
      return (
        <>
          <rect x="10" y="11" width="44" height="31" rx="7" fill="#7c6cf2" {...c} />
          <rect x="15.5" y="16.5" width="33" height="20" rx="4" fill="#ecebff" />
          <path d="M26 22l-5 4.5 5 4.5M38 22l5 4.5-5 4.5M34 21l-4 11" stroke="#7c6cf2" strokeWidth="2.8" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          <rect x="4" y="42" width="56" height="10" rx="5" fill="#b9b0ff" {...c} />
        </>
      );
    case "cap":
      return (
        <>
          <path d="M17 30v9c0 7 30 7 30 0v-9L32 37z" fill="#8b97f5" {...c} />
          <path d="M32 11l28 12-28 12L4 23z" fill="#5d6bd6" strokeLinejoin="round" {...c} />
          <path d="M32 23l18 5v13" stroke="#ffc857" strokeWidth="3" fill="none" strokeLinecap="round" />
          <circle cx="50" cy="44" r="4.5" fill="#ffc857" {...c} />
        </>
      );
    case "rocket":
      return (
        <>
          <path d="M21 34L11 47l11-2z M43 34l10 13-11-2z" fill="#7c6cf2" {...c} />
          <path d="M25 46q7 16 14 0z" fill="#ffc857" {...c} />
          <path d="M32 5c12 8 15 24 11 41H21c-4-17-1-33 11-41z" fill="#ff9eb5" {...c} />
          <circle cx="32" cy="24" r="6.5" fill="#e8f6ff" stroke="#7c6cf2" strokeWidth="3" />
        </>
      );
    case "robot":
      return (
        <>
          <path d="M32 18V10" stroke="#5fb8aa" strokeWidth="4" strokeLinecap="round" />
          <circle cx="32" cy="9" r="4.5" fill="#ff9eb5" {...c} />
          <rect x="6" y="28" width="7" height="13" rx="3.5" fill="#5fb8aa" {...c} />
          <rect x="51" y="28" width="7" height="13" rx="3.5" fill="#5fb8aa" {...c} />
          <rect x="11" y="17" width="42" height="35" rx="13" fill="#8fd8cb" {...c} />
          <rect x="17.5" y="25" width="29" height="18" rx="9" fill="#f2fffc" />
          <circle cx="26" cy="33" r="3.2" fill={INK} />
          <circle cx="38" cy="33" r="3.2" fill={INK} />
          <path d="M28 38.5q4 3 8 0" stroke={INK} strokeWidth="2" fill="none" strokeLinecap="round" />
        </>
      );
    case "bulb":
      return (
        <>
          <path d="M32 3v4M10 13l3 3M54 13l-3 3M4 30h4M56 30h4" stroke="#ffc857" strokeWidth="3" strokeLinecap="round" />
          <circle cx="32" cy="27" r="16" fill="#ffd76a" {...c} />
          <rect x="24" y="39" width="16" height="7" rx="3" fill="#ffd76a" {...c} />
          <rect x="24" y="46" width="16" height="9" rx="4.5" fill="#9aa2d6" {...c} />
          <path d="M27 29l5 5 5-5" stroke="#e0a42e" strokeWidth="2.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        </>
      );
    case "mail":
      return (
        <>
          <rect x="7" y="15" width="50" height="36" rx="9" fill="#7fb8ff" {...c} />
          <path d="M12 21l20 15 20-15" stroke="#eef6ff" strokeWidth="4" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="51" cy="16" r="7" fill="#ff8fab" {...c} />
        </>
      );
    case "heart":
      return (
        <path d="M32 54C14 42 6 33 6 22c0-8 6-13 13-13 6 0 10 3 13 8 3-5 7-8 13-8 7 0 13 5 13 13 0 11-8 20-26 32z" fill="#ff8fab" {...c} />
      );
  }
}

export function ClayIcon({ name, size = 48, className = "" }: { name: Illustration; size?: number; className?: string }) {
  // useId may contain characters that url(#…) can't refer to.
  const clay = `clay${useId().replace(/[^A-Za-z0-9_-]/g, "")}`;
  return (
    <svg className={`clay-icon ${className}`} width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <defs>
        <filter id={clay} x="-10%" y="-10%" width="120%" height="120%">
          {/* Light rim where a shifted copy of the shape doesn't cover it (top-left)… */}
          <feGaussianBlur in="SourceAlpha" stdDeviation="1.6" result="blur" />
          <feOffset in="blur" dx="2.5" dy="2.5" result="down" />
          <feComposite in="SourceAlpha" in2="down" operator="out" result="rimTop" />
          <feFlood floodColor="#ffffff" floodOpacity="0.65" />
          <feComposite in2="rimTop" operator="in" result="shine" />
          {/* …and a shade at the bottom-right. */}
          <feOffset in="blur" dx="-2.5" dy="-2.5" result="up" />
          <feComposite in="SourceAlpha" in2="up" operator="out" result="rimBottom" />
          <feFlood floodColor="#1c1440" floodOpacity="0.22" />
          <feComposite in2="rimBottom" operator="in" result="shade" />
          <feMerge>
            <feMergeNode in="SourceGraphic" />
            <feMergeNode in="shade" />
            <feMergeNode in="shine" />
          </feMerge>
        </filter>
      </defs>
      {shapes(name, clay)}
    </svg>
  );
}
