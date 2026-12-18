/**
 * Barre commune aux deux lecteurs : celui d'un livre acheté et celui d'un extrait.
 *
 * Les deux partagent la même apparence à dessein : l'extrait montre le vrai lecteur,
 * et non une démonstration à part.
 */

import { Minus, Plus } from "lucide-react";

/** Paliers de zoom. 1 = largeur de lecture confortable. */
export const ZOOM_STEPS = [0.75, 1, 1.25, 1.5, 2];

export const BAR_BUTTON =
  "grid size-10 place-items-center text-white transition-colors duration-150 hover:bg-white/10 disabled:opacity-30";

export function ZoomControl({ zoom, onChange }: { zoom: number; onChange: (zoom: number) => void }) {
  const index = ZOOM_STEPS.indexOf(zoom);
  return (
    <div className="flex shrink-0 items-center border border-white/15">
      <button
        type="button"
        className={BAR_BUTTON}
        disabled={index <= 0}
        onClick={() => onChange(ZOOM_STEPS[index - 1])}
        aria-label="Réduire"
      >
        <Minus className="size-4" aria-hidden />
      </button>
      <span className="w-14 text-center text-xs tabular-nums">{Math.round(zoom * 100)} %</span>
      <button
        type="button"
        className={BAR_BUTTON}
        disabled={index >= ZOOM_STEPS.length - 1}
        onClick={() => onChange(ZOOM_STEPS[index + 1])}
        aria-label="Agrandir"
      >
        <Plus className="size-4" aria-hidden />
      </button>
    </div>
  );
}
