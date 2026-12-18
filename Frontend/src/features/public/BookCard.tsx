import { ArrowRight } from "lucide-react";
import { motion } from "motion/react";
import { Link } from "react-router";

import type { CatalogBook } from "@/api/types";
import { fadeUp } from "@/components/motion";
import { RatingSummary } from "@/components/Stars";
import { formatMoney } from "@/lib/format";

const NEW_FOR_DAYS = 14;
const LABEL = "text-xs font-bold uppercase tracking-[0.18em]";

/** Vrai si le livre a été publié il y a moins de deux semaines. */
export const isNew = (publishedAt: string) =>
  Date.now() - new Date(publishedAt).getTime() < NEW_FOR_DAYS * 24 * 3600 * 1000;

/**
 * Étiquette d'accès, pour le catalogue : « Gratuit » en vert, « Premium » en orange.
 *
 * Le montant n'y figure pas. Il est donné sur la fiche du livre, où le lecteur a sous les
 * yeux de quoi décider : la description, le format, les avis.
 */
export function AccessTag({ price }: { price: number | null }) {
  return price === null ? (
    <span className={`bg-leaf-soft px-2.5 py-1 text-leaf-strong ${LABEL}`}>Gratuit</span>
  ) : (
    <span className={`bg-brand px-2.5 py-1 text-ink ${LABEL}`}>Premium</span>
  );
}

/** Remise affichée, en pourcentage entier : c'est ce que le client retient. */
export const discount = (price: number, promo: number) => Math.round((1 - promo / price) * 100);

/** Ce qu'il reste à courir : « 3 jours », « 5 heures », « 12 minutes ». */
export function remaining(endsAt: string) {
  const minutes = Math.max(0, Math.round((new Date(endsAt).getTime() - Date.now()) / 60_000));
  if (minutes >= 48 * 60) return `${Math.round(minutes / 1440)} jours`;
  if (minutes >= 90) return `${Math.round(minutes / 60)} heures`;
  return `${minutes} minute${minutes > 1 ? "s" : ""}`;
}

/**
 * Prix d'un livre sur sa fiche : « Gratuit », le prix, ou le prix promotionnel.
 *
 * En promotion, le prix habituel s'affiche barré à côté du nouveau. Il n'est jamais
 * inventé pour grossir la remise : c'est celui qui était demandé la veille, et celui
 * qui sera redemandé à la fin de l'offre.
 */
export function PriceTag({ book, className = "" }: { book: CatalogBook; className?: string }) {
  if (book.price === null) {
    return <span className={`bg-leaf-soft px-2.5 py-1 text-leaf-strong ${LABEL} ${className}`}>Gratuit</span>;
  }
  if (!book.promo) {
    return <span className={`font-bold tabular-nums ${className}`}>{formatMoney(book.price)}</span>;
  }
  return (
    <span className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <span className={`font-bold tabular-nums ${className}`}>{formatMoney(book.promo.price)}</span>
      <span className="text-lg tabular-nums text-muted line-through">{formatMoney(book.price)}</span>
      <span className={`bg-brand px-2.5 py-1 text-ink ${LABEL}`}>
        −{discount(book.price, book.promo.price)} %
      </span>
    </span>
  );
}

/**
 * Carte d'un livre : la couverture, puis le prix et la note. Rien d'autre.
 *
 * Le titre, l'auteur et la catégorie ne sont pas répétés sous l'image : ils figurent déjà
 * sur la couverture, et la fiche du livre les donne en entier. La carte y gagne près d'un
 * cinquième de sa hauteur, et le catalogue se parcourt d'un coup d'œil.
 *
 * Le titre reste porté par le texte de remplacement de l'image : un lecteur d'écran
 * annonce donc bien « Couverture de … », et non le seul prix.
 */
export function BookCard({ book }: { book: CatalogBook }) {
  return (
    <motion.article variants={fadeUp} layout className="h-full">
      <Link
        to={`/livres/${book.slug}`}
        className="group flex h-full flex-col border border-line bg-white transition-shadow duration-300 hover:shadow-lift"
      >
        {/* 2:3, la proportion attendue des couvertures (1000 × 1500, voir le README) :
            elles remplissent le cadre exactement, sans bande ni rognage. */}
        <div className="relative aspect-2/3 overflow-hidden bg-line">
          <img
            src={book.cover}
            alt={`Couverture de ${book.title}`}
            loading="lazy"
            className="size-full object-cover transition-transform duration-700 group-hover:scale-105"
          />
          {isNew(book.published_at) && (
            <span className={`absolute left-0 top-0 bg-ink px-3 py-2 text-white ${LABEL}`}>Nouveau</span>
          )}
          {book.promo && book.price !== null && (
            <span className={`absolute right-0 top-0 bg-brand px-3 py-2 text-ink ${LABEL}`}>
              −{discount(book.price, book.promo.price)} %
            </span>
          )}
          <span
            className="absolute right-0 top-1/2 grid size-12 -translate-y-1/2 translate-x-full place-items-center bg-brand text-ink transition-transform duration-300 group-hover:translate-x-0"
            aria-hidden
          >
            <ArrowRight className="size-5" />
          </span>
        </div>

        <div className="flex items-center justify-between gap-3 p-5 text-sm">
          <AccessTag price={book.price} />
          <RatingSummary average={book.rating_average} count={book.rating_count} />
        </div>
      </Link>
    </motion.article>
  );
}

/** Carte grise animée, affichée pendant le chargement d'une grille de livres. */
export function BookCardSkeleton() {
  return (
    <div className="border border-line bg-white" aria-hidden>
      <div className="aspect-2/3 animate-pulse bg-line/70" />
      <div className="flex items-center justify-between gap-3 p-5">
        <div className="h-4 w-1/3 animate-pulse bg-line/70" />
        <div className="h-4 w-1/5 animate-pulse bg-line/70" />
      </div>
    </div>
  );
}

/** Grille de livres : quatre cartes par rangée sur grand écran, sur toute la largeur. */
export const BOOK_GRID = "grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4";
